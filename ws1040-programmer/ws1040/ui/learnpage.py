"""The Learn page: lessons, a clickable drawing of the scanner, progress (see spec: Learn)."""

from __future__ import annotations

from datetime import datetime
from html import escape
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, QSettings, Qt, QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices, QMouseEvent, QPainter, QPaintEvent, QPen
from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSplitter,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from ws1040.core.files import stamped_name
from ws1040.learn import lessons as L
from ws1040.learn.hardware import PARTS, Part, Shape, part_at
from ws1040.ui import exportdir
from ws1040.ui.pages import Page
from ws1040.ui.theme import Palette


# Short labels for the small parts of the drawing; the full name shows when clicked.
SHORT = {"antenna": "ANT", "squelch": "SQL", "volume": "VOL", "phones": "EAR", "led": "",
         "pcif": "PC/IF", "dc": "DC 9V", "battery": "BATT"}


class ScannerDrawing(QWidget):
    """A simplified front view of the WS1040; click a part to learn what it does."""

    picked = Signal(str)

    def __init__(self, palette: Palette) -> None:
        """Make the drawing.

        Args:
            palette: Theme colors.
        """
        super().__init__()
        self.palette_ = palette
        self.selected = ""
        self.setMinimumSize(250, 460)
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def set_palette(self, palette: Palette) -> None:
        """Redraw in another theme.

        Args:
            palette: Theme colors.
        """
        self.palette_ = palette
        self.update()

    def _body(self) -> QRectF:
        """Return the rectangle the scanner body is drawn in, kept at the real 2:4.5 shape."""
        h = self.height() - 10.0
        w = min(self.width() - 10.0, h * 0.45)
        return QRectF((self.width() - w) / 2, 5, w, h)

    def _rect(self, p: Part) -> QRectF:
        """Return where a part is drawn.

        Args:
            p: The part.
        """
        b = self._body()
        return QRectF(b.left() + p.x * b.width(), b.top() + p.y * b.height(), p.w * b.width(), p.h * b.height())

    def paintEvent(self, event: QPaintEvent) -> None:
        """Draw the body, then every part with its label."""
        pal = self.palette_
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        body = self._body().adjusted(0, self._body().height() * 0.04, 0, -self._body().height() * 0.06)
        painter.setPen(QPen(QColor("#111418"), 2))
        painter.setBrush(QColor("#2a2f36"))
        painter.drawRoundedRect(body, 18, 18)
        font = painter.font()
        font.setPixelSize(max(8, int(self._body().width() * 0.045)))
        font.setBold(True)
        painter.setFont(font)
        for p in PARTS:
            r = self._rect(p)
            chosen = p.key == self.selected
            edge = QColor(pal.accent) if chosen else QColor("#0d1013")
            painter.setPen(QPen(edge, 3 if chosen else 1))
            if p.shape is Shape.SCREEN:
                painter.setBrush(QColor(pal.lcd))
                painter.drawRoundedRect(r, 6, 6)
                painter.setPen(QColor(pal.lcd_text))
                painter.drawText(r, Qt.AlignmentFlag.AlignCenter, "WS1040\nScanning…")
                continue
            if p.shape is Shape.KNOB:
                painter.setBrush(QColor("#4a515b"))
                painter.drawRoundedRect(r, 4, 4)
            elif p.shape is Shape.LIGHT:
                painter.setBrush(QColor("#d23c3c"))
                painter.drawEllipse(r)
            elif p.shape is Shape.PAD:
                self._pad(painter, r, chosen, pal)
                continue
            elif p.shape is Shape.JACK:
                painter.setBrush(QColor("#3a4048") if p.y > 0.8 else QColor("#1b1f24"))
                painter.drawRoundedRect(r, 4, 4)
            else:
                painter.setBrush(QColor("#555d68") if p.key.startswith("F") and len(p.key) == 2 else QColor("#e7eaee"))
                painter.drawRoundedRect(r, 6, 6)
            painter.setPen(QColor("#111418") if p.shape is Shape.KEY and not (p.key[0] == "F" and len(p.key) == 2)
                           else QColor("#e7eaee"))
            text = SHORT.get(p.key, p.label)
            painter.drawText(r, Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, text)
        painter.end()

    def _pad(self, painter: QPainter, r: QRectF, chosen: bool, pal: Palette) -> None:
        """Draw the four-way pad with SEL in the middle.

        Args:
            painter: The active painter.
            r: Where the pad goes.
            chosen: True to outline it as selected.
            pal: Theme colors.
        """
        painter.setBrush(QColor("#e7eaee"))
        painter.setPen(QPen(QColor(pal.accent) if chosen else QColor("#0d1013"), 3 if chosen else 1))
        painter.drawEllipse(r)
        c = r.center()
        painter.setBrush(QColor("#555d68"))
        inner = QRectF(c.x() - r.width() * 0.17, c.y() - r.height() * 0.2, r.width() * 0.34, r.height() * 0.4)
        painter.drawEllipse(inner)
        painter.setPen(QColor("#e7eaee"))
        painter.drawText(inner, Qt.AlignmentFlag.AlignCenter, "SEL")
        painter.setPen(QColor("#111418"))
        for dx, dy, arrow in ((0, -0.36, "▲"), (0, 0.36, "▼"), (-0.38, 0, "◀"), (0.38, 0, "▶")):
            point = QPointF(c.x() + dx * r.width(), c.y() + dy * r.height())
            painter.drawText(QRectF(point.x() - 10, point.y() - 10, 20, 20), Qt.AlignmentFlag.AlignCenter, arrow)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        """Pick the part under the click."""
        b = self._body()
        x = (event.position().x() - b.left()) / b.width()
        y = (event.position().y() - b.top()) / b.height()
        found = part_at(x, y)
        if found:
            self.selected = found.key
            self.update()
            self.picked.emit(found.key)


def part_html(p: Part) -> str:
    """Return the explanation of one part.

    Args:
        p: The part.
    """
    func = f"<p><b>FUNC, then {escape(p.label)}:</b> {escape(p.func)}</p>" if p.func else ""
    return f"<h3>{escape(p.label)}</h3><p>{escape(p.press)}</p>{func}"


class LearnPage(Page):
    """Lessons on the left, the lesson (and drawing) on the right."""

    open_page = Signal(str)

    def __init__(self, settings: QSettings, palette: Palette) -> None:
        """Build the page.

        Args:
            settings: Where progress is remembered (``learn_done``).
            palette: Theme colors.
        """
        super().__init__("Learn", "A beginner's guide to scanners, your WS1040 and this app, with practice.")
        self.settings = settings
        self.palette_ = palette
        self.done = L.parse_done(str(settings.value("learn_done", "")))
        self.current = str(settings.value("learn_current", L.LESSONS[0].key))

        self.list = QListWidget()
        self.list.setObjectName("lessons")
        self.list.setMinimumWidth(270)
        self.list.currentItemChanged.connect(self._picked)
        self.progress = QLabel()
        self.progress.setObjectName("muted")
        left = QWidget()
        lv = QVBoxLayout(left)
        lv.setContentsMargins(0, 0, 0, 0)
        lv.addWidget(self.list, 1)
        lv.addWidget(self.progress)

        self.text = QTextBrowser()
        self.text.setOpenLinks(False)
        self.text.anchorClicked.connect(self._link)
        self.drawing = ScannerDrawing(palette)
        self.drawing.picked.connect(self._part)
        self.part_text = QTextBrowser()
        self.part_text.setMaximumHeight(150)
        self.part_text.setHtml("<p>Click a part of the scanner to see what it does.</p>")
        reading = QWidget()
        rv = QVBoxLayout(reading)
        rv.setContentsMargins(0, 0, 0, 0)
        rv.addWidget(self.text, 1)
        rv.addWidget(self.part_text)
        self.view = QSplitter()
        self.view.addWidget(reading)
        self.view.addWidget(self.drawing)
        self.view.setStretchFactor(0, 3)
        self.view.setStretchFactor(1, 2)

        buttons = QHBoxLayout()
        self.prev = QPushButton("◀  Previous")
        self.prev.clicked.connect(lambda: self._step(0))
        self.mark = QPushButton("Mark as done")
        self.mark.setCheckable(True)
        self.mark.clicked.connect(self._toggle_done)
        self.save = QPushButton("Save as HTML…")
        self.save.clicked.connect(self._save)
        self.next = QPushButton("Next  ▶")
        self.next.setObjectName("primary")
        self.next.clicked.connect(lambda: self._step(1))
        for b in (self.prev, self.mark, self.save):
            buttons.addWidget(b)
        buttons.addStretch(1)
        buttons.addWidget(self.next)
        right = QWidget()
        rlay = QVBoxLayout(right)
        rlay.setContentsMargins(0, 0, 0, 0)
        rlay.addWidget(self.view, 1)
        rlay.addLayout(buttons)

        split = QSplitter()
        split.addWidget(left)
        split.addWidget(right)
        split.setStretchFactor(0, 1)
        split.setStretchFactor(1, 4)
        self.box.addWidget(split, 1)
        self._fill()
        self.show_lesson(self.current if L.lesson(self.current) else L.LESSONS[0].key)

    def set_palette(self, palette: Palette) -> None:
        """Restyle lessons and the drawing for a theme.

        Args:
            palette: Theme colors.
        """
        self.palette_ = palette
        self.drawing.set_palette(palette)
        self.show_lesson(self.current)

    def _css(self) -> str:
        """Return the lesson style sheet for the current theme."""
        p = self.palette_
        tip_bg = "#e3f4f2" if p.name == "light" else "#123532"
        note_bg = "#fdf0e2" if p.name == "light" else "#3a2a17"
        return L.page_css(p.text, p.muted, p.accent, p.sidebar, p.border, tip_bg, note_bg)

    def _fill(self) -> None:
        """Fill the lesson list, grouped, with check marks for done lessons."""
        self.list.blockSignals(True)
        self.list.clear()
        group = ""
        for lesson in L.LESSONS:
            if lesson.group != group:
                group = lesson.group
                head = QListWidgetItem(group.upper())
                head.setFlags(Qt.ItemFlag.NoItemFlags)
                font = head.font()
                font.setBold(True)
                head.setFont(font)
                self.list.addItem(head)
            mark = "✓ " if lesson.key in self.done else "    "
            item = QListWidgetItem(mark + lesson.title)
            item.setData(Qt.ItemDataRole.UserRole, lesson.key)
            self.list.addItem(item)
            if lesson.key == self.current:
                self.list.setCurrentItem(item)
        self.list.blockSignals(False)
        self.progress.setText(f"{len(self.done)} of {len(L.LESSONS)} lessons done")

    def show_lesson(self, key: str) -> None:
        """Open a lesson.

        Args:
            key: Lesson.key; unknown keys are ignored.
        """
        lesson = L.lesson(key)
        if lesson is None:
            return
        self.current = key
        self.settings.setValue("learn_current", key)
        self.text.document().setDefaultStyleSheet(self._css())
        self.part_text.document().setDefaultStyleSheet(self._css())
        self.text.setHtml(f"<h2>{escape(lesson.title)}</h2>{lesson.html}")
        self.drawing.setVisible(lesson.drawing)
        self.part_text.setVisible(lesson.drawing)
        before, after = L.neighbours(key)
        self.prev.setEnabled(before is not None)
        self.next.setEnabled(after is not None)
        self.mark.setChecked(key in self.done)
        self.mark.setText("✓ Done" if key in self.done else "Mark as done")
        for row in range(self.list.count()):
            item = self.list.item(row)
            if item.data(Qt.ItemDataRole.UserRole) == key:
                self.list.blockSignals(True)
                self.list.setCurrentItem(item)
                self.list.blockSignals(False)

    def _picked(self, item: QListWidgetItem | None, _old: QListWidgetItem | None) -> None:
        """Open the lesson picked in the list.

        Args:
            item: The new row.
            _old: The previous row (unused).
        """
        key = item.data(Qt.ItemDataRole.UserRole) if item else None
        if isinstance(key, str):
            self.show_lesson(key)

    def _step(self, forward: int) -> None:
        """Go to the previous or next lesson.

        Args:
            forward: 1 for next, 0 for previous.
        """
        before, after = L.neighbours(self.current)
        target = after if forward else before
        if target:
            self.show_lesson(target)

    def _toggle_done(self) -> None:
        """Mark the open lesson done or not done, and remember it."""
        self.done = (self.done - {self.current}) if self.current in self.done else (self.done | {self.current})
        self.settings.setValue("learn_done", L.format_done(self.done))
        self._fill()
        self.show_lesson(self.current)

    def _link(self, url: QUrl) -> None:
        """Follow a link: app pages, other lessons, or the web browser.

        Args:
            url: The clicked link.
        """
        scheme, rest = url.scheme(), url.path() or url.toString().split(":", 1)[-1]
        if scheme == "app":
            self.open_page.emit(rest)
        elif scheme == "lesson":
            self.show_lesson(rest)
        elif scheme in ("http", "https"):
            QDesktopServices.openUrl(url)

    def _part(self, key: str) -> None:
        """Explain a clicked part of the drawing.

        Args:
            key: Part.key.
        """
        found = next((p for p in PARTS if p.key == key), None)
        if found:
            self.part_text.setHtml(part_html(found))

    def _save(self) -> None:
        """Save the open lesson as a standalone HTML file with a timestamp-first name."""
        lesson = L.lesson(self.current)
        if lesson is None:
            return
        default = stamped_name(datetime.now(), f"ws1040-{lesson.key}.html")
        path, _ = QFileDialog.getSaveFileName(self, "Save lesson", exportdir.save_path(self.settings, default),
                                              "Web page (*.html)")
        if path:
            exportdir.remember(self.settings, path)
            css = L.page_css("#1d2730", "#5d6b78", "#0b7a75", "#e8ecf0", "#c9d1d9", "#e3f4f2", "#fdf0e2")
            page = (f"<!DOCTYPE html><html><head><meta charset='utf-8'><title>{escape(lesson.title)}</title>"
                    f"<style>body{{font-family:sans-serif;max-width:900px;margin:24px auto;}}{css}</style></head>"
                    f"<body><h2>{escape(lesson.title)}</h2>{lesson.html}</body></html>")
            Path(path).write_text(page, encoding="utf-8")
