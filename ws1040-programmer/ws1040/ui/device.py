"""Work that talks to the scanner, off the GUI thread, and the two pages that use it live.

Jobs open the port, run one shell function and close the port. The remote
control keeps the port open while its page is running (see spec: Threads).
"""

from __future__ import annotations

import queue
import time
from pathlib import Path
from typing import Callable

from PySide6.QtCore import QThread, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPaintEvent
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFileDialog,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ws1040.core import remote
from ws1040.core.files import stamped_name
from ws1040.core.result import Err, Result
from ws1040.core.vscanner import FOLDER_COUNT, FolderInfo, image_to_folder
from ws1040.shell import transfer
from ws1040.shell.serialport import UNPLUGGED, OpenPort, Port, SerialPort, means_unplugged
from ws1040.ui import exportdir
from ws1040.ui.pages import Page
from ws1040.ui.widgets import LcdScreen

Work = Callable[[Port, transfer.Progress, transfer.Stage], object]


class Job(QThread):
    """Runs one piece of scanner work on a worker thread."""

    progress = Signal(int, int)
    stage = Signal(str)
    finished_with = Signal(object)

    def __init__(self, path: str, work: Work,
                 opener: Callable[[str], Result[OpenPort]] = SerialPort.open) -> None:
        """Prepare the job.

        Args:
            path: The serial port to open.
            work: What to do with the open port; its return value is emitted.
            opener: Opens the port; tests pass a fake.
        """
        super().__init__()
        self._path, self._work, self._open = path, work, opener

    def run(self) -> None:
        """Open the port, do the work, close the port, report."""
        port = self._open(self._path)
        if isinstance(port, Err):
            self.finished_with.emit(port)
            return
        try:
            result = self._work(port, self.progress.emit, self.stage.emit)
        except OSError as exc:
            result = Err("unplugged", UNPLUGGED) if means_unplugged(exc) else Err("port_error", f"The port failed: {exc}")
        except Exception as exc:  # a bug in a shell function must not kill the window
            result = Err("crash", f"Something went wrong: {exc}")
        finally:
            port.close()
        self.finished_with.emit(result)


class RemoteWorker(QThread):
    """Polls the scanner's status and screen, and sends queued key presses."""

    polled = Signal(object, object)
    failed = Signal(str)
    ended = Signal(str)  # the link stopped for good (cable unplugged, port gone): why

    def __init__(self, path: str, opener: Callable[[str], Result[OpenPort]] = SerialPort.open) -> None:
        """Prepare the worker.

        Args:
            path: The serial port.
            opener: Opens the port; tests pass a fake.
        """
        super().__init__()
        self._path, self._open = path, opener
        self._keys: queue.Queue[tuple[str, ...]] = queue.Queue()
        self._running = True

    def press(self, key: str) -> None:
        """Queue a key press.

        Args:
            key: A name from remote.KEYS.
        """
        self._keys.put((key,))

    def sequence(self, keys: tuple[str, ...]) -> None:
        """Queue several key presses, sent in order with the right gaps.

        Args:
            keys: Names from remote.KEYS.
        """
        self._keys.put(keys)

    def stop(self) -> None:
        """Ask the loop to end."""
        self._running = False

    def run(self) -> None:
        """Poll until stopped."""
        port = self._open(self._path)
        if isinstance(port, Err):
            self.ended.emit(port.msg)
            return
        misses = 0
        # Nothing may escape run(): an exception here would reach the app's error
        # handler on this worker thread, where showing a window crashes Qt.
        try:
            while self._running:
                while not self._keys.empty():
                    transfer.press_sequence(port, self._keys.get(), time.sleep)
                status, screen = transfer.poll(port)
                misses = 0 if status or screen else misses + 1
                if misses == 10:
                    self.failed.emit("The scanner stopped answering.")
                self.polled.emit(status, screen)
                time.sleep(0.08)
        except OSError as exc:
            self.ended.emit(UNPLUGGED if means_unplugged(exc) else f"The live link stopped: {exc}")
        except Exception as exc:  # noqa: BLE001 - any failure ends the link, never the app
            self.ended.emit(f"The live link stopped: {exc}")
        finally:
            port.close()


class Led(QWidget):
    """A round light showing the scanner's LED color."""

    def __init__(self) -> None:
        """Start dark."""
        super().__init__()
        self.color = QColor(0, 0, 0)
        self.setFixedSize(28, 28)

    def paintEvent(self, event: QPaintEvent) -> None:
        """Draw the light."""
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setBrush(self.color if self.color.value() > 10 else QColor("#30363d"))
        p.setPen(QColor("#20242a"))
        p.drawEllipse(2, 2, 24, 24)
        p.end()


# Laid out like the handheld: soft keys, then mode keys, navigation and the number pad.
KEYPAD: tuple[tuple[str, ...], ...] = (
    ("F1", "F2", "F3", "LIGHT"),
    ("FUNC", "PGM", "L/O", "PRI"),
    ("SCAN", "MAN", "SRCH", "WX"),
    ("TUNE", "FAV", "ATT", "PSE"),
    ("LEFT", "UP", "DOWN", "RIGHT"),
    ("1", "2", "3", "SEL"),
    ("4", "5", "6", "CLR"),
    ("7", "8", "9", "ENT"),
    (".", "0"),
)
KEY_LABELS = {"UP": "▲", "DOWN": "▼", "LEFT": "◀", "RIGHT": "▶", "LIGHT": "☀", "PSE": "PAUSE"}


class RemotePage(Page):
    """See the scanner's screen and press its keys over the cable."""

    started = Signal()

    def __init__(self, port: Callable[[], str], lcd: str, ink: str) -> None:
        """Build the screen, readouts and keypad.

        Args:
            port: Returns the port chosen in the toolbar.
            lcd: Screen backlight color.
            ink: Screen character color.
        """
        super().__init__(
            "Remote control",
            "A one-to-one copy of the scanner's screen and keypad, for practice and the guide. "
            "For one-click controls, use the Live panel.",
        )
        self._port = port
        self.worker: RemoteWorker | None = None
        self._retiring: list[RemoteWorker] = []  # stopped workers still finishing
        self.opener: Callable[[str], Result[OpenPort]] = SerialPort.open  # tests swap in a fake
        row = QHBoxLayout()
        left = QVBoxLayout()
        self.lcd_view = LcdScreen(lcd, ink)
        self.lcd_view.setMinimumSize(460, 190)
        left.addWidget(self.lcd_view)
        readout = QHBoxLayout()
        self.led = Led()
        self.mode = QLabel("Not connected")
        self.mode.setObjectName("subtitle")
        self.freq = QLabel("")
        self.freq.setObjectName("title")
        self.signal = QLabel("")
        self.battery = QLabel("")
        for w in (self.led, self.mode, self.freq, self.signal, self.battery):
            readout.addWidget(w)
        readout.addStretch(1)
        left.addLayout(readout)
        self.toggle = QPushButton("Connect")
        self.toggle.setObjectName("primary")
        self.toggle.clicked.connect(self._toggle)
        left.addWidget(self.toggle)
        left.addStretch(1)
        row.addLayout(left, 3)

        pad = QGroupBox("Keypad")
        grid = QGridLayout(pad)
        self.keys: list[QPushButton] = []
        for r, names in enumerate(KEYPAD):
            for c, name in enumerate(names):
                button = QPushButton(KEY_LABELS.get(name, name))
                button.setObjectName("key")
                button.clicked.connect(lambda _=False, n=name: self._press(n))
                button.setEnabled(False)
                self.keys.append(button)
                grid.addWidget(button, r, c)
        row.addWidget(pad, 2)
        self.box.addLayout(row)
        note = QLabel("Holding a key is not supported over the cable. Disconnect before reading or writing.")
        note.setObjectName("muted")
        self.box.addWidget(note)
        self.box.addStretch(1)

    def running(self) -> bool:
        """Return True while the remote control holds the port."""
        return self.worker is not None

    def stop(self) -> None:
        """Stop the remote control and free the port."""
        if self.worker:
            self.worker.stop()
            if not self.worker.wait(3000):
                self._retiring.append(self.worker)  # dropping a running QThread aborts the app
            self.worker = None
        self.toggle.setText("Connect")
        self.mode.setText("Not connected")
        for b in self.keys:
            b.setEnabled(False)

    def _toggle(self) -> None:
        """Start or stop."""
        if self.worker:
            self.stop()
            return
        path = self._port()
        if not path:
            self.mode.setText("Pick the scanner's port in the toolbar first.")
            return
        self.started.emit()
        self.worker = RemoteWorker(path, self.opener)
        self.worker.polled.connect(self._show, Qt.ConnectionType.QueuedConnection)
        self.worker.failed.connect(self._failed, Qt.ConnectionType.QueuedConnection)
        self.worker.ended.connect(self._ended, Qt.ConnectionType.QueuedConnection)
        self.worker.start()
        self.toggle.setText("Disconnect")
        self.mode.setText("Connecting…")
        for b in self.keys:
            b.setEnabled(True)

    def _press(self, key: str) -> None:
        """Send a key.

        Args:
            key: A name from remote.KEYS.
        """
        if self.worker:
            self.worker.press(key)

    def _failed(self, message: str) -> None:
        """Show why the remote control stopped working.

        Args:
            message: The reason.
        """
        self.mode.setText(message)
        if self.worker and not self.worker.isRunning():
            self.stop()

    def _ended(self, message: str) -> None:
        """Clean up after the link stopped for good, and say why.

        Args:
            message: The reason, such as the cable being unplugged.
        """
        self.stop()
        self.mode.setText(message)

    def _show(self, status: object, screen: object) -> None:
        """Show one poll.

        Args:
            status: A remote.Status or None.
            screen: A remote.Screen or None.
        """
        if isinstance(screen, remote.Screen):
            self.lcd_view.show_text(screen.lines, screen.icons, screen.bars)
        if isinstance(status, remote.Status):
            self.mode.setText(remote.MODES[status.mode] if status.mode >= 0 else "Unknown mode")
            self.freq.setText(f"{status.freq_hz / 1e6:.4f} MHz" if status.freq_hz else "")
            self.signal.setText("Signal" if status.signal else "Quiet")
            self.battery.setText("External power" if status.external_power else f"Battery {status.battery}")
            self.led.color = QColor(*status.led)
            self.led.update()


class VScannerPage(Page):
    """The scanner's 21 V-Scanner folders: saved copies of its whole memory."""

    load_image = Signal(bytes)

    def __init__(self, port: Callable[[], str], image: Callable[[], bytes], run: Callable[[str, Work, Callable[[object], None]], None]) -> None:
        """Build the folder table and buttons.

        Args:
            port: Returns the chosen port.
            image: Returns the image being edited.
            run: Starts a Job with a title and calls back with its result.
        """
        super().__init__(
            "V-Scanner folders",
            "The scanner keeps 21 saved copies of its memory. Load one on the scanner with FUNC + PGM. "
            "Writing a folder never changes the scanner's main memory.",
        )
        self._port, self._image, self._run = port, image, run
        self.folders: tuple[FolderInfo, ...] = ()
        bar = QHBoxLayout()
        actions = (
            ("List folders", self._list, "primary"),
            ("Open in editor", self._open, ""),
            ("Save to file…", self._save, ""),
            ("Store current memory here…", self._store, ""),
            ("Erase", self._erase, "danger"),
        )
        for label, fn, name in actions:
            b = QPushButton(label)
            b.setObjectName(name)
            b.clicked.connect(fn)
            bar.addWidget(b)
        bar.addStretch(1)
        self.box.addLayout(bar)
        self.table = QTableWidget(FOLDER_COUNT, 3)
        self.table.setHorizontalHeaderLabels(["Folder", "Name", "State"])
        self.table.verticalHeader().hide()
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        for n in range(FOLDER_COUNT):
            self.table.setItem(n, 0, QTableWidgetItem(f"{n:02d}"))
            self.table.setItem(n, 2, QTableWidgetItem("Not read yet"))
        self.box.addWidget(self.table, 1)

    def _chosen(self) -> int | None:
        """Return the selected folder, telling the person when none is."""
        rows = self.table.selectionModel().selectedRows()
        if not rows:
            QMessageBox.information(self, "V-Scanner", "Pick a folder in the table first.")
            return None
        return rows[0].row()

    def _list(self) -> None:
        """Read every folder's header."""
        def work(port: Port, progress: transfer.Progress, stage: transfer.Stage) -> object:
            stage("Reading folder names")
            return transfer.vs_list(port, time.sleep, progress)
        self._run("List V-Scanner folders", work, self._listed)

    def _listed(self, result: object) -> None:
        """Show the folder list.

        Args:
            result: A tuple of FolderInfo or an Err.
        """
        if isinstance(result, Err):
            QMessageBox.warning(self, "V-Scanner", result.msg)
            return
        if isinstance(result, tuple):
            self.folders = tuple(f for f in result if isinstance(f, FolderInfo))
            for f in self.folders:
                self.table.setItem(f.number, 1, QTableWidgetItem(f.name))
                state = "Empty" if f.empty else ("Saved" if f.valid else "Saved (header check failed)")
                self.table.setItem(f.number, 2, QTableWidgetItem(state))

    def _open(self) -> None:
        """Read a folder into the editor."""
        n = self._chosen()
        if n is None:
            return
        def work(port: Port, progress: transfer.Progress, stage: transfer.Stage) -> object:
            stage(f"Reading folder {n:02d}")
            return transfer.vs_download(port, n, time.sleep)
        self._run("Read V-Scanner folder", work, self._opened)

    def _opened(self, result: object) -> None:
        """Hand a read folder to the editor.

        Args:
            result: An image or an Err.
        """
        if isinstance(result, Err):
            QMessageBox.warning(self, "V-Scanner", result.msg)
        elif isinstance(result, bytes):
            self.load_image.emit(result)

    def _save(self) -> None:
        """Read a folder and save it as an image file."""
        n = self._chosen()
        if n is None:
            return
        from datetime import datetime

        default = stamped_name(datetime.now(), f"ws1040-vscanner-{n:02d}.img")
        settings = exportdir.app_settings()
        path, _ = QFileDialog.getSaveFileName(self, "Save folder", exportdir.save_path(settings, default),
                                              "Memory images (*.img)")
        if not path:
            return
        exportdir.remember(settings, path)

        def work(port: Port, progress: transfer.Progress, stage: transfer.Stage) -> object:
            stage(f"Reading folder {n:02d}")
            return transfer.vs_download(port, n, time.sleep)

        def done(result: object) -> None:
            if isinstance(result, bytes):
                Path(path).write_bytes(result)
            elif isinstance(result, Err):
                QMessageBox.warning(self, "V-Scanner", result.msg)
        self._run("Save V-Scanner folder", work, done)

    def _store(self) -> None:
        """Write the memory being edited into a folder, after asking for a name."""
        n = self._chosen()
        if n is None:
            return
        name, ok = QInputDialog.getText(self, "Store in folder", f"Name for folder {n:02d} (up to 16 characters):")
        if not ok:
            return
        check = image_to_folder(self._image(), name[:16])
        if isinstance(check, Err):
            QMessageBox.warning(self, "V-Scanner", check.msg)
            return
        answer = QMessageBox.question(
            self, "Store in folder", f"Replace whatever is in folder {n:02d} with the memory you are editing?"
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        image = self._image()

        def work(port: Port, progress: transfer.Progress, stage: transfer.Stage) -> object:
            stage(f"Writing folder {n:02d}")
            return transfer.vs_upload(port, n, image, name[:16], time.sleep)
        self._run("Store in V-Scanner folder", work, self._after_change)

    def _erase(self) -> None:
        """Erase a folder, after asking."""
        n = self._chosen()
        if n is None:
            return
        answer = QMessageBox.question(self, "Erase folder", f"Erase folder {n:02d} on the scanner? This cannot be undone.")
        if answer != QMessageBox.StandardButton.Yes:
            return

        def work(port: Port, progress: transfer.Progress, stage: transfer.Stage) -> object:
            stage(f"Erasing folder {n:02d}")
            return transfer.vs_erase(port, n, time.sleep)
        self._run("Erase V-Scanner folder", work, self._after_change)

    def _after_change(self, result: object) -> None:
        """Report a folder write or erase, then list again.

        Args:
            result: None on success, or an Err.
        """
        if isinstance(result, Err):
            QMessageBox.warning(self, "V-Scanner", result.msg)
            return
        self._list()
