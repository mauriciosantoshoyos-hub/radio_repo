"""The window's pages, one per area of the scanner's programming (see spec: Window).

Each page shows the current image with refresh() and emits ``edited`` with a new
image; the window keeps the history and refreshes every page.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QSettings, Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QColorDialog,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ws1040.core import csvio, general
from ws1040.core import objects as o
from ws1040.core import tables as t
from ws1040.core.files import restamped_name, safe_name_part
from ws1040.core.fields import Field, FieldValue, by_key, read_field, write_field
from ws1040.core.freq import parse_mhz, units_to_mhz
from ws1040.core.image import OBJECT_COUNT, checksum_ok
from ws1040.core.result import Err, Result
from ws1040.ui import editors
from ws1040.ui.widgets import Card, FieldForm, LcdScreen, Section


class Page(QWidget):
    """A titled page. Subclasses fill ``body`` and implement refresh()."""

    edited = Signal(bytes)

    def __init__(self, title: str, subtitle: str, scroll: bool = False) -> None:
        """Build the header and an empty body.

        Args:
            title: Big heading.
            subtitle: One line under it.
            scroll: True to put the body in a scroll area (long forms).
        """
        super().__init__()
        self.setObjectName("page")
        self.image = b""
        outer = QVBoxLayout(self)
        outer.setContentsMargins(24, 18, 24, 18)
        heading = QLabel(title)
        heading.setObjectName("title")
        sub = QLabel(subtitle)
        sub.setObjectName("subtitle")
        sub.setWordWrap(True)
        outer.addWidget(heading)
        outer.addWidget(sub)
        self.body = QWidget()
        self.box = QVBoxLayout(self.body)
        self.box.setContentsMargins(0, 10, 0, 0)
        if scroll:
            area = QScrollArea()
            area.setWidgetResizable(True)
            area.setWidget(self.body)
            outer.addWidget(area, 1)
        else:
            outer.addWidget(self.body, 1)

    def refresh(self, image: bytes) -> None:
        """Show an image.

        Args:
            image: The whole image.
        """
        self.image = image


class FormPage(Page):
    """A page that is one Field form over the image."""

    def __init__(self, title: str, subtitle: str, sections: tuple[Section, ...]) -> None:
        """Build the form.

        Args:
            title: Heading.
            subtitle: One line under it.
            sections: The Field groups shown.
        """
        super().__init__(title, subtitle, scroll=True)
        self.sections = sections
        self.form = FieldForm(self.write, columns=2)
        self.form.changed.connect(self.edited.emit)
        self.box.addWidget(self.form)

    def write(self, buf: bytes, field: Field, value: FieldValue) -> Result[bytes]:
        """Write one Field; subclasses add checks.

        Args:
            buf: The image.
            field: The Field.
            value: The new value.
        """
        return write_field(buf, field, value)

    def refresh(self, image: bytes) -> None:
        """Show an image in the form."""
        super().refresh(image)
        self.form.load(image, self.sections)


# ---- overview -----------------------------------------------------------------------


class OverviewPage(Page):
    """A summary of what is programmed, with the scanner's welcome screen."""

    action = Signal(str)
    learn = Signal()
    dismiss_learn = Signal()

    def __init__(self, lcd: str, ink: str) -> None:
        """Build the cards, screen and quick actions.

        Args:
            lcd: Screen backlight color.
            ink: Screen character color.
        """
        super().__init__("Overview", "Everything programmed in the open memory, at a glance.")
        self.offer = QGroupBox("New to scanners?")
        offer_row = QHBoxLayout(self.offer)
        offer_text = QLabel(
            "The built-in guide explains frequencies, trunking and every button on the WS1040, "
            "with step-by-step practice. You can always open it later from Help or the Learn page."
        )
        offer_text.setWordWrap(True)
        open_guide = QPushButton("Open the guide")
        open_guide.setObjectName("primary")
        open_guide.clicked.connect(self.learn.emit)
        not_now = QPushButton("Not now")
        not_now.clicked.connect(self._dismiss)
        offer_row.addWidget(offer_text, 1)
        offer_row.addWidget(open_guide)
        offer_row.addWidget(not_now)
        self.box.addWidget(self.offer)
        top = QHBoxLayout()
        self.lcd_view = LcdScreen(lcd, ink)
        top.addWidget(self.lcd_view, 2)
        quick = QGroupBox("Get started")
        q = QVBoxLayout(quick)
        for label, name, primary in (
            ("Read from scanner", "read", True),
            ("Write to scanner", "write", False),
            ("Open a file", "open", False),
            ("Start a new memory", "new", False),
        ):
            button = QPushButton(label)
            if primary:
                button.setObjectName("primary")
            button.clicked.connect(lambda _=False, n=name: self.action.emit(n))
            q.addWidget(button)
        q.addStretch(1)
        top.addWidget(quick, 1)
        self.box.addLayout(top)

        grid = QGridLayout()
        self.cards = {key: Card(label) for key, label in (
            ("channels", "Channels"), ("systems", "Trunking systems"), ("talkgroups", "Talkgroups"),
            ("searches", "Searches and sweepers"), ("lists", "Scan lists on"), ("lockouts", "Search lockouts"),
        )}
        for i, card in enumerate(self.cards.values()):
            grid.addWidget(card, i // 3, i % 3)
        self.box.addLayout(grid)

        memory = QGroupBox("Memory")
        m = QVBoxLayout(memory)
        self.bar = QProgressBar()
        self.bar.setRange(0, OBJECT_COUNT)
        self.usage = QLabel()
        self.usage.setObjectName("muted")
        m.addWidget(self.bar)
        m.addWidget(self.usage)
        self.box.addWidget(memory)

        checks = QGroupBox("Checks")
        c = QVBoxLayout(checks)
        self.problems = QListWidget()
        self.problems.setMaximumHeight(140)
        c.addWidget(self.problems)
        self.box.addWidget(checks)
        self.box.addStretch(1)

    def show_offer(self, visible: bool) -> None:
        """Show or hide the first-run guide offer.

        Args:
            visible: True to show it.
        """
        self.offer.setVisible(visible)

    def _dismiss(self) -> None:
        """Hide the offer and remember that."""
        self.offer.hide()
        self.dismiss_learn.emit()

    def refresh(self, image: bytes) -> None:
        """Count what the image holds and check it."""
        super().refresh(image)
        items = o.things(image)
        lines = tuple(str(read_field(image, f)).ljust(16)[:16] for f in general.WELCOME)
        self.lcd_view.show_text(lines, frozenset({"S"}), 5)
        counts = {
            "channels": len(o.of_kind(items, o.ObjKind.CHANNEL)),
            "systems": len(o.of_kind(items, o.ObjKind.SYSTEM)),
            "talkgroups": len(o.of_kind(items, o.ObjKind.TALKGROUP)),
            "searches": len(o.of_kind(items, o.ObjKind.SEARCH, o.ObjKind.SWEEPER)),
            "lists": sum(1 for f in general.SCAN_LIST_ENABLED if read_field(image, f)),
            "lockouts": len(general.lockouts(image)),
        }
        for key, value in counts.items():
            self.cards[key].value.setText(str(value))
        used = o.used_slots(image)
        self.bar.setValue(used)
        self.bar.setFormat(f"{used} of {OBJECT_COUNT} slots")
        self.usage.setText(
            "A channel or talkgroup takes 1 slot, a search 2, an EDACS or LTR system 4, "
            "a Motorola or P25 system 10."
        )
        self.problems.clear()
        found = o.problems(image) + (() if checksum_ok(image) else ("The settings checksum is wrong.",))
        for text in found or ("No problems found.",):
            self.problems.addItem(text)


# ---- channels, searches, trunking -------------------------------------------------------


class EditorPage(Page):
    """A page that is one ThingEditor."""

    def __init__(self, title: str, subtitle: str, editor: editors.ThingEditor) -> None:
        """Wrap an editor.

        Args:
            title: Heading.
            subtitle: One line under it.
            editor: The list-and-detail editor.
        """
        super().__init__(title, subtitle)
        self.editor = editor
        editor.edited.connect(self.edited.emit)
        self.box.addWidget(editor, 1)

    def refresh(self, image: bytes) -> None:
        """Show an image in the editor."""
        super().refresh(image)
        self.editor.refresh(image)


class ChannelsPage(EditorPage):
    """Conventional channels, with CSV import and export."""

    def __init__(self) -> None:
        """Build the page."""
        super().__init__(
            "Channels",
            "Conventional frequencies. Pick a row to edit it; changes apply at once and can be undone.",
            editors.channel_editor(),
        )
        bar = QHBoxLayout()
        bar.addStretch(1)
        importer = QPushButton("Import CSV…")
        importer.clicked.connect(self._import)
        exporter = QPushButton("Export CSV…")
        exporter.clicked.connect(self._export)
        bar.addWidget(importer)
        bar.addWidget(exporter)
        self.box.insertLayout(0, bar)

    def _import(self) -> None:
        """Add channels from a spreadsheet."""
        path, _ = QFileDialog.getOpenFileName(self, "Import channels", "", "CSV files (*.csv)")
        if not path:
            return
        with open(path, encoding="utf-8-sig") as handle:
            result = csvio.import_channels(self.image, handle.read())
        self.edited.emit(result.image)
        report = f"Added {result.added} channel(s)."
        if result.skipped:
            report += "\n\nLeft out:\n" + "\n".join(result.skipped[:20])
        QMessageBox.information(self, "Import channels", report)

    def _export(self) -> None:
        """Save every channel to a spreadsheet."""
        default = restamped_name(datetime.now(), "ws1040-channels.csv")
        path, _ = QFileDialog.getSaveFileName(self, "Export channels", _in_last_dir(default),
                                              "CSV files (*.csv)")
        if path:
            with open(path, "w", encoding="utf-8", newline="") as handle:
                handle.write(csvio.export_channels(self.image))
            _remember_dir(path)


class SearchesPage(EditorPage):
    """Limit searches, service searches and spectrum sweepers."""

    def __init__(self) -> None:
        """Build the page."""
        super().__init__(
            "Searches",
            "Limit searches between two frequencies, service searches by band, and spectrum sweepers.",
            editors.search_editor(),
        )


class TrunkingPage(Page):
    """Trunking systems and their talkgroups."""

    def __init__(self) -> None:
        """Build the systems list and the tabs."""
        super().__init__(
            "Trunking",
            "Motorola, P25, EDACS and LTR systems. Each system needs at least one talkgroup to be scanned.",
        )
        self._head: int | None = None
        self._fmt = 0

        left = QWidget()
        lv = QVBoxLayout(left)
        lv.setContentsMargins(0, 0, 0, 0)
        add = QPushButton("+ System")
        add.setObjectName("primary")
        editors.add_menu(add, t.SYSTEM_TYPES, self._add)
        dup = QPushButton("Duplicate")
        dup.clicked.connect(self._duplicate)
        delete = QPushButton("Delete")
        delete.setObjectName("danger")
        delete.clicked.connect(self._delete)
        row = QHBoxLayout()
        for b in (add, dup, delete):
            row.addWidget(b)
        lv.addLayout(row)
        self.systems = QListWidget()
        self.systems.currentItemChanged.connect(self._picked)
        lv.addWidget(self.systems, 1)

        self.tabs = QTabWidget()
        settings_tab = QWidget()
        sv = QVBoxLayout(settings_tab)
        type_row = QFormLayout()
        self.stype = QComboBox()
        self.stype.addItems(list(t.SYSTEM_TYPES))
        self.stype.activated.connect(self._type_changed)
        type_row.addRow("System type", self.stype)
        sv.addLayout(type_row)
        self.settings = FieldForm(o.edit_field)
        self.settings.changed.connect(self._stream_changed)
        sv.addWidget(self.settings)
        self.tabs.addTab(_scrolled(settings_tab), "System")

        self.lcns = FieldForm(o.edit_field)
        self.lcns.changed.connect(self._stream_changed)
        self.tabs.addTab(_scrolled(self.lcns), "Frequencies")

        self.tables = FieldForm(o.edit_field)
        self.tables.changed.connect(self._stream_changed)
        self.tables_note = QLabel("Custom tables apply to Motorola and P25 systems set to Custom tables.")
        self.tables_note.setObjectName("muted")
        tables_tab = QWidget()
        tv = QVBoxLayout(tables_tab)
        tv.addWidget(self.tables_note)
        tv.addWidget(self.tables)
        self.tables_index = self.tabs.addTab(_scrolled(tables_tab), "Custom tables")

        tg_tab = QWidget()
        gv = QVBoxLayout(tg_tab)
        tools = QHBoxLayout()
        tools.addWidget(QLabel("Show IDs as"))
        self.fmt = QComboBox()
        self.fmt.addItems(list(t.TGID_FORMATS))
        self.fmt.activated.connect(self._fmt_changed)
        tools.addWidget(self.fmt)
        tools.addStretch(1)
        imp = QPushButton("Import CSV…")
        imp.clicked.connect(self._import)
        exp = QPushButton("Export CSV…")
        exp.clicked.connect(self._export)
        tools.addWidget(imp)
        tools.addWidget(exp)
        gv.addLayout(tools)
        self.talkgroups = editors.talkgroup_editor(lambda: self._head, lambda: self._fmt)
        self.talkgroups.edited.connect(self.edited.emit)
        gv.addWidget(self.talkgroups, 1)
        self.tabs.addTab(tg_tab, "Talkgroups")

        split = QSplitter()
        split.addWidget(left)
        split.addWidget(self.tabs)
        split.setStretchFactor(0, 1)
        split.setStretchFactor(1, 4)
        self.box.addWidget(split, 1)

    def system(self) -> o.Thing | None:
        """Return the chosen system, if any."""
        return None if self._head is None else o.find(self.image, self._head)

    def refresh(self, image: bytes) -> None:
        """Show an image: the systems list, then the chosen system."""
        super().refresh(image)
        found = o.of_kind(o.things(image), o.ObjKind.SYSTEM)
        if self._head not in {s.head for s in found}:
            self._head = found[0].head if found else None
        self.systems.blockSignals(True)
        self.systems.clear()
        for s in found:
            count = len(o.talkgroups_of(o.things(image), s.head))
            name = s.stream[2:18].decode("ascii", "replace").strip()
            item = QListWidgetItem(f"{name}\n{t.SYSTEM_TYPES[o.system_type(s.stream)]} · {count} talkgroups")
            item.setData(Qt.ItemDataRole.UserRole, s.head)
            self.systems.addItem(item)
            if s.head == self._head:
                self.systems.setCurrentItem(item)
        self.systems.blockSignals(False)
        self._show()

    def _show(self) -> None:
        """Show the chosen system in every tab."""
        system = self.system()
        self.tabs.setEnabled(system is not None)
        self.talkgroups.refresh(self.image)
        if system is None:
            return
        stype = o.system_type(system.stream)
        self.stype.setCurrentIndex(stype)
        self.settings.load(system.stream, (("Settings", o.system_fields(stype)),))
        self.lcns.load(system.stream, (("LCN 1-16", o.LCN_FIELDS[:16]), ("LCN 17-32", o.LCN_FIELDS[16:])))
        motorola = o.is_motorola_family(stype) and stype != 3
        self.tabs.setTabEnabled(self.tables_index, motorola)
        if motorola:
            self.tables.load(system.stream, tuple((f"Row {r}", o.table_row_fields(r)) for r in range(16)))

    def _picked(self, item: QListWidgetItem | None, _old: QListWidgetItem | None) -> None:
        """Follow the systems list.

        Args:
            item: The new current row.
            _old: The previous row (unused).
        """
        if item is not None:
            self._head = int(item.data(Qt.ItemDataRole.UserRole))
            self._show()

    def _stream_changed(self, stream: bytes) -> None:
        """Turn an edited system stream into an edited image.

        Args:
            stream: The new stream.
        """
        system = self.system()
        if system is not None:
            self.edited.emit(o.update(self.image, system, stream))

    def _type_changed(self, stype: int) -> None:
        """Change the system's type, resizing its chain when needed.

        Args:
            stype: The new type.
        """
        system = self.system()
        if system is None or stype == o.system_type(system.stream):
            return
        out = o.change_system_type(self.image, system, stype)
        if isinstance(out, Err):
            QMessageBox.warning(self, "System type", out.msg)
            self._show()
            return
        self.edited.emit(out)

    def _add(self, stype: int) -> None:
        """Add a system.

        Args:
            stype: Its type.
        """
        out = o.new_system(self.image, stype, "New system")
        if isinstance(out, Err):
            QMessageBox.warning(self, "Add system", out.msg)
            return
        self._head = out[1]
        self.edited.emit(out[0])

    def _duplicate(self) -> None:
        """Copy the chosen system (without talkgroups)."""
        system = self.system()
        if system is None:
            return
        out = o.duplicate(self.image, system)
        if isinstance(out, Err):
            QMessageBox.warning(self, "Duplicate system", out.msg)
            return
        self._head = out[1]
        self.edited.emit(out[0])

    def _delete(self) -> None:
        """Delete the chosen system and its talkgroups, after asking."""
        system = self.system()
        if system is None:
            return
        count = len(o.talkgroups_of(o.things(self.image), system.head))
        answer = QMessageBox.question(
            self, "Delete system", f"Delete this system and its {count} talkgroup(s)? You can undo this."
        )
        if answer == QMessageBox.StandardButton.Yes:
            self._head = None
            self.edited.emit(o.delete(self.image, system))

    def _fmt_changed(self, fmt: int) -> None:
        """Show talkgroup IDs in another format.

        Args:
            fmt: 0 decimal, 1 hex, 2 native.
        """
        self._fmt = fmt
        self.talkgroups.refresh(self.image)

    def _import(self) -> None:
        """Add talkgroups from a spreadsheet."""
        system = self.system()
        if system is None:
            return
        path, _ = QFileDialog.getOpenFileName(self, "Import talkgroups", "", "CSV files (*.csv)")
        if not path:
            return
        with open(path, encoding="utf-8-sig") as handle:
            result = csvio.import_talkgroups(self.image, system, handle.read(), self._fmt)
        self.edited.emit(result.image)
        report = f"Added {result.added} talkgroup(s)."
        if result.skipped:
            report += "\n\nLeft out:\n" + "\n".join(result.skipped[:20])
        QMessageBox.information(self, "Import talkgroups", report)

    def _export(self) -> None:
        """Save this system's talkgroups to a spreadsheet."""
        system = self.system()
        if system is None:
            return
        label = safe_name_part(system.stream[2:18].decode("ascii", "replace"), "system")
        default = restamped_name(datetime.now(), f"ws1040-talkgroups-{label}.csv")
        path, _ = QFileDialog.getSaveFileName(self, "Export talkgroups", _in_last_dir(default),
                                              "CSV files (*.csv)")
        if path:
            with open(path, "w", encoding="utf-8", newline="") as handle:
                handle.write(csvio.export_talkgroups(self.image, system, self._fmt))
            _remember_dir(path)


def _app_settings() -> QSettings:
    """Return the app's remembered choices (the same store app.py opens)."""
    return QSettings(QSettings.Format.IniFormat, QSettings.Scope.UserScope,
                     "ws1040-programmer", "ws1040-programmer")


def _in_last_dir(name: str) -> str:
    """Return the path to suggest in a save dialog: the folder the app last used, plus a name.

    Args:
        name: The file name to suggest, such as "2026-12-25T130645-ws1040-channels.csv".
    """
    return str(Path(str(_app_settings().value("last_dir", str(Path.home())))) / name)


def _remember_dir(path: str) -> None:
    """Remember the folder of a file the user just saved, for the next dialog.

    Args:
        path: The saved file's path.
    """
    _app_settings().setValue("last_dir", str(Path(path).parent))


def _scrolled(widget: QWidget) -> QScrollArea:
    """Return a widget inside a scroll area.

    Args:
        widget: What to scroll.
    """
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setWidget(widget)
    return area


# ---- scan lists ----------------------------------------------------------------------------


class ScanListsPage(Page):
    """Scan list names, which lists scan, and the default list."""

    def __init__(self) -> None:
        """Build the table."""
        super().__init__(
            "Scan lists",
            "Twenty lists plus Favorites and Skywarn. Put channels and talkgroups in lists on their own pages.",
        )
        top = QFormLayout()
        self.default = QComboBox()
        self.default.addItems(list(t.DEFAULT_SCAN_LIST))
        self.default.activated.connect(self._default_changed)
        top.addRow("Default scan list", self.default)
        self.box.addLayout(top)
        self.table = QTableWidget(20, 4)
        self.table.setHorizontalHeaderLabels(["On", "List", "Name", "Members"])
        self.table.verticalHeader().hide()
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.table.itemChanged.connect(self._item_changed)
        self.box.addWidget(self.table, 1)
        self.note = QLabel()
        self.note.setObjectName("error")
        self.box.addWidget(self.note)

    def refresh(self, image: bytes) -> None:
        """Show list names, switches and member counts."""
        super().refresh(image)
        items = o.things(image)
        counts = {n: sum(1 for x in items if x.kind is not o.ObjKind.SYSTEM and n in o.scan_lists(x.stream))
                  for n in range(1, 21)}
        self.table.blockSignals(True)
        for r in range(20):
            on = QTableWidgetItem()
            on.setFlags(Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEnabled)
            on.setCheckState(Qt.CheckState.Checked if read_field(image, general.SCAN_LIST_ENABLED[r])
                             else Qt.CheckState.Unchecked)
            self.table.setItem(r, 0, on)
            num = QTableWidgetItem(str(r + 1))
            num.setFlags(Qt.ItemFlag.ItemIsEnabled)
            self.table.setItem(r, 1, num)
            self.table.setItem(r, 2, QTableWidgetItem(str(read_field(image, general.SCAN_LIST_NAMES[r]))))
            members = QTableWidgetItem(str(counts[r + 1]))
            members.setFlags(Qt.ItemFlag.ItemIsEnabled)
            self.table.setItem(r, 3, members)
        self.table.blockSignals(False)
        self.default.setCurrentIndex(int(read_field(image, general.SCANNING[0])))

    def _item_changed(self, item: QTableWidgetItem) -> None:
        """Store a renamed list or a switched one.

        Args:
            item: The changed cell.
        """
        r = item.row()
        if item.column() == 0:
            out = write_field(self.image, general.SCAN_LIST_ENABLED[r], item.checkState() == Qt.CheckState.Checked)
        elif item.column() == 2:
            out = write_field(self.image, general.SCAN_LIST_NAMES[r], item.text())
        else:
            return
        if isinstance(out, Err):
            self.note.setText(out.msg)
            self.refresh(self.image)
        else:
            self.note.clear()
            self.edited.emit(out)

    def _default_changed(self, index: int) -> None:
        """Store the default scan list.

        Args:
            index: 0 none, 1-20, 21 Favorites, 22 Skywarn.
        """
        out = write_field(self.image, general.SCANNING[0], index)
        if not isinstance(out, Err):
            self.edited.emit(out)


# ---- settings, weather, advanced, lockouts ---------------------------------------------------


class SettingsPage(FormPage):
    """Display, sound, battery, scanning, welcome text, quick text and LED colors."""

    def __init__(self) -> None:
        """Build the form and the LED color buttons."""
        super().__init__(
            "Scanner settings",
            "How the scanner looks, sounds and scans. Welcome text shows when it turns on.",
            (("Welcome text", general.WELCOME),) + general.SECTIONS + (("Quick text", general.QUICK_TEXT),),
        )
        leds = QGroupBox("LED colors (objects pick one of these by number)")
        row = QHBoxLayout(leds)
        self.leds: list[QPushButton] = []
        for n in range(8):
            button = QPushButton(f"{n} {t.LED_COLORS[n]}")
            button.clicked.connect(lambda _=False, n=n: self._pick_led(n))
            self.leds.append(button)
            row.addWidget(button)
        self.box.insertWidget(0, leds)

    def refresh(self, image: bytes) -> None:
        """Show settings and LED colors."""
        super().refresh(image)
        for n, (r, g, b) in enumerate(general.led_presets(image)):
            ink = "#000000" if r * 0.3 + g * 0.6 + b * 0.1 > 140 else "#ffffff"
            self.leds[n].setStyleSheet(
                f"background: rgb({r},{g},{b}); color: {ink}; border: 1px solid #8892a0; border-radius: 8px;"
            )

    def _pick_led(self, n: int) -> None:
        """Choose a new color for an LED preset.

        Args:
            n: Preset 0..7.
        """
        r, g, b = general.led_presets(self.image)[n]
        color = QColorDialog.getColor(QColor(r, g, b), self, f"LED color {n}")
        if color.isValid():
            self.edited.emit(general.set_led_preset(self.image, n, (color.red(), color.green(), color.blue())))


class WeatherPage(FormPage):
    """Weather priority and the ten SAME alert entries."""

    def __init__(self) -> None:
        """Build the form."""
        super().__init__(
            "Weather and SAME",
            "Weather alerts. A SAME entry names a county code (6 digits, * for any) and an event (*** for all).",
            (("Weather", general.WEATHER),)
            + tuple((f"SAME entry {n + 1}", general.same_fields(n)) for n in range(general.SAME_COUNT)),
        )

    def write(self, buf: bytes, field: Field, value: FieldValue) -> Result[bytes]:
        """Check SAME codes before writing them.

        Args:
            buf: The image.
            field: The Field.
            value: The new value.
        """
        if field.key.endswith("_loc") and isinstance(value, str):
            ok = general.check_same_location(value)
            if isinstance(ok, Err):
                return ok
        if field.key.endswith("_event") and isinstance(value, str) and value.upper() not in t.SAME_EVENTS:
            return Err("bad_event", "Use *** for all, or a three-letter NWS code such as TOR or SVR.")
        if isinstance(value, str) and field.key.endswith("_event"):
            value = value.upper()
        return write_field(buf, field, value)


class AdvancedPage(FormPage):
    """Timers and thresholds most people never change."""

    def __init__(self) -> None:
        """Build the form."""
        half = len(general.ADVANCED) // 2
        super().__init__(
            "Advanced",
            "Timers and thresholds. The defaults are in each tooltip; change these only for a reason.",
            (("Squelch and decoding", general.ADVANCED[:half]), ("Trunking and ZeroMatic", general.ADVANCED[half:])),
        )


class LockoutsPage(Page):
    """Frequencies that searches and sweepers skip."""

    def __init__(self) -> None:
        """Build the list and its buttons."""
        super().__init__("Search lockouts", "Up to 250 frequencies that searches and sweepers skip.")
        row = QHBoxLayout()
        self.entry = QLineEdit()
        self.entry.setPlaceholderText("Frequency in MHz, such as 462.5625")
        self.entry.returnPressed.connect(self._add)
        add = QPushButton("Add")
        add.setObjectName("primary")
        add.clicked.connect(self._add)
        remove = QPushButton("Remove selected")
        remove.setObjectName("danger")
        remove.clicked.connect(self._remove)
        for w in (self.entry, add, remove):
            row.addWidget(w)
        self.box.addLayout(row)
        self.note = QLabel()
        self.note.setObjectName("error")
        self.box.addWidget(self.note)
        self.list = QListWidget()
        self.list.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.box.addWidget(self.list, 1)
        self.count = QLabel()
        self.count.setObjectName("muted")
        self.box.addWidget(self.count)

    def refresh(self, image: bytes) -> None:
        """Show the lockouts."""
        super().refresh(image)
        self.list.clear()
        found = general.lockouts(image)
        for f in found:
            item = QListWidgetItem(f"{units_to_mhz(f)} MHz")
            item.setData(Qt.ItemDataRole.UserRole, f)
            self.list.addItem(item)
        self.count.setText(f"{len(found)} of {general.LOCKOUT_CAPACITY}")

    def _add(self) -> None:
        """Add the typed frequency."""
        freq = parse_mhz(self.entry.text())
        if isinstance(freq, Err):
            self.note.setText(freq.msg)
            return
        out = general.set_lockouts(self.image, general.lockouts(self.image) + (freq,))
        if isinstance(out, Err):
            self.note.setText(out.msg)
            return
        self.note.clear()
        self.entry.clear()
        self.edited.emit(out)

    def _remove(self) -> None:
        """Remove the selected frequencies."""
        gone = {int(i.data(Qt.ItemDataRole.UserRole)) for i in self.list.selectedItems()}
        out = general.set_lockouts(self.image, tuple(f for f in general.lockouts(self.image) if f not in gone))
        if not isinstance(out, Err):
            self.edited.emit(out)


def field_value(image: bytes, fields: tuple[Field, ...], key: str) -> FieldValue:
    """Return one setting's value by key (used by the window's status bar).

    Args:
        image: The whole image.
        fields: Where the Field is.
        key: Its key.
    """
    return read_field(image, by_key(fields, key))

