"""List-and-detail editors for programmed things: channels, talkgroups, searches.

An editor shows a table of things and a detail form for the selected one. Every
edit becomes a new image, sent up with ``edited`` (see spec: Editing model).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMenu,
    QPushButton,
    QScrollArea,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ws1040.core import objects as o
from ws1040.core import tables as t
from ws1040.core.fields import Field, by_key, read_field
from ws1040.core.freq import units_to_mhz
from ws1040.core.image import put
from ws1040.core.result import Err, Result
from ws1040.ui.widgets import FieldForm, ScanListPicker, Section

Column = tuple[str, Callable[[o.Thing], str]]
Adder = Callable[[bytes], Result[o.Added]]


@dataclass(frozen=True, slots=True)
class Action:
    """A button that adds something.

    Attributes:
        label: Button text.
        make: Adds the thing to an image and returns (image, new head).
    """

    label: str
    make: Adder


class Extra(QWidget):
    """A detail widget beyond the Field form; subclasses edit one thing's stream."""

    changed = Signal(bytes)

    def load(self, image: bytes, thing: o.Thing) -> None:
        """Show a thing.

        Args:
            image: The whole image, for context such as the system type.
            thing: The selected thing.
        """


class ThingEditor(QWidget):
    """A table of things beside the selected thing's details."""

    edited = Signal(bytes)
    selected = Signal(int)

    def __init__(
        self,
        lister: Callable[[bytes], tuple[o.Thing, ...]],
        columns: tuple[Column, ...],
        sections: Callable[[o.Thing], tuple[Section, ...]],
        actions: tuple[Action, ...],
        extra: Extra | None = None,
        lists: bool = True,
        noun: str = "item",
    ) -> None:
        """Build the editor.

        Args:
            lister: Returns the things to show from an image.
            columns: Table headers and how to fill each cell.
            sections: The Field groups shown for a thing.
            actions: Buttons that add new things.
            extra: An optional widget above the form (tone picker, talkgroup ID).
            lists: True to show the scan list picker.
            noun: What one row is called, for the empty-state text.
        """
        super().__init__()
        self._lister, self._columns, self._sections = lister, columns, sections
        self._image = b""
        self._rows: tuple[o.Thing, ...] = ()
        self._shown: tuple[o.Thing, ...] = ()
        self._current: int | None = None
        self._noun = noun

        bar = QHBoxLayout()
        for action in actions:
            button = QPushButton(f"+ {action.label}")
            button.setObjectName("primary" if action is actions[0] else "")
            button.clicked.connect(lambda _=False, a=action: self._add(a))
            bar.addWidget(button)
        self.dup = QPushButton("Duplicate")
        self.dup.clicked.connect(self._duplicate)
        self.remove = QPushButton("Delete")
        self.remove.setObjectName("danger")
        self.remove.clicked.connect(self._delete)
        self.filter = QLineEdit()
        self.filter.setPlaceholderText("Filter by name or frequency")
        self.filter.setClearButtonEnabled(True)
        self.filter.textChanged.connect(lambda _: self._fill())
        bar.addWidget(self.dup)
        bar.addWidget(self.remove)
        bar.addStretch(1)
        bar.addWidget(self.filter)

        self.table = QTableWidget(0, len(columns))
        self.table.setHorizontalHeaderLabels([c[0] for c in columns])
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().hide()
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.itemSelectionChanged.connect(self._picked)
        self.empty = QLabel(f"No {noun}s yet. Add one with the button above.")
        self.empty.setObjectName("muted")
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)

        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.addLayout(bar)
        left_layout.addWidget(self.table, 1)
        left_layout.addWidget(self.empty)

        self.form = FieldForm(o.edit_field)
        self.form.changed.connect(self._stream_changed)
        self.picker = ScanListPicker() if lists else None
        if self.picker:
            self.picker.changed.connect(self._lists_changed)
        self.extra = extra
        if extra:
            extra.changed.connect(self._stream_changed)
        detail = QWidget()
        detail_layout = QVBoxLayout(detail)
        self.heading = QLabel()
        self.heading.setObjectName("subtitle")
        detail_layout.addWidget(self.heading)
        if extra:
            detail_layout.addWidget(extra)
        if self.picker:
            detail_layout.addWidget(self.picker)
        detail_layout.addWidget(self.form)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setWidget(detail)
        scroll.setMinimumWidth(430)
        self.detail = scroll

        split = QSplitter()
        split.addWidget(left)
        split.addWidget(scroll)
        split.setStretchFactor(0, 1)
        split.setStretchFactor(1, 1)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(split)

    # ---- state in --------------------------------------------------------------

    def refresh(self, image: bytes) -> None:
        """Show a new image, keeping the selection where it still exists.

        Args:
            image: The whole image.
        """
        self._image = image
        self._fill()

    def current(self) -> o.Thing | None:
        """Return the selected thing, if any."""
        return next((x for x in self._rows if x.head == self._current), None)

    def selection(self) -> tuple[o.Thing, ...]:
        """Return every selected thing, in table order."""
        rows = sorted({i.row() for i in self.table.selectedIndexes()})
        return tuple(self._shown[r] for r in rows if r < len(self._shown))

    def _fill(self) -> None:
        """Rebuild the table from the image and the filter text."""
        self._rows = self._lister(self._image)
        needle = self.filter.text().strip().lower()
        shown = tuple(
            x for x in self._rows
            if not needle or any(needle in fn(x).lower() for _, fn in self._columns)
        )
        self._shown = shown
        self.table.blockSignals(True)
        self.table.setRowCount(len(shown))
        keep = -1
        for r, thing in enumerate(shown):
            for c, (_, fn) in enumerate(self._columns):
                item = QTableWidgetItem(fn(thing))
                item.setData(Qt.ItemDataRole.UserRole, thing.head)
                self.table.setItem(r, c, item)
            if thing.head == self._current:
                keep = r
        self.table.blockSignals(False)
        self.empty.setVisible(not self._rows)
        self.table.setVisible(bool(self._rows))
        if keep >= 0:
            self.table.selectRow(keep)
            self._show_detail()
        elif shown:
            self.table.selectRow(0)
        else:
            self._current = None
            self._show_detail()

    def _picked(self) -> None:
        """Follow the table's selection."""
        rows = self.table.selectionModel().selectedRows()
        if rows and rows[0].row() < len(self._shown):
            self._current = self._shown[rows[0].row()].head
            self.selected.emit(self._current)
        self._show_detail()

    def _show_detail(self) -> None:
        """Show the selected thing in the detail panel."""
        thing = self.current()
        self.detail.setEnabled(thing is not None)
        self.dup.setEnabled(thing is not None)
        self.remove.setEnabled(thing is not None)
        if thing is None:
            self.heading.setText("Nothing selected")
            return
        self.heading.setText(f"Object {thing.head}  ·  {len(thing.chain)} memory slot(s)")
        self.form.load(thing.stream, self._sections(thing))
        if self.picker:
            self.picker.set_lists(o.scan_lists(thing.stream))
        if self.extra:
            self.extra.load(self._image, thing)

    # ---- edits out ---------------------------------------------------------------

    def _stream_changed(self, stream: bytes) -> None:
        """Turn an edited stream into an edited image.

        Args:
            stream: The selected thing's new stream.
        """
        thing = self.current()
        if thing is not None:
            self.edited.emit(o.update(self._image, thing, stream))

    def _lists_changed(self, lists: frozenset[int]) -> None:
        """Apply new scan list memberships to the selected thing.

        Args:
            lists: The picked lists.
        """
        thing = self.current()
        if thing is not None:
            self.edited.emit(o.renumber_lists(self._image, thing, lists))

    def _add(self, action: Action) -> None:
        """Add a thing and select it.

        Args:
            action: Which kind to add.
        """
        out = action.make(self._image)
        if isinstance(out, Err):
            self.heading.setText(out.msg)
            return
        image, head = out
        self._current = head
        self.filter.clear()
        self.edited.emit(image)

    def _duplicate(self) -> None:
        """Copy the selected thing."""
        thing = self.current()
        if thing is None:
            return
        out = o.duplicate(self._image, thing)
        if isinstance(out, Err):
            self.heading.setText(out.msg)
            return
        self._current = out[1]
        self.edited.emit(out[0])

    def _delete(self) -> None:
        """Delete every selected thing."""
        image = self._image
        for thing in self.selection():
            image = o.delete(image, thing)
        self._current = None
        self.edited.emit(image)


# ---- channels ------------------------------------------------------------------------


def _tag(x: o.Thing) -> str:
    """Return a thing's name for a table cell.

    Args:
        x: Any thing.
    """
    start = 2 if x.kind is o.ObjKind.SYSTEM else 4
    return x.stream[start : start + 16].decode("ascii", "replace").strip()


def _yes(x: o.Thing, key: str, fields: tuple[Field, ...]) -> str:
    """Return a check mark when a flag is on.

    Args:
        x: The thing.
        key: The flag's Field key.
        fields: Where to find the Field.
    """
    return "✓" if read_field(x.stream, by_key(fields, key)) else ""


class ToneEditor(Extra):
    """Picks a channel's CTCSS tone, DCS code or P25 NAC, following its squelch type."""

    def __init__(self) -> None:
        """Build the picker."""
        super().__init__()
        self._stream = b""
        box = QGroupBox("Tone or code")
        form = QFormLayout(box)
        self.combo = QComboBox()
        self.combo.setEditable(True)
        self.combo.activated.connect(lambda _: self._commit(self.combo.currentText()))
        line = self.combo.lineEdit()
        if line is not None:
            line.editingFinished.connect(lambda: self._commit(self.combo.currentText()))
        self.note = QLabel()
        self.note.setObjectName("error")
        form.addRow("Code", self.combo)
        form.addRow(self.note)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(box)

    def load(self, image: bytes, thing: o.Thing) -> None:
        """Show a channel's code.

        Args:
            image: Unused; the code depends only on the channel.
            thing: A conventional channel.
        """
        self._stream = thing.stream
        sq = int(read_field(thing.stream, by_key(o.CHANNEL_FIELDS, "squelch")))
        value = int(read_field(thing.stream, by_key(o.CHANNEL_FIELDS, "sq_value")))
        self.combo.blockSignals(True)
        self.combo.clear()
        self.combo.addItems(list(o.squelch_choices(sq)))
        self.combo.setEditText(o.squelch_text(sq, value))
        self.combo.setEnabled(sq in (1, 2, 3))
        self.combo.setToolTip("Three hex digits for a P25 NAC." if sq == 3 else "")
        self.combo.blockSignals(False)
        self.note.clear()

    def _commit(self, text: str) -> None:
        """Store a picked or typed code.

        Args:
            text: The tone, code or NAC.
        """
        sq = int(read_field(self._stream, by_key(o.CHANNEL_FIELDS, "squelch")))
        value = o.parse_squelch(sq, text)
        if isinstance(value, Err):
            self.note.setText(value.msg)
            return
        out = o.edit_field(self._stream, by_key(o.CHANNEL_FIELDS, "sq_value"), value)
        if isinstance(out, Err):
            self.note.setText(out.msg)
        elif out != self._stream:
            self._stream = out
            self.changed.emit(out)


CHANNEL_SHOWN = tuple(f for f in o.CHANNEL_FIELDS if f.key != "sq_value")


def channel_editor() -> ThingEditor:
    """Return the conventional channel editor."""
    f = o.CHANNEL_FIELDS
    columns: tuple[Column, ...] = (
        ("#", lambda x: str(x.head)),
        ("Name", _tag),
        ("Frequency", lambda x: units_to_mhz(int(read_field(x.stream, by_key(f, "freq"))))),
        ("Mode", lambda x: t.MODES[int(read_field(x.stream, by_key(f, "mode")))]),
        ("Tone/code", lambda x: o.squelch_text(int(read_field(x.stream, by_key(f, "squelch"))),
                                                int(read_field(x.stream, by_key(f, "sq_value"))))),
        ("Lists", lambda x: o.lists_text(o.scan_lists(x.stream))),
        ("Pri", lambda x: _yes(x, "priority", f)),
        ("L/O", lambda x: _yes(x, "lockout", f)),
        ("Hits", lambda x: str(read_field(x.stream, by_key(f, "hits")))),
    )
    sections = lambda x: (  # noqa: E731
        ("Channel", (by_key(f, "tag"),) + CHANNEL_SHOWN[:3]),
        ("Behavior", tuple(g for g in CHANNEL_SHOWN[3:] if g.key not in ("tag", "hits"))),
        ("Hit count", (by_key(f, "hits"),)),
    )
    add = Action("Channel", lambda img: o.new_channel(img, "New channel", 247_088))
    return ThingEditor(
        lambda img: o.of_kind(o.things(img), o.ObjKind.CHANNEL), columns, sections, (add,), ToneEditor(),
        noun="channel",
    )


# ---- searches --------------------------------------------------------------------------


def _search_type(x: o.Thing) -> str:
    """Return what kind of search a thing is.

    Args:
        x: A search or sweeper.
    """
    if x.kind is o.ObjKind.SWEEPER:
        return f"Sweeper: {t.SWEEP_TYPES[x.stream[0x1A] & 1]}"
    if x.stream[0x1A] == 1:
        service = x.stream[0x24]
        return f"Service: {t.SERVICE_TYPES[service] if service < len(t.SERVICE_TYPES) else '?'}"
    return "Limit"


def _search_range(x: o.Thing) -> str:
    """Return a limit search's range as text.

    Args:
        x: A search or sweeper.
    """
    if x.kind is o.ObjKind.SEARCH and x.stream[0x1A] == 0:
        low = units_to_mhz(int(read_field(x.stream, by_key(o.LIMIT_FIELDS, "low"))))
        high = units_to_mhz(int(read_field(x.stream, by_key(o.LIMIT_FIELDS, "high"))))
        return f"{low} – {high} MHz"
    return ""


def search_editor() -> ThingEditor:
    """Return the search and sweeper editor."""
    columns: tuple[Column, ...] = (
        ("#", lambda x: str(x.head)),
        ("Name", _tag),
        ("Type", _search_type),
        ("Range", _search_range),
        ("Lists", lambda x: o.lists_text(o.scan_lists(x.stream))),
        ("L/O", lambda x: "✓" if x.stream[0x15] & 0x20 else ""),
    )

    def sections(x: o.Thing) -> tuple[Section, ...]:
        fields = o.fields_for(x)
        groups = tuple(g for g in fields if g.key.startswith(("grp", "all", "ps")))
        main = tuple(g for g in fields if g not in groups and g.key != "hits")
        out: tuple[Section, ...] = (("Search", main),)
        return out + ((("Bands and channels", groups),) if groups else ()) + (("Hit count", (o.HITS,)),)

    actions = (
        Action("Limit search", lambda img: o.new_search(img, o.ObjKind.SEARCH)),
        Action("Service search", lambda img: o.new_search(img, o.ObjKind.SEARCH, service=0)),
        Action("Sweeper", lambda img: o.new_search(img, o.ObjKind.SWEEPER)),
    )
    return ThingEditor(
        lambda img: o.of_kind(o.things(img), o.ObjKind.SEARCH, o.ObjKind.SWEEPER), columns, sections, actions,
        noun="search",
    )


# ---- talkgroups ------------------------------------------------------------------------


class TalkgroupId(Extra):
    """Edits a talkgroup's ID in the chosen format, and its wildcard switch."""

    def __init__(self, fmt: Callable[[], int]) -> None:
        """Build the editor.

        Args:
            fmt: Returns the ID format chosen on the page (0 decimal, 1 hex, 2 native).
        """
        super().__init__()
        self._fmt = fmt
        self._stream = b""
        self._stype = 0
        box = QGroupBox("Talkgroup ID")
        form = QFormLayout(box)
        self.line = QLineEdit()
        self.line.editingFinished.connect(self._commit)
        self.wild = QCheckBox("Wildcard: catch every talkgroup on this system")
        self.wild.toggled.connect(self._wildcard)
        self.note = QLabel()
        self.note.setObjectName("error")
        form.addRow("ID", self.line)
        form.addRow(self.wild)
        form.addRow(self.note)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(box)

    def load(self, image: bytes, thing: o.Thing) -> None:
        """Show a talkgroup's ID.

        Args:
            image: The whole image, to find the system type.
            thing: A talkgroup.
        """
        self._stream = thing.stream
        system = o.find(image, o.system_of(thing.stream))
        self._stype = o.system_type(system.stream) if system else 0
        wildcard = o.is_wildcard(thing.stream)
        tgid = thing.stream[0x1C] | thing.stream[0x1D] << 8
        for w in (self.line, self.wild):
            w.blockSignals(True)
        self.wild.setChecked(wildcard)
        self.line.setEnabled(not wildcard)
        self.line.setText("" if wildcard else o.format_tgid(tgid, self._stype, self._fmt()))
        self.line.setPlaceholderText({4: "AA-FFS or decimal", 5: "AA-FFS or decimal", 6: "A-HH-UUU or decimal"}
                                     .get(self._stype, "decimal"))
        for w in (self.line, self.wild):
            w.blockSignals(False)
        self.note.clear()

    def _commit(self) -> None:
        """Store a typed ID."""
        value = o.parse_tgid(self.line.text(), self._stype, self._fmt())
        if isinstance(value, Err):
            self.note.setText(value.msg)
            return
        out = o.with_wildcard(self._stream, False, value)
        if out != self._stream:
            self._stream = out
            self.changed.emit(out)

    def _wildcard(self, on: bool) -> None:
        """Switch the wildcard on or off.

        Args:
            on: The checkbox state.
        """
        out = o.with_wildcard(self._stream, on, 0)
        self._stream = out
        self.changed.emit(out)


TALKGROUP_SHOWN = tuple(f for f in o.TALKGROUP_FIELDS if f.key != "tgid")


def talkgroup_editor(system: Callable[[], int | None], fmt: Callable[[], int]) -> ThingEditor:
    """Return the talkgroup editor for the system chosen on the trunking page.

    Args:
        system: Returns the chosen system's head, or None.
        fmt: Returns the ID format (0 decimal, 1 hex, 2 native).
    """
    f = o.TALKGROUP_FIELDS

    def stype_of(img: bytes, x: o.Thing) -> int:
        head = o.find(img, o.system_of(x.stream))
        return o.system_type(head.stream) if head else 0

    holder: dict[str, bytes] = {"image": b""}

    def lister(img: bytes) -> tuple[o.Thing, ...]:
        holder["image"] = img
        head = system()
        return () if head is None else o.talkgroups_of(o.things(img), head)

    def show_id(x: o.Thing) -> str:
        if o.is_wildcard(x.stream):
            return "Wildcard"
        return o.format_tgid(x.stream[0x1C] | x.stream[0x1D] << 8, stype_of(holder["image"], x), fmt())

    columns: tuple[Column, ...] = (
        ("ID", show_id),
        ("Name", _tag),
        ("Type", lambda x: "Private" if x.stream[0x15] & 0x02 else "Group"),
        ("Lists", lambda x: o.lists_text(o.scan_lists(x.stream))),
        ("Pri", lambda x: _yes(x, "priority", f)),
        ("L/O", lambda x: _yes(x, "lockout", f)),
        ("Hits", lambda x: str(read_field(x.stream, by_key(f, "hits")))),
    )
    sections = lambda x: (("Talkgroup", TALKGROUP_SHOWN),)  # noqa: E731

    def add(img: bytes) -> Result[o.Added]:
        head = system()
        if head is None:
            return Err("no_system", "Add a trunking system first.")
        return o.new_talkgroup(img, head, "New talkgroup", 0)

    def add_wild(img: bytes) -> Result[o.Added]:
        made = add(img)
        if isinstance(made, Err):
            return made
        image, slot = made
        thing = o.find(image, slot)
        assert thing is not None
        stream = o.with_wildcard(put(thing.stream, 4, b"WILDCARD        "), True)
        return o.update(image, thing, stream), slot

    return ThingEditor(
        lister, columns, sections, (Action("Talkgroup", add), Action("Wildcard", add_wild)), TalkgroupId(fmt),
        noun="talkgroup",
    )


def add_menu(button: QPushButton, choices: tuple[str, ...], pick: Callable[[int], None]) -> None:
    """Give a button a dropdown menu of choices.

    Args:
        button: The button.
        choices: Menu entries.
        pick: Called with the chosen index.
    """
    menu = QMenu(button)
    for i, label in enumerate(choices):
        action = menu.addAction(label)
        action.setData(i)
    menu.triggered.connect(lambda a: pick(int(a.data())))
    button.setMenu(menu)
