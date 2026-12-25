"""Light and Dark themes, font sizes and DPI scaling for Tk.

`palette` is pure; `apply_theme` and `apply_scaling` change Tk (shell).
See spec: Look and Feel.
"""

from __future__ import annotations

import shutil
import subprocess
import tkinter as tk
import tkinter.font as tkfont
from dataclasses import dataclass
from tkinter import ttk
from typing import Optional


@dataclass(frozen=True, slots=True)
class Palette:
    """Colors for one theme.

    Attributes:
        bg: Window background.
        surface: Cards, tables and fields.
        surface2: Headers, toolbars and hover.
        border: Lines.
        text: Main text.
        muted: Secondary text.
        accent: Main buttons and selection edges.
        accent_text: Text on accent.
        select: Selected table row.
        zebra: Every other table row.
        danger: Errors.
        warn: Warnings.
        ok: Success.
    """

    bg: str
    surface: str
    surface2: str
    border: str
    text: str
    muted: str
    accent: str
    accent_text: str
    select: str
    zebra: str
    danger: str
    warn: str
    ok: str


DARK = Palette(
    bg="#1b1e24", surface="#23272f", surface2="#2c313b", border="#3a414d",
    text="#e7eaf0", muted="#9aa4b4", accent="#4c9aff", accent_text="#0b1424",
    select="#2d4b78", zebra="#262b34", danger="#ff6b6b", warn="#f1c453", ok="#5fd38d",
)
LIGHT = Palette(
    bg="#f3f5f8", surface="#ffffff", surface2="#e9edf2", border="#cfd6e0",
    text="#1c222b", muted="#5c6878", accent="#1f6fe5", accent_text="#ffffff",
    select="#cfe1ff", zebra="#f6f8fb", danger="#c53a3a", warn="#a86c00", ok="#23864c",
)


def palette(theme: str) -> Palette:
    """Return the Palette for ``light`` or ``dark``.

    Args:
        theme: The theme name; anything else means dark.
    """
    return LIGHT if theme == "light" else DARK


def screen_dpi(xft_dpi: Optional[float], tk_dpi: float) -> float:
    """Return the DPI to scale for.

    Xft.dpi (what X11 desktops set for font scaling) wins over what Tk
    works out from the screen's reported size.

    Args:
        xft_dpi: Xft.dpi from the X resources, if set.
        tk_dpi: Tk's own measure (pixels per inch).
    """
    if xft_dpi and 48 <= xft_dpi <= 480:
        return xft_dpi
    return tk_dpi if 48 <= tk_dpi <= 480 else 96.0


def read_xft_dpi() -> Optional[float]:
    """Shell: return Xft.dpi from ``xrdb -query``, or None."""
    if not shutil.which("xrdb"):
        return None
    try:
        out = subprocess.run(["xrdb", "-query"], capture_output=True, text=True, timeout=2).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    for line in out.splitlines():
        if line.startswith("Xft.dpi:"):
            try:
                return float(line.split(":", 1)[1])
            except ValueError:
                return None
    return None


def apply_scaling(root: tk.Tk, dpi: float) -> float:
    """Shell: tell Tk how many pixels a point is, so fonts and sizes follow DPI.

    Args:
        root: The Tk root.
        dpi: Dots per inch.

    Returns:
        The scale factor relative to 96 DPI, for sizing pixels by hand.
    """
    root.tk.call("tk", "scaling", dpi / 72.0)
    return dpi / 96.0


def apply_fonts(root: tk.Misc, size_pt: int) -> dict[str, tkfont.Font]:
    """Shell: set every named Tk font to the chosen size.

    Args:
        root: Any widget.
        size_pt: Base size in points.

    Returns:
        The app's own fonts: ``title``, ``heading``, ``small`` and ``mono``.
    """
    for name in ("TkDefaultFont", "TkTextFont", "TkMenuFont", "TkHeadingFont",
                 "TkTooltipFont", "TkCaptionFont", "TkIconFont", "TkSmallCaptionFont"):
        tkfont.nametofont(name, root).configure(size=size_pt)
    tkfont.nametofont("TkFixedFont", root).configure(size=size_pt)
    tkfont.nametofont("TkHeadingFont", root).configure(weight="bold")
    family = tkfont.nametofont("TkDefaultFont", root).actual("family")
    fixed = tkfont.nametofont("TkFixedFont", root).actual("family")

    def named(key: str, **options: object) -> tkfont.Font:
        name = f"Uv9g{key}"
        try:
            font = tkfont.nametofont(name, root)
            font.configure(**options)  # type: ignore[arg-type]  # Tk options are untyped keywords
        except tk.TclError:
            font = tkfont.Font(root, name=name, **options)  # type: ignore[arg-type]  # as above
        return font

    return {
        "title": named("Title", family=family, size=size_pt + 5, weight="bold"),
        "heading": named("Heading", family=family, size=size_pt + 1, weight="bold"),
        "small": named("Small", family=family, size=max(7, size_pt - 1)),
        "mono": named("Mono", family=fixed, size=size_pt),
    }


def apply_theme(root: tk.Tk, pal: Palette, size_pt: int) -> None:
    """Shell: style every ttk widget and classic Tk widget with a Palette.

    Args:
        root: The Tk root.
        pal: Colors.
        size_pt: Base font size, for row heights and padding.
    """
    style = ttk.Style(root)
    style.theme_use("clam")
    fonts = apply_fonts(root, size_pt)
    line = tkfont.nametofont("TkDefaultFont", root).metrics("linespace")
    pad = max(4, line // 4)
    style.configure(".", background=pal.bg, foreground=pal.text, fieldbackground=pal.surface,
                    bordercolor=pal.border, lightcolor=pal.border, darkcolor=pal.border,
                    troughcolor=pal.surface2, focuscolor=pal.accent, insertcolor=pal.text,
                    selectbackground=pal.select, selectforeground=pal.text,
                    font="TkDefaultFont")
    style.map(".", foreground=[("disabled", pal.muted)])
    style.configure("TFrame", background=pal.bg)
    style.configure("Card.TFrame", background=pal.surface, relief="solid", borderwidth=1)
    style.configure("Bar.TFrame", background=pal.surface2)
    style.configure("TLabel", background=pal.bg, foreground=pal.text)
    style.configure("Card.TLabel", background=pal.surface)
    style.configure("Bar.TLabel", background=pal.surface2)
    style.configure("Muted.TLabel", foreground=pal.muted, font=fonts["small"])
    style.configure("CardMuted.TLabel", background=pal.surface, foreground=pal.muted,
                    font=fonts["small"])
    style.configure("BarMuted.TLabel", background=pal.surface2, foreground=pal.muted)
    style.configure("Title.TLabel", font=fonts["title"], background=pal.surface2)
    style.configure("Heading.TLabel", font=fonts["heading"], background=pal.surface)
    style.configure("Section.TLabel", font=fonts["heading"], background=pal.bg)
    style.configure("Error.TLabel", foreground=pal.danger, background=pal.surface)
    style.configure("Warn.TLabel", foreground=pal.warn, background=pal.surface)
    style.configure("Ok.TLabel", foreground=pal.ok, background=pal.surface2)
    style.configure("Pill.TLabel", background=pal.surface, foreground=pal.muted,
                    padding=(pad * 2, pad // 2), font=fonts["small"])
    style.configure("Halt.TFrame", background=pal.danger)
    style.configure("Halt.TLabel", background=pal.danger, foreground="#ffffff")
    style.configure("TButton", background=pal.surface2, foreground=pal.text,
                    padding=(pad * 2, pad), borderwidth=1, relief="flat")
    style.map("TButton", background=[("pressed", pal.border), ("active", pal.border)],
              foreground=[("disabled", pal.muted)])
    style.configure("Accent.TButton", background=pal.accent, foreground=pal.accent_text,
                    font=fonts["heading"], padding=(pad * 3, pad))
    style.map("Accent.TButton", background=[("disabled", pal.surface2), ("active", pal.accent)],
              foreground=[("disabled", pal.muted)])
    style.configure("Danger.TButton", background=pal.danger, foreground="#ffffff",
                    font=fonts["heading"], padding=(pad * 3, pad))
    style.map("Danger.TButton", background=[("disabled", pal.surface2), ("active", pal.danger)])
    style.configure("Tool.TButton", padding=(pad + 2, pad // 2), width=0)
    # The always-visible text-size and theme buttons in the header: bordered and on the
    # card color, so they read as buttons on the header bar; the chosen theme is accented.
    style.configure("Seg.TButton", background=pal.surface, foreground=pal.text,
                    padding=(pad + 2, pad // 2), width=0, relief="solid", borderwidth=1)
    style.map("Seg.TButton", background=[("pressed", pal.border), ("active", pal.border)])
    style.configure("SegOn.TButton", background=pal.accent, foreground=pal.accent_text,
                    padding=(pad + 2, pad // 2), width=0, relief="solid", borderwidth=1)
    style.map("SegOn.TButton", background=[("pressed", pal.accent), ("active", pal.accent)])
    style.configure("TCheckbutton", background=pal.bg, foreground=pal.text,
                    indicatorbackground=pal.surface, indicatorforeground=pal.accent)
    style.map("TCheckbutton", background=[("active", pal.bg)],
              indicatorbackground=[("selected", pal.surface)])
    style.configure("Card.TCheckbutton", background=pal.surface)
    style.map("Card.TCheckbutton", background=[("active", pal.surface)])
    style.configure("Card.TRadiobutton", background=pal.surface, foreground=pal.text,
                    indicatorbackground=pal.surface, indicatorforeground=pal.accent)
    style.map("Card.TRadiobutton", background=[("active", pal.surface)])
    style.configure("TEntry", fieldbackground=pal.surface, foreground=pal.text, padding=pad // 2)
    style.configure("Bad.TEntry", fieldbackground=pal.surface, bordercolor=pal.danger,
                    lightcolor=pal.danger, darkcolor=pal.danger)
    style.map("TEntry", fieldbackground=[("readonly", pal.surface2)],
              bordercolor=[("focus", pal.accent)], lightcolor=[("focus", pal.accent)])
    style.configure("TCombobox", fieldbackground=pal.surface, background=pal.surface2,
                    foreground=pal.text, arrowcolor=pal.text, padding=pad // 2)
    style.map("TCombobox", fieldbackground=[("readonly", pal.surface)],
              selectbackground=[("readonly", pal.surface)],
              selectforeground=[("readonly", pal.text)],
              bordercolor=[("focus", pal.accent)], lightcolor=[("focus", pal.accent)])
    style.configure("TSpinbox", fieldbackground=pal.surface, background=pal.surface2,
                    foreground=pal.text, arrowcolor=pal.text, padding=pad // 2)
    style.configure("TNotebook", background=pal.bg, borderwidth=0, tabmargins=(pad, pad, pad, 0))
    style.configure("TNotebook.Tab", background=pal.bg, foreground=pal.muted,
                    padding=(pad * 3, pad), borderwidth=0, font=fonts["heading"])
    style.map("TNotebook.Tab", background=[("selected", pal.surface)],
              foreground=[("selected", pal.text)], lightcolor=[("selected", pal.accent)])
    style.configure("Treeview", background=pal.surface, fieldbackground=pal.surface,
                    foreground=pal.text, rowheight=int(line * 1.6), borderwidth=0)
    style.map("Treeview", background=[("selected", pal.select)],
              foreground=[("selected", pal.text)])
    style.configure("Treeview.Heading", background=pal.surface2, foreground=pal.muted,
                    relief="flat", font=fonts["heading"], padding=(pad, pad))
    style.map("Treeview.Heading", background=[("active", pal.border)])
    style.configure("TScrollbar", background=pal.surface2, troughcolor=pal.bg,
                    bordercolor=pal.bg, arrowcolor=pal.muted, gripcount=0)
    style.configure("Horizontal.TProgressbar", background=pal.accent, troughcolor=pal.surface2,
                    bordercolor=pal.border, thickness=max(8, line // 2))
    style.configure("TSeparator", background=pal.border)
    style.configure("TLabelframe", background=pal.surface, bordercolor=pal.border)
    style.configure("TLabelframe.Label", background=pal.surface, foreground=pal.muted,
                    font=fonts["heading"])
    root.configure(background=pal.bg)
    # Classic Tk widgets (menus, listboxes, the combobox drop-down) read the option database.
    for pattern, value in (
        ("*Menu.background", pal.surface), ("*Menu.foreground", pal.text),
        ("*Menu.activeBackground", pal.select), ("*Menu.activeForeground", pal.text),
        ("*Menu.relief", "flat"), ("*Menu.borderWidth", "1"),
        ("*TCombobox*Listbox.background", pal.surface),
        ("*TCombobox*Listbox.foreground", pal.text),
        ("*TCombobox*Listbox.selectBackground", pal.select),
        ("*TCombobox*Listbox.selectForeground", pal.text),
        ("*Listbox.background", pal.surface), ("*Listbox.foreground", pal.text),
        ("*Listbox.selectBackground", pal.select), ("*Listbox.selectForeground", pal.text),
        ("*Text.background", pal.surface), ("*Text.foreground", pal.text),
    ):
        root.option_add(pattern, value)
