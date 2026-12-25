"""Reusable widgets: a form built from Fields, a scan list picker and the scanner's screen.

Widgets hold no programming of their own. They show a buffer and emit the
edited copy; the window decides what to keep (see spec: Editing model).
"""

from __future__ import annotations

from typing import Callable

from PySide6.QtCore import QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QFontDatabase, QPainter, QPaintEvent, QPen
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from ws1040.core.fields import Field, FieldValue, Kind, max_of, read_field
from ws1040.core.freq import parse_mhz_or_blank, units_to_mhz
from ws1040.core.result import Err, Result

Writer = Callable[[bytes, Field, FieldValue], Result[bytes]]
Section = tuple[str, tuple[Field, ...]]


def mono() -> QFont:
    """Return the system's fixed-width font, for names that land on the scanner's screen."""
    return QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)


class FieldForm(QWidget):
    """A form for a set of Fields over one buffer (an image or an object's stream)."""

    changed = Signal(bytes)

    def __init__(self, writer: Writer, columns: int = 1, parent: QWidget | None = None) -> None:
        """Make an empty form.

        Args:
            writer: Applies one Field change to a buffer (write_field or objects.edit_field).
            columns: How many section boxes sit side by side.
            parent: Owning widget.
        """
        super().__init__(parent)
        self._writer = writer
        self._columns = columns
        self._buf = b""
        self._sections: tuple[Section, ...] = ()
        self._editors: dict[str, tuple[Field, QWidget]] = {}
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._error = QLabel()
        self._error.setObjectName("error")
        self._error.setWordWrap(True)
        self._error.hide()
        self._layout.addWidget(self._error)
        self._body = QWidget()
        self._layout.addWidget(self._body)
        self._layout.addStretch(1)

    def load(self, buf: bytes, sections: tuple[Section, ...]) -> None:
        """Show a buffer, rebuilding the widgets when the set of Fields changed.

        Args:
            buf: The bytes the Fields point into.
            sections: Titled groups of Fields to show.
        """
        if [f.key for _, fs in sections for f in fs] != [f.key for _, fs in self._sections for f in fs]:
            self._build(sections)
        self._buf = buf
        for field, widget in self._editors.values():
            self._show(field, widget, read_field(buf, field))

    def _build(self, sections: tuple[Section, ...]) -> None:
        """Create one widget per Field, grouped by section.

        Args:
            sections: Titled groups of Fields.
        """
        self._sections = sections
        self._editors = {}
        old = self._body
        self._body = QWidget()
        outer = QHBoxLayout(self._body)
        outer.setContentsMargins(0, 0, 0, 0)
        stacks = [QVBoxLayout() for _ in range(self._columns)]
        for stack in stacks:
            outer.addLayout(stack, 1)
        heights = [0] * self._columns
        for title, fields in sections:
            box = QGroupBox(title)
            form = QFormLayout()
            form.setLabelAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            flags = QGridLayout()
            column = 0
            for field in fields:
                widget = self._make(field)
                widget.setToolTip(field.help)
                if field.kind is not Kind.FLAG:
                    widget.setMaximumWidth(360)
                self._editors[field.key] = (field, widget)
                if field.kind is Kind.FLAG:
                    flags.addWidget(widget, column // 2, column % 2)
                    column += 1
                else:
                    form.addRow(field.label, widget)
            inner = QVBoxLayout(box)
            inner.addLayout(form)
            inner.addLayout(flags)
            column_at = heights.index(min(heights))  # fill the shorter column first
            stacks[column_at].addWidget(box)
            heights[column_at] += len(fields) + 2
        for stack in stacks:
            stack.addStretch(1)
        self._layout.replaceWidget(old, self._body)
        old.deleteLater()

    def _make(self, field: Field) -> QWidget:
        """Return the editing widget for one Field, wired to commit changes.

        Args:
            field: The Field.
        """
        if field.kind is Kind.FLAG:
            box = QCheckBox(field.label)
            box.toggled.connect(lambda on, f=field: self._commit(f, bool(on)))
            return box
        if field.choices:
            combo = QComboBox()
            combo.addItems(list(field.choices))
            combo.activated.connect(lambda i, f=field: self._commit(f, int(i)))
            return combo
        if field.kind in (Kind.TEXT, Kind.FREQ, Kind.HEX16):
            line = QLineEdit()
            if field.kind is Kind.TEXT:
                line.setMaxLength(field.length)
                line.setFont(mono())
            else:
                line.setPlaceholderText("MHz" if field.kind is Kind.FREQ else "hex")
            line.editingFinished.connect(lambda f=field, w=line: self._commit_text(f, w.text()))
            return line
        if field.scale != 1.0:
            dbl = QDoubleSpinBox()
            decimals = 2 if field.scale < 0.1 else 1
            dbl.setDecimals(decimals)
            dbl.setSingleStep(field.scale)
            dbl.setRange(field.lo * field.scale, max_of(field) * field.scale)
            dbl.setSuffix(f" {field.unit}" if field.unit else "")
            dbl.setKeyboardTracking(False)
            dbl.valueChanged.connect(lambda v, f=field: self._commit(f, round(v / f.scale)))
            return dbl
        spin = QSpinBox()
        spin.setRange(field.lo, max_of(field))
        spin.setSuffix(f" {field.unit}" if field.unit else "")
        spin.setKeyboardTracking(False)
        spin.valueChanged.connect(lambda v, f=field: self._commit(f, int(v)))
        return spin

    def _show(self, field: Field, widget: QWidget, value: FieldValue) -> None:
        """Put a value into its widget without emitting a change.

        Args:
            field: The Field.
            widget: Its widget.
            value: The value read from the buffer.
        """
        widget.blockSignals(True)
        if isinstance(widget, QCheckBox):
            widget.setChecked(bool(value))
        elif isinstance(widget, QComboBox):
            index = int(value)
            if index >= widget.count():
                widget.addItem(f"Unknown ({index})")
            widget.setCurrentIndex(index)
        elif isinstance(widget, QLineEdit):
            if field.kind is Kind.FREQ:
                widget.setText(units_to_mhz(int(value)))
            elif field.kind is Kind.HEX16:
                widget.setText(f"{int(value):04X}")
            else:
                widget.setText(str(value))
        elif isinstance(widget, QDoubleSpinBox):
            widget.setValue(int(value) * field.scale)
        elif isinstance(widget, QSpinBox):
            widget.setValue(int(value))
        widget.blockSignals(False)

    def _commit_text(self, field: Field, text: str) -> None:
        """Parse typed text for a TEXT, FREQ or HEX16 Field, then commit it.

        Args:
            field: The Field.
            text: What was typed.
        """
        if field.kind is Kind.FREQ:
            parsed = parse_mhz_or_blank(text)
            if isinstance(parsed, Err):
                self._fail(parsed)
                return
            self._commit(field, parsed)
        elif field.kind is Kind.HEX16:
            try:
                self._commit(field, int(text, 16))
            except ValueError:
                self._fail(Err("bad_hex", "Type four hex digits, such as 2B2B."))
        else:
            self._commit(field, text)

    def _commit(self, field: Field, value: FieldValue) -> None:
        """Apply one change and emit the new buffer, or show why it was refused.

        Args:
            field: The Field.
            value: The new value.
        """
        if read_field(self._buf, field) == value:
            return
        out = self._writer(self._buf, field, value)
        if isinstance(out, Err):
            self._fail(out)
            return
        self._error.hide()
        self._buf = out
        self.changed.emit(out)

    def _fail(self, err: Err) -> None:
        """Show an error and put the widgets back to the stored values.

        Args:
            err: What went wrong.
        """
        self._error.setText(err.msg)
        self._error.show()
        QTimer.singleShot(6000, self._error.hide)
        self.load(self._buf, self._sections)


class ScanListPicker(QGroupBox):
    """Toggle buttons for scan lists 1-20, Favorites and Skywarn."""

    changed = Signal(frozenset)

    def __init__(self, parent: QWidget | None = None) -> None:
        """Build the 22 toggles.

        Args:
            parent: Owning widget.
        """
        super().__init__("Scan lists", parent)
        grid = QGridLayout(self)
        grid.setSpacing(4)
        self._buttons: dict[int, QPushButton] = {}
        for n in range(1, 23):
            label = {21: "Fav", 22: "Sky"}.get(n, str(n))
            button = QPushButton(label)
            button.setCheckable(True)
            button.setFixedWidth(44)
            button.setObjectName("chip")
            button.setToolTip({21: "Favorites", 22: "Skywarn"}.get(n, f"Scan list {n}"))
            button.toggled.connect(self._emit)
            self._buttons[n] = button
            grid.addWidget(button, (n - 1) // 8, (n - 1) % 8)

    def set_lists(self, lists: frozenset[int]) -> None:
        """Show which lists are on, without emitting.

        Args:
            lists: 1-20, 21 Favorites, 22 Skywarn.
        """
        for n, button in self._buttons.items():
            button.blockSignals(True)
            button.setChecked(n in lists)
            button.blockSignals(False)

    def _emit(self) -> None:
        """Emit the current set."""
        self.changed.emit(frozenset(n for n, b in self._buttons.items() if b.isChecked()))


class LcdScreen(QFrame):
    """The scanner's 4 x 16 character screen, drawn like the real one."""

    def __init__(self, lcd: str, ink: str, parent: QWidget | None = None) -> None:
        """Make a blank screen.

        Args:
            lcd: Backlight color.
            ink: Character color.
            parent: Owning widget.
        """
        super().__init__(parent)
        self.lines: tuple[str, ...] = ("", "", "", "")
        self.icons: frozenset[str] = frozenset()
        self.bars = 0
        self.lcd = QColor(lcd)
        self.ink = QColor(ink)
        self.setMinimumSize(360, 150)

    def set_colors(self, lcd: str, ink: str) -> None:
        """Change the backlight and character colors.

        Args:
            lcd: Backlight color.
            ink: Character color.
        """
        self.lcd, self.ink = QColor(lcd), QColor(ink)
        self.update()

    def show_text(self, lines: tuple[str, ...], icons: frozenset[str] = frozenset(), bars: int = 0) -> None:
        """Show new content.

        Args:
            lines: Up to four rows of up to 16 characters.
            icons: Lit icons by name (F, T, G, A, S, battery, up, down).
            bars: Signal bars, 0-5.
        """
        self.lines, self.icons, self.bars = lines, icons, bars
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        """Draw the bezel, icons, signal bars and characters."""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect()).adjusted(2, 2, -2, -2)
        painter.setPen(QPen(QColor("#20242a"), 6))
        painter.setBrush(self.lcd)
        painter.drawRoundedRect(rect, 14, 14)
        inner = rect.adjusted(16, 10, -16, -10)
        icon_h = inner.height() * 0.16
        font = mono()
        font.setPixelSize(int(icon_h * 0.8))
        font.setBold(True)
        painter.setFont(font)
        x = inner.left()
        for name in ("F", "T", "G", "A", "S"):
            painter.setPen(self.ink if name in self.icons else QColor(self.ink.red(), self.ink.green(), self.ink.blue(), 40))
            painter.drawText(QRectF(x, inner.top(), icon_h * 1.4, icon_h), Qt.AlignmentFlag.AlignCenter, name)
            x += icon_h * 1.5
        for n in range(5):
            on = n < self.bars
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(self.ink if on else QColor(self.ink.red(), self.ink.green(), self.ink.blue(), 40))
            h = icon_h * (0.3 + 0.14 * n)
            painter.drawRect(QRectF(inner.right() - (5 - n) * icon_h * 0.5, inner.top() + icon_h - h, icon_h * 0.35, h))
        rows = inner.adjusted(0, icon_h * 1.2, 0, 0)
        cell_w = rows.width() / 16
        cell_h = rows.height() / 4
        font.setPixelSize(int(min(cell_h * 0.78, cell_w * 1.5)))
        font.setBold(False)
        painter.setFont(font)
        for r in range(4):
            text = (self.lines[r] if r < len(self.lines) else "").ljust(16)[:16]
            for c, ch in enumerate(text):
                cell = QRectF(rows.left() + c * cell_w, rows.top() + r * cell_h, cell_w, cell_h)
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor(self.ink.red(), self.ink.green(), self.ink.blue(), 14))
                painter.drawRect(cell.adjusted(1, 2, -1, -2))
                painter.setPen(self.ink)
                painter.drawText(cell, Qt.AlignmentFlag.AlignCenter, ch)
        painter.end()


class Card(QFrame):
    """A rounded panel with a big number and a caption, for the overview."""

    def __init__(self, caption: str, parent: QWidget | None = None) -> None:
        """Make a card.

        Args:
            caption: What the number counts.
            parent: Owning widget.
        """
        super().__init__(parent)
        self.setObjectName("card")
        layout = QVBoxLayout(self)
        self.value = QLabel("0")
        self.value.setObjectName("cardvalue")
        label = QLabel(caption)
        label.setObjectName("cardlabel")
        layout.addWidget(self.value)
        layout.addWidget(label)
