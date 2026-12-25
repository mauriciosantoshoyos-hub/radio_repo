"""The main window: navigation, toolbar, files, scanner jobs and the edit history.

This is the stateful shell. It keeps one History of immutable images; every
page edit arrives as a new image, gets its checksum refreshed and is pushed
(see spec: Editing model, Safe write).
"""

from __future__ import annotations

import logging
import os
import time
from datetime import datetime
from pathlib import Path
from typing import Callable

from PySide6.QtCore import QByteArray, QSaveFile, QSettings, Qt, QUrl
from PySide6.QtGui import QAction, QCloseEvent, QColor, QDesktopServices, QKeySequence, QPalette
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QMainWindow,
    QMessageBox,
    QProgressDialog,
    QPushButton,
    QStackedWidget,
    QToolBar,
    QVBoxLayout,
    QWidget,
)

from ws1040 import __version__
from ws1040.core import history as hist
from ws1040.core.defaults import factory_image
from ws1040.core.files import FileFormat, decode_file, encode_file, format_for_name, restamped_name
from ws1040.core.image import OBJECT_COUNT, checksum_ok, with_checksum
from ws1040.core.objects import used_slots
from ws1040.core.result import Err
from ws1040.shell import transfer
from ws1040.shell.serialport import Port, list_ports
from ws1040.ui import device, exportdir, learnpage, pages, panel, theme

NAV = (
    ("◉  Overview", "overview"),
    ("≋  Channels", "channels"),
    ("⌬  Trunking", "trunking"),
    ("⌕  Searches", "searches"),
    ("☰  Scan lists", "lists"),
    ("⚙  Settings", "settings"),
    ("☁  Weather", "weather"),
    ("⊘  Lockouts", "lockouts"),
    ("⋯  Advanced", "advanced"),
    ("▣  Remote keypad", "remote"),
    ("◎  Live panel", "panel"),
    ("▤  V-Scanner", "vscanner"),
    ("✎  Learn", "learn"),
)


def data_folder() -> Path:
    """Return $XDG_DATA_HOME/ws1040-programmer, falling back to ~/.local/share."""
    base = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(base) / "ws1040-programmer"


def cache_folder() -> Path:
    """Return $XDG_CACHE_HOME/ws1040-programmer, falling back to ~/.cache."""
    base = os.environ.get("XDG_CACHE_HOME") or str(Path.home() / ".cache")
    return Path(base) / "ws1040-programmer"


def qt_palette(p: theme.Palette) -> QPalette:
    """Return a Qt palette matching a theme, so unstyled widgets follow it too.

    Args:
        p: The theme's colors.
    """
    role = QPalette.ColorRole
    out = QPalette()
    for r, color in (
        (role.Window, p.window), (role.Base, p.panel), (role.AlternateBase, p.window),
        (role.Text, p.text), (role.WindowText, p.text), (role.Button, p.panel), (role.ButtonText, p.text),
        (role.Highlight, p.accent), (role.HighlightedText, p.accent_text), (role.ToolTipBase, p.panel),
        (role.ToolTipText, p.text), (role.PlaceholderText, p.muted), (role.Mid, p.border),
        (role.Link, p.accent), (role.LinkVisited, p.accent),
    ):
        out.setColor(r, QColor(color))
    return out


class MainWindow(QMainWindow):
    """The app's one window."""

    def __init__(self, settings: QSettings, log: logging.Logger) -> None:
        """Build the window around a fresh memory.

        Args:
            settings: Remembered choices (theme, font size, port, folders, geometry).
            log: The app's JSON logger.
        """
        super().__init__()
        self.settings, self.log = settings, log
        self.history = hist.start(factory_image())
        self.path: Path | None = None
        self.fmt = FileFormat.IMAGE
        self.origin = "new"
        self.job: device.Job | None = None
        self.stale: set[int] = set()
        self.theme_name = str(settings.value("theme", "light"))
        self.font_pt = theme.clamp_pt(int(str(settings.value("font_pt", theme.DEFAULT_PT))))
        palette = theme.palette_for(self.theme_name)

        self.overview = pages.OverviewPage(palette.lcd, palette.lcd_text)
        self.overview.action.connect(self._quick)
        self.remote = device.RemotePage(self.port, palette.lcd, palette.lcd_text)
        self.vscanner = device.VScannerPage(self.port, lambda: self.history.present, self.run_job)
        self.vscanner.load_image.connect(lambda img: self._adopt(img, None, FileFormat.IMAGE, "folder"))
        self.panel = panel.LivePanelPage(self.port, lambda: self.history.present)
        self.panel.started.connect(self.remote.stop)
        self.remote.started.connect(self.panel.stop)
        self.learn = learnpage.LearnPage(settings, palette)
        self.learn.open_page.connect(self.go_to)
        self.overview.learn.connect(lambda: self.open_lesson("welcome"))
        self.overview.dismiss_learn.connect(lambda: settings.setValue("learn_offered", True))
        self.overview.show_offer(str(settings.value("learn_offered", "false")).lower() != "true")
        self.pages: list[pages.Page] = [
            self.overview,
            pages.ChannelsPage(),
            pages.TrunkingPage(),
            pages.SearchesPage(),
            pages.ScanListsPage(),
            pages.SettingsPage(),
            pages.WeatherPage(),
            pages.LockoutsPage(),
            pages.AdvancedPage(),
            self.remote,
            self.panel,
            self.vscanner,
            self.learn,
        ]
        self.stack = QStackedWidget()
        for page in self.pages:
            page.edited.connect(self.apply_edit)
            self.stack.addWidget(page)

        self.nav = QListWidget()
        self.nav.setObjectName("nav")
        self.nav.addItems([label for label, _ in NAV])
        self.nav.currentRowChanged.connect(self._go)
        side = QWidget()
        side.setObjectName("sidebar")
        side.setFixedWidth(210)
        sv = QVBoxLayout(side)
        sv.setContentsMargins(0, 0, 0, 0)
        brand = QLabel("WS1040")
        brand.setObjectName("brand")
        sub = QLabel("Scanner programmer")
        sub.setObjectName("brandsub")
        sv.addWidget(brand)
        sv.addWidget(sub)
        sv.addWidget(self.nav, 1)
        version = QLabel(f"Version {__version__}")
        version.setObjectName("brandsub")
        sv.addWidget(version)

        center = QWidget()
        cl = QHBoxLayout(center)
        cl.setContentsMargins(0, 0, 0, 0)
        cl.setSpacing(0)
        cl.addWidget(side)
        cl.addWidget(self.stack, 1)
        self.setCentralWidget(center)

        self._build_actions()
        self._build_toolbar()
        self._build_menus()
        self.file_label = QLabel()
        self.slots_label = QLabel()
        self.statusBar().addWidget(self.file_label, 1)
        self.statusBar().addPermanentWidget(self.slots_label)

        self.setWindowTitle("WS1040 Programmer")
        self.resize(1280, 820)
        geometry = settings.value("geometry")
        if isinstance(geometry, QByteArray):
            self.restoreGeometry(geometry)
        self.apply_theme()
        self.nav.setCurrentRow(int(str(settings.value("page", 0))))
        self._refresh_all()

    # ---- navigation -------------------------------------------------------------

    def go_to(self, key: str) -> None:
        """Show a page by its navigation key.

        Args:
            key: A key from NAV, such as "channels".
        """
        keys = [k for _, k in NAV]
        if key in keys:
            self.nav.setCurrentRow(keys.index(key))

    def open_lesson(self, key: str) -> None:
        """Open the Learn page at a lesson; opening it counts as the first-run offer taken.

        Args:
            key: Lesson key.
        """
        self.settings.setValue("learn_offered", True)
        self.overview.show_offer(False)
        self.go_to("learn")
        self.learn.show_lesson(key)

    # ---- building ----------------------------------------------------------------

    def _act(self, text: str, slot: Callable[[], None], shortcut: QKeySequence | str | None = None) -> QAction:
        """Return an action wired to a slot.

        Args:
            text: Menu text.
            slot: What it does.
            shortcut: Optional key.
        """
        action = QAction(text, self)
        action.triggered.connect(lambda _=False: slot())
        if shortcut is not None:
            action.setShortcut(QKeySequence(shortcut))
        return action

    def _build_actions(self) -> None:
        """Create the shared actions."""
        k = QKeySequence.StandardKey
        self.a_new = self._act("New memory", self.new_file, QKeySequence(k.New))
        self.a_open = self._act("Open…", self.open_file, QKeySequence(k.Open))
        self.a_save = self._act("Save", self.save_file, QKeySequence(k.Save))
        self.a_save_as = self._act("Save as…", self.save_as, QKeySequence(k.SaveAs))
        self.a_quit = self._act("Quit", self._quit, QKeySequence(k.Quit))
        self.a_undo = self._act("Undo", self.undo, QKeySequence(k.Undo))
        self.a_redo = self._act("Redo", self.redo, QKeySequence(k.Redo))
        self.a_read = self._act("Read from scanner", self.read_scanner, "Ctrl+R")
        self.a_write = self._act("Write to scanner…", self.write_scanner, "Ctrl+W")
        self.a_test = self._act("Test connection", self.test_scanner, "Ctrl+T")
        self.a_backups = self._act("Open backups folder", self.open_backups)
        self.a_smaller = self._act("Smaller text", lambda: self.set_font(self.font_pt - 1), "Ctrl+-")
        self.a_bigger = self._act("Bigger text", lambda: self.set_font(self.font_pt + 1), "Ctrl+=")
        self.a_reset = self._act("Default text size", lambda: self.set_font(theme.DEFAULT_PT), "Ctrl+0")
        self.a_light = self._act("Light", lambda: self.set_theme("light"))
        self.a_dark = self._act("Dark", lambda: self.set_theme("dark"))
        for a in (self.a_light, self.a_dark):
            a.setCheckable(True)
        self.a_about = self._act("About", self.about)
        self.a_learn = self._act("Learn: guide and tutorials", lambda: self.open_lesson(self.learn.current), "F1")
        self.a_keycard = self._act("Key quick reference", lambda: self.open_lesson("keycard"))
        self.a_tour = self._act("Tour of the scanner's buttons", lambda: self.open_lesson("tour"))
        self.a_cable = self._act("Cable and connection help", self.cable_help)

    def _build_toolbar(self) -> None:
        """Create the toolbar: port, scanner actions, undo, text size and theme."""
        bar = QToolBar("Main")
        bar.setMovable(False)
        self.addToolBar(bar)
        bar.addWidget(QLabel(" Port "))
        self.port_box = QComboBox()
        self.port_box.setEditable(True)
        self.port_box.setMinimumWidth(240)
        self.port_box.setToolTip("The scanner's USB cable, usually /dev/ttyUSB0.")
        bar.addWidget(self.port_box)
        rescan = QPushButton("↻")
        rescan.setToolTip("Look for serial ports again")
        rescan.clicked.connect(self.scan_ports)
        bar.addWidget(rescan)
        self.scan_ports()
        bar.addSeparator()
        read = QPushButton("⬇  Read from scanner")
        read.setObjectName("primary")
        read.clicked.connect(self.read_scanner)
        write = QPushButton("⬆  Write to scanner")
        write.clicked.connect(self.write_scanner)
        test = QPushButton("Test")
        test.clicked.connect(self.test_scanner)
        for b in (read, write, test):
            bar.addWidget(b)
        bar.addSeparator()
        bar.addAction(self.a_undo)
        bar.addAction(self.a_redo)
        spacer = QWidget()
        spacer.setSizePolicy(spacer.sizePolicy().horizontalPolicy().Expanding,
                             spacer.sizePolicy().verticalPolicy().Preferred)
        bar.addWidget(spacer)
        for label, action, tip in (("A−", self.a_smaller, "Smaller text"), ("A", self.a_reset, "Default size"),
                                   ("A+", self.a_bigger, "Bigger text")):
            b = QPushButton(label)
            b.setToolTip(tip)
            b.clicked.connect(action.trigger)
            bar.addWidget(b)
        bar.addSeparator()
        self.light_btn = QPushButton("☀ Light")
        self.dark_btn = QPushButton("☾ Dark")
        for b, name in ((self.light_btn, "light"), (self.dark_btn, "dark")):
            b.setCheckable(True)
            b.clicked.connect(lambda _=False, n=name: self.set_theme(n))
            bar.addWidget(b)

    def _build_menus(self) -> None:
        """Create the menu bar."""
        m = self.menuBar()
        f = m.addMenu("&File")
        for a in (self.a_new, self.a_open, self.a_save, self.a_save_as):
            f.addAction(a)
        f.addSeparator()
        f.addAction(self.a_quit)
        e = m.addMenu("&Edit")
        e.addAction(self.a_undo)
        e.addAction(self.a_redo)
        s = m.addMenu("&Scanner")
        for a in (self.a_read, self.a_write, self.a_test, self.a_backups):
            s.addAction(a)
        v = m.addMenu("&View")
        for a in (self.a_smaller, self.a_bigger, self.a_reset):
            v.addAction(a)
        v.addSeparator()
        v.addAction(self.a_light)
        v.addAction(self.a_dark)
        h = m.addMenu("&Help")
        h.addAction(self.a_learn)
        h.addAction(self.a_tour)
        h.addAction(self.a_keycard)
        h.addSeparator()
        h.addAction(self.a_cable)
        h.addAction(self.a_about)

    # ---- look ------------------------------------------------------------------------

    def apply_theme(self) -> None:
        """Apply the remembered theme and font size to the whole app."""
        palette = theme.palette_for(self.theme_name)
        arrows = cache_folder() / f"arrows-{palette.name}"
        try:
            arrows.mkdir(parents=True, exist_ok=True)
            (arrows / "up.svg").write_text(theme.arrow_svg(palette.muted, True))
            (arrows / "down.svg").write_text(theme.arrow_svg(palette.muted, False))
        except OSError:
            pass  # arrows are decoration; the controls still work without them
        app = QApplication.instance()
        if isinstance(app, QApplication):
            font = app.font()
            font.setPointSize(self.font_pt)
            app.setFont(font)
            app.setPalette(qt_palette(palette))
            app.setStyleSheet(theme.style_sheet(palette, self.font_pt, arrows.as_posix()))
        for screen in (self.overview.lcd_view, self.remote.lcd_view):
            screen.set_colors(palette.lcd, palette.lcd_text)
        self.learn.set_palette(palette)
        self.a_light.setChecked(palette.name == "light")
        self.a_dark.setChecked(palette.name == "dark")
        self.light_btn.setChecked(palette.name == "light")
        self.dark_btn.setChecked(palette.name == "dark")

    def set_theme(self, name: str) -> None:
        """Switch between Light and Dark and remember it.

        Args:
            name: "light" or "dark".
        """
        self.theme_name = name
        self.settings.setValue("theme", name)
        self.apply_theme()

    def set_font(self, pt: int) -> None:
        """Change the text size in 1 pt steps and remember it.

        Args:
            pt: The new size in points.
        """
        self.font_pt = theme.clamp_pt(pt)
        self.settings.setValue("font_pt", self.font_pt)
        self.apply_theme()

    # ---- history -----------------------------------------------------------------

    def apply_edit(self, image: bytes) -> None:
        """Keep an edited image: refresh its checksum and push it on the history.

        Args:
            image: The new image from a page.
        """
        self.history = hist.push(self.history, with_checksum(image))
        self._refresh_all()

    def undo(self) -> None:
        """Step back one edit."""
        self.history = hist.undo(self.history)
        self._refresh_all()

    def redo(self) -> None:
        """Step forward one edit."""
        self.history = hist.redo(self.history)
        self._refresh_all()

    def _refresh_all(self) -> None:
        """Refresh the visible page now and the others when they are next shown."""
        current = self.stack.currentIndex()
        self.stale = set(range(len(self.pages))) - {current}
        self.pages[current].refresh(self.history.present)
        self._status()

    def _go(self, index: int) -> None:
        """Show a page, refreshing it when it is out of date.

        Args:
            index: The page's row in the navigation.
        """
        if index < 0:
            return
        self.stack.setCurrentIndex(index)
        self.settings.setValue("page", index)
        if index in self.stale or not self.pages[index].image:
            self.pages[index].refresh(self.history.present)
            self.stale.discard(index)

    def _status(self) -> None:
        """Update the title, status bar and undo buttons."""
        image = self.history.present
        name = self.path.name if self.path else {"new": "New memory", "scanner": "Read from scanner",
                                                  "folder": "V-Scanner folder"}.get(self.origin, "Untitled")
        dirty = hist.dirty(self.history)
        self.setWindowTitle(f"{'• ' if dirty else ''}{name} — WS1040 Programmer")
        self.file_label.setText(f"{name}{'  ·  unsaved changes' if dirty else ''}"
                                f"{'' if checksum_ok(image) else '  ·  checksum wrong'}")
        self.slots_label.setText(f"{used_slots(image)} / {OBJECT_COUNT} memory slots used ")
        self.a_undo.setEnabled(bool(self.history.past))
        self.a_redo.setEnabled(bool(self.history.future))

    # ---- files ---------------------------------------------------------------------

    def _keep_going(self) -> bool:
        """Ask before throwing away unsaved edits; return True to go on."""
        if not hist.dirty(self.history):
            return True
        answer = QMessageBox.question(
            self, "Unsaved changes", "You have changes that are not saved to a file or the scanner. Discard them?",
        )
        return answer == QMessageBox.StandardButton.Yes

    def _adopt(self, image: bytes, path: Path | None, fmt: FileFormat, origin: str) -> None:
        """Start editing a new image.

        Args:
            image: The image.
            path: Its file, or None.
            fmt: The file's format.
            origin: "new", "file", "scanner" or "folder".
        """
        if origin != "scanner" and not self._keep_going():
            return
        self.history = hist.start(image)
        self.path, self.fmt, self.origin = path, fmt, origin
        self.nav.setCurrentRow(0)
        self._refresh_all()

    def new_file(self) -> None:
        """Start from the default WS1040 memory."""
        self._adopt(factory_image(), None, FileFormat.IMAGE, "new")

    def open_file(self) -> None:
        """Open a .img or PSREdit500 .bin file."""
        start = str(self.settings.value("last_dir", str(Path.home())))
        name, _ = QFileDialog.getOpenFileName(
            self, "Open memory file", start, "Scanner memory (*.img *.bin);;All files (*)"
        )
        if name:
            self.open_path(name)

    def open_path(self, name: str) -> None:
        """Open a memory file by path.

        Args:
            name: The file's path.
        """
        path = Path(name)
        self.settings.setValue("last_dir", str(path.parent))
        try:
            decoded = decode_file(path.read_bytes())
        except OSError as exc:
            decoded = Err("read_failed", f"Could not read {path.name}: {exc.strerror}.")
        if isinstance(decoded, Err):
            self.log.warning("Open failed", extra={"ev": "file.open_failed", "reason": decoded.kind})
            QMessageBox.warning(self, "Open", decoded.msg)
            return
        self.log.info("Opened a file", extra={"ev": "file.open"})
        self._adopt(decoded[0], path, decoded[1], "file")

    def save_file(self) -> None:
        """Save to the current file, or ask for one."""
        if self.path is None:
            self.save_as()
        else:
            self._write_file(self.path, self.fmt)

    def save_as(self) -> None:
        """Save to a new file; .bin saves the PSREdit500 layout."""
        suggested = restamped_name(datetime.now(), self.path.name if self.path else "ws1040.img")
        name, _ = QFileDialog.getSaveFileName(
            self, "Save memory file", exportdir.save_path(self.settings, suggested),
            "Memory image (*.img);;PSREdit500 file (*.bin)",
        )
        if not name:
            return
        path = Path(name)
        if path.suffix.lower() not in (".img", ".bin"):
            path = path.with_suffix(".img")
        exportdir.remember(self.settings, str(path))
        if self._write_file(path, format_for_name(path.name)):
            self.path, self.fmt = path, format_for_name(path.name)
            self._status()

    def _write_file(self, path: Path, fmt: FileFormat) -> bool:
        """Write the image atomically; return True on success.

        Args:
            path: Where.
            fmt: Which layout.
        """
        out = QSaveFile(str(path))
        ok = out.open(QSaveFile.OpenModeFlag.WriteOnly)
        if ok:
            out.write(QByteArray(encode_file(self.history.present, fmt)))
            ok = out.commit()
        if not ok:
            self.log.warning("Save failed", extra={"ev": "file.save_failed", "reason": out.errorString()})
            QMessageBox.warning(self, "Save", f"Could not save {path.name}: {out.errorString()}")
            return False
        self.log.info("Saved a file", extra={"ev": "file.save"})
        self.history = hist.mark_saved(self.history)
        self._status()
        return True

    # ---- scanner -----------------------------------------------------------------------

    def scan_ports(self) -> None:
        """Fill the port picker, keeping the remembered port first."""
        remembered = str(self.settings.value("port", ""))
        found = list_ports()
        self.port_box.clear()
        for info in found:
            self.port_box.addItem(info.label, info.path)
        if remembered and remembered not in [i.path for i in found]:
            self.port_box.insertItem(0, remembered, remembered)
        index = self.port_box.findData(remembered)
        self.port_box.setCurrentIndex(index if index >= 0 else 0)
        if not found and not remembered:
            self.port_box.setEditText("/dev/ttyUSB0")

    def port(self) -> str:
        """Return the chosen port's device path."""
        data = self.port_box.currentData()
        text = self.port_box.currentText().split()[0] if self.port_box.currentText().strip() else ""
        path = str(data) if data and self.port_box.currentText().startswith(str(data)) else text
        if path:
            self.settings.setValue("port", path)
        return path

    def run_job(self, title: str, work: device.Work, done: Callable[[object], None]) -> None:
        """Run scanner work with a progress window, then call done with its result.

        Args:
            title: Progress window title.
            work: The work (port, progress, stage) -> result.
            done: Called on the GUI thread with the result.
        """
        if self.job is not None:
            return
        if self.remote.running():
            self.remote.stop()
        if self.panel.running():
            self.panel.stop()
        path = self.port()
        if not path:
            QMessageBox.information(self, title, "Pick the scanner's port in the toolbar first.")
            return
        dialog = QProgressDialog(title, "", 0, 0, self)
        dialog.setWindowTitle(title)
        dialog.setCancelButton(None)
        dialog.setWindowModality(Qt.WindowModality.WindowModal)
        dialog.setMinimumDuration(0)
        dialog.setMinimumWidth(420)
        job = device.Job(path, work)
        job.stage.connect(dialog.setLabelText)

        def step(done_blocks: int, total: int) -> None:
            dialog.setMaximum(total)
            dialog.setValue(done_blocks)

        job.progress.connect(step)

        def finished(result: object) -> None:
            dialog.close()
            job.wait(2000)  # let run() return before the last reference to the thread goes
            self.job = None
            done(result)

        job.finished_with.connect(finished)
        self.job = job
        job.start()
        dialog.show()

    def read_scanner(self) -> None:
        """Read the scanner's memory into the editor."""
        if not self._keep_going():
            return

        def work(port: Port, progress: transfer.Progress, stage: transfer.Stage) -> object:
            stage("Reading the scanner's memory (about 8 seconds)")
            return transfer.download(port, time.sleep, progress)

        def done(result: object) -> None:
            if isinstance(result, Err):
                self.log.warning("Read failed", extra={"ev": "read.failed", "reason": result.kind})
                QMessageBox.warning(self, "Read from scanner", result.msg)
            elif isinstance(result, bytes):
                self.log.info("Read the scanner", extra={"ev": "read.done"})
                self._adopt(result, None, FileFormat.IMAGE, "scanner")
                self.statusBar().showMessage("Read the scanner's memory.", 8000)

        self.run_job("Read from scanner", work, done)

    def write_scanner(self) -> None:
        """Back up the scanner, write the image, and check it, after asking."""
        backups = data_folder() / "backups"
        note = (
            "\n\nThis memory was not read from a scanner. It will replace everything programmed on it."
            if self.origin == "new" else ""
        )
        answer = QMessageBox.question(
            self,
            "Write to scanner",
            f"Write this memory to the scanner on {self.port() or '(no port)'}?\n\n"
            "First the scanner's current memory is read and saved as a backup in\n"
            f"{backups}\n"
            "Then this memory is written and read back to check it (about 45 seconds in all).\n\n"
            "Keep the scanner on its normal scan or hold screen and leave the cable in." + note,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        image = self.history.present

        def work(port: Port, progress: transfer.Progress, stage: transfer.Stage) -> object:
            return transfer.safe_write(port, image, backups, time.sleep, stage, progress, datetime.now)

        def done(result: object) -> None:
            if isinstance(result, Err):
                self.log.warning("Write failed", extra={"ev": "write.failed", "reason": result.kind})
                QMessageBox.critical(self, "Write to scanner", result.msg)
            elif isinstance(result, transfer.WriteReport):
                self.log.info("Wrote the scanner", extra={"ev": "write.done", "path": result.backup.name})
                self.history = hist.mark_saved(self.history) if self.path is None else self.history
                self._status()
                QMessageBox.information(
                    self, "Write to scanner",
                    f"Written and checked: the scanner now holds this memory.\n\nBackup of what it held before:\n"
                    f"{result.backup}",
                )

        self.run_job("Write to scanner", work, done)

    def test_scanner(self) -> None:
        """Check that the scanner answers, without changing anything."""
        def work(port: Port, progress: transfer.Progress, stage: transfer.Stage) -> object:
            stage("Asking the scanner for its status")
            return transfer.ping(port)

        def done(result: object) -> None:
            if isinstance(result, Err):
                QMessageBox.warning(self, "Test connection", result.msg)
            else:
                QMessageBox.information(self, "Test connection", "The scanner answered. The cable and port work.")

        self.run_job("Test connection", work, done)

    def open_backups(self) -> None:
        """Open the backups folder in the file manager."""
        folder = data_folder() / "backups"
        folder.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))

    # ---- misc ----------------------------------------------------------------------------

    def _quick(self, name: str) -> None:
        """Run an overview quick action.

        Args:
            name: "read", "write", "open" or "new".
        """
        {"read": self.read_scanner, "write": self.write_scanner, "open": self.open_file,
         "new": self.new_file}[name]()

    def _quit(self) -> None:
        """Close the window (asks about unsaved edits)."""
        self.close()

    def about(self) -> None:
        """Show what this is and what was verified."""
        QMessageBox.about(
            self,
            "About WS1040 Programmer",
            f"WS1040 Programmer {__version__}\n\n"
            "Reads, edits and writes the memory of a Whistler WS1040 handheld scanner "
            "(and its PSR-500 family siblings) over the USB programming cable.\n\n"
            "The protocol and memory layout come from OpenPSR's published notes. "
            "This program was tested against those documented formats, not on a real WS1040. "
            "Every write keeps a backup first.",
        )

    def cable_help(self) -> None:
        """Explain the cable and the usual fixes."""
        QMessageBox.information(
            self,
            "Cable and connection",
            "Use the WS1040's USB programming cable (or a 3.3 V USB serial adapter wired as a crossover "
            "to a 3.5 mm stereo plug: tip = scanner TX, ring = scanner RX).\n\n"
            "• Leave the scanner on its normal scan or hold screen. Do not use its Clone menu.\n"
            "• The port is usually /dev/ttyUSB0. If it won't open, add your user to the dialout group "
            "(on Guix, supplementary-groups in your system configuration) and log in again.\n"
            "• After a transfer, wait about 10 seconds before the next one.",
        )

    def closeEvent(self, event: QCloseEvent) -> None:
        """Ask about unsaved edits, stop the remote control and remember the window.

        Args:
            event: The close request.
        """
        if self.job is not None:
            QMessageBox.information(self, "Busy", "Wait for the scanner transfer to finish.")
            event.ignore()
            return
        if not self._keep_going():
            event.ignore()
            return
        self.remote.stop()
        self.panel.stop()
        self.settings.setValue("geometry", self.saveGeometry())
        self.log.info("Stopped", extra={"ev": "app.stop", "reason": "window closed"})
        event.accept()
