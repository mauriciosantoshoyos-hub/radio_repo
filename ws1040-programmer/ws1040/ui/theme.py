"""Light and Dark looks, built as a Qt style sheet from a palette (see spec: Look and feel)."""

from __future__ import annotations

from dataclasses import dataclass

DEFAULT_PT = 10
MIN_PT = 7
MAX_PT = 24


@dataclass(frozen=True, slots=True)
class Palette:
    """The colors of one theme.

    Attributes:
        name: "light" or "dark".
        window: Main background.
        panel: Cards, tables and forms.
        sidebar: The navigation column.
        text: Normal text.
        muted: Secondary text.
        border: Lines between areas.
        accent: Buttons, selection and focus.
        accent_text: Text on the accent color.
        warn: Warnings and errors.
        ok: Success.
        lcd: The scanner screen's backlight.
        lcd_text: The scanner screen's characters.
    """

    name: str
    window: str
    panel: str
    sidebar: str
    text: str
    muted: str
    border: str
    accent: str
    accent_text: str
    warn: str
    ok: str
    lcd: str
    lcd_text: str


LIGHT = Palette(
    "light", "#f3f5f7", "#ffffff", "#e8ecf0", "#1d2730", "#5d6b78", "#d5dce3",
    "#0b7a75", "#ffffff", "#c2410c", "#15803d", "#c9e4a8", "#22301a",
)
DARK = Palette(
    "dark", "#15191e", "#1e242b", "#11151a", "#e6edf3", "#93a1ad", "#2c353f",
    "#2fb3a8", "#0b1a19", "#fb923c", "#4ade80", "#f2b544", "#2a1d05",
)


def palette_for(name: str) -> Palette:
    """Return the palette for a theme name; anything but "dark" is light.

    Args:
        name: The remembered choice.
    """
    return DARK if name == "dark" else LIGHT


def clamp_pt(pt: int) -> int:
    """Return a font size kept inside the allowed range.

    Args:
        pt: The wanted size in points.
    """
    return max(MIN_PT, min(MAX_PT, pt))


def arrow_svg(color: str, up: bool) -> str:
    """Return a small chevron as SVG, for spin box and dropdown arrows.

    Args:
        color: Stroke color.
        up: True for an upward chevron.
    """
    points = "2,7 6,3 10,7" if up else "2,4 6,8 10,4"
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="12" height="12" viewBox="0 0 12 12">'
        f'<polyline points="{points}" fill="none" stroke="{color}" stroke-width="1.8" '
        'stroke-linecap="round" stroke-linejoin="round"/></svg>'
    )


def style_sheet(p: Palette, pt: int, arrows: str) -> str:
    """Return the whole app's style sheet.

    Args:
        p: The theme's colors.
        pt: The base font size in points; headings scale from it.
        arrows: Folder holding up.svg and down.svg drawn in this theme's colors.
    """
    big = pt + 8
    mid = pt + 3
    return f"""
* {{ font-size: {pt}pt; color: {p.text}; }}
QMainWindow, QDialog, QWidget#page {{ background: {p.window}; }}
QWidget#sidebar {{ background: {p.sidebar}; border-right: 1px solid {p.border}; }}
QListWidget#nav {{ background: transparent; border: none; outline: none; padding: 6px; }}
QListWidget#nav::item {{ padding: 9px 14px; border-radius: 8px; margin: 1px 0; color: {p.muted}; }}
QListWidget#nav::item:hover {{ background: {p.panel}; color: {p.text}; }}
QListWidget#nav::item:selected {{ background: {p.accent}; color: {p.accent_text}; font-weight: 600; }}
QLabel#brand {{ font-size: {mid}pt; font-weight: 700; padding: 16px 16px 4px 16px; }}
QLabel#brandsub {{ color: {p.muted}; padding: 0 16px 12px 16px; }}
QLabel#title {{ font-size: {big}pt; font-weight: 700; }}
QLabel#subtitle, QLabel#muted {{ color: {p.muted}; }}
QLabel#cardvalue {{ font-size: {big + 6}pt; font-weight: 700; color: {p.accent}; }}
QLabel#cardlabel {{ color: {p.muted}; }}
QLabel#error {{ color: {p.warn}; font-weight: 600; }}
QLabel#okay {{ color: {p.ok}; font-weight: 600; }}
QFrame#card, QGroupBox {{ background: {p.panel}; border: 1px solid {p.border}; border-radius: 12px; }}
QGroupBox {{ margin-top: 14px; padding: 14px 12px 10px 12px; font-weight: 600; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 14px; padding: 0 4px; color: {p.muted}; }}
QPushButton {{ background: {p.panel}; border: 1px solid {p.border}; border-radius: 8px; padding: 6px 14px; }}
QPushButton:hover {{ border-color: {p.accent}; }}
QPushButton:pressed {{ background: {p.sidebar}; }}
QPushButton:disabled {{ color: {p.muted}; }}
QPushButton#primary {{ background: {p.accent}; color: {p.accent_text}; border: none; font-weight: 600; }}
QPushButton#primary:hover {{ background: {p.accent}; border: 1px solid {p.text}; }}
QPushButton#danger {{ color: {p.warn}; }}
QPushButton:checked {{ background: {p.accent}; color: {p.accent_text}; border-color: {p.accent}; }}
QPushButton#key {{ min-width: 46px; min-height: 30px; border-radius: 10px; font-weight: 600; }}
QToolBar {{ background: {p.panel}; border: none; border-bottom: 1px solid {p.border}; padding: 4px; spacing: 6px; }}
QToolButton {{ border-radius: 6px; padding: 4px 8px; }}
QToolButton:hover {{ background: {p.sidebar}; }}
QToolButton:checked {{ background: {p.accent}; color: {p.accent_text}; }}
QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox, QPlainTextEdit {{
    background: {p.panel}; border: 1px solid {p.border}; border-radius: 6px; padding: 4px 6px;
    selection-background-color: {p.accent}; selection-color: {p.accent_text}; }}
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {{ border-color: {p.accent}; }}
QSpinBox::up-button, QDoubleSpinBox::up-button {{ subcontrol-origin: border; subcontrol-position: top right;
    width: 20px; border: none; background: transparent; }}
QSpinBox::down-button, QDoubleSpinBox::down-button {{ subcontrol-origin: border; subcontrol-position: bottom right;
    width: 20px; border: none; background: transparent; }}
QSpinBox::up-arrow, QDoubleSpinBox::up-arrow {{ image: url({arrows}/up.svg); width: 9px; height: 9px; }}
QSpinBox::down-arrow, QDoubleSpinBox::down-arrow {{ image: url({arrows}/down.svg); width: 9px; height: 9px; }}
QComboBox::drop-down {{ subcontrol-origin: padding; subcontrol-position: center right; width: 22px; border: none; }}
QComboBox::down-arrow {{ image: url({arrows}/down.svg); width: 10px; height: 10px; }}
QScrollBar:vertical {{ background: transparent; width: 11px; margin: 2px; }}
QScrollBar:horizontal {{ background: transparent; height: 11px; margin: 2px; }}
QScrollBar::handle {{ background: {p.border}; border-radius: 4px; min-height: 24px; min-width: 24px; }}
QScrollBar::handle:hover {{ background: {p.muted}; }}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{ background: none; border: none;
    width: 0; height: 0; }}
QToolBar::separator {{ background: {p.border}; width: 1px; margin: 4px 6px; }}
QPushButton#chip {{ padding: 3px 0; border-radius: 7px; }}
QSplitter::handle {{ background: transparent; }}
QComboBox QAbstractItemView {{ background: {p.panel}; selection-background-color: {p.accent};
    selection-color: {p.accent_text}; }}
QTableWidget, QTableView, QListWidget {{ background: {p.panel}; border: 1px solid {p.border};
    border-radius: 10px; gridline-color: {p.border}; alternate-background-color: {p.window};
    selection-background-color: {p.accent}; selection-color: {p.accent_text}; }}
QHeaderView::section {{ background: {p.sidebar}; color: {p.muted}; border: none;
    border-bottom: 1px solid {p.border}; padding: 6px; font-weight: 600; }}
QTabWidget::pane {{ border: 1px solid {p.border}; border-radius: 10px; background: {p.panel}; top: -1px; }}
QTabBar::tab {{ padding: 7px 16px; color: {p.muted}; border: none; }}
QTabBar::tab:selected {{ color: {p.accent}; border-bottom: 2px solid {p.accent}; font-weight: 600; }}
QProgressBar {{ border: 1px solid {p.border}; border-radius: 6px; background: {p.window};
    text-align: center; min-height: 14px; }}
QProgressBar::chunk {{ background: {p.accent}; border-radius: 5px; }}
QStatusBar {{ background: {p.panel}; border-top: 1px solid {p.border}; color: {p.muted}; }}
QScrollArea {{ border: none; background: transparent; }}
QCheckBox {{ spacing: 8px; }}
QToolTip {{ background: {p.panel}; color: {p.text}; border: 1px solid {p.border}; padding: 4px; }}
QMenuBar {{ background: {p.panel}; }}
QMenu {{ background: {p.panel}; border: 1px solid {p.border}; }}
QMenu::item:selected {{ background: {p.accent}; color: {p.accent_text}; }}
"""
