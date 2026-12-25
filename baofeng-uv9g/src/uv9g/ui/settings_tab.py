"""The Settings tab: Settings Groups on the left, the chosen group's form on the right.

The forms are drawn from `uv9g.settings.SPECS`. See spec: Settings.
"""

from __future__ import annotations

import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk
from typing import Callable, Optional, Union

from ..result import Err, Result
from ..settings import (GROUPS, BandLimit, Choice, Digits, DtmfCode, FmPreset, Number,
                        Spec, Switch, Text, read_setting, specs_in_group)
from . import fields

_HINTS: dict[str, str] = {
    "VFO A": "Used when the radio is in frequency (VFO) mode, side A.",
    "VFO B": "Used when the radio is in frequency (VFO) mode, side B.",
    "Memory mode": "Which channel each side shows, and whether the radio starts in channel mode.",
    "Band limits": "Edges the radio will tune. Leave these alone unless you know you need to.",
    "Messages": "The power-on message shows when Power-on display is set to Message.",
    "DTMF": "Codes the radio can send with PTT ID, and their timing.",
}

Var = Union[tk.StringVar, tk.BooleanVar]


class SettingsTab(ttk.Frame):
    """The Settings tab."""

    def __init__(self, parent: tk.Misc,
                 change: Callable[[Spec, str], Result[None]]) -> None:
        """Build the group list and an empty form area.

        Args:
            parent: The notebook.
            change: Called with a setting and its new field text; returns an
                Err when the value isn't allowed.
        """
        super().__init__(parent, padding=10)
        self._change = change
        self._memory: bytes = b""
        self._vars: dict[str, Var] = {}
        self._group = GROUPS[0]
        self.columnconfigure(1, weight=1)
        self.rowconfigure(0, weight=1)
        side = ttk.Frame(self, style="Card.TFrame", padding=6)
        side.grid(row=0, column=0, sticky="ns", padx=(0, 10))
        self.groups = ttk.Treeview(side, show="tree", selectmode="browse")
        self.groups.column("#0", width=230)
        for n, group in enumerate(GROUPS):
            self.groups.insert("", "end", iid=str(n), text=group)
        self.groups.pack(fill="both", expand=True)
        self.groups.bind("<<TreeviewSelect>>", lambda e: self._pick())
        self.groups.selection_set("0")
        self.form = ttk.Frame(self, style="Card.TFrame", padding=18)
        self.form.grid(row=0, column=1, sticky="nsew")
        self.form.columnconfigure(3, weight=1)
        self.message = ttk.Label(self, text="", style="Muted.TLabel")
        self.message.grid(row=1, column=1, sticky="w", pady=(6, 0))

    def recolor(self, surface: str, text: str, select: str) -> None:
        """Kept for the app's restyle call; the group list follows the ttk theme.

        Args:
            surface: Background.
            text: Text color.
            select: Selected row color.
        """
        digit = tkfont.nametofont("TkDefaultFont").measure("0")
        self.groups.column("#0", width=digit * 24)

    def _pick(self) -> None:
        chosen = self.groups.selection()
        if chosen:
            self._group = GROUPS[int(chosen[0])]
            self._build()

    def show(self, memory: bytes) -> None:
        """Show the settings held in a memory.

        Args:
            memory: The 0x2000-byte memory.
        """
        self._memory = memory
        if not self._vars:
            self._build()
            return
        for spec in specs_in_group(self._group):
            var = self._vars.get(spec.key)
            value = read_setting(memory, spec)
            if var is None or isinstance(value, Err):
                continue
            if isinstance(var, tk.BooleanVar):
                var.set(bool(value))
            else:
                var.set(fields.setting_text(spec, value))

    def _build(self) -> None:
        for child in self.form.winfo_children():
            child.destroy()
        self._vars = {}
        ttk.Label(self.form, text=self._group, style="Heading.TLabel").grid(
            row=0, column=0, columnspan=3, sticky="w")
        ttk.Label(self.form, text=_HINTS.get(self._group, ""), style="CardMuted.TLabel",
                  wraplength=560).grid(row=1, column=0, columnspan=3, sticky="w", pady=(0, 12))
        row = 2
        for spec in specs_in_group(self._group):
            self._row(row, spec)
            row += 1

    def _row(self, row: int, spec: Spec) -> None:
        ttk.Label(self.form, text=spec.label, style="Card.TLabel").grid(
            row=row, column=0, sticky="w", pady=4, padx=(0, 16))
        value = read_setting(self._memory, spec)
        if isinstance(value, Err):
            ttk.Label(self.form, text=value.detail, style="CardMuted.TLabel").grid(
                row=row, column=1, sticky="w")
            return
        widget: Optional[tk.Widget]
        if isinstance(spec, Switch):
            var_b = tk.BooleanVar(value=bool(value))
            self._vars[spec.key] = var_b
            widget = ttk.Checkbutton(self.form, variable=var_b, style="Card.TCheckbutton",
                                     command=self._switch_command(spec, var_b))
        else:
            var = tk.StringVar(value=fields.setting_text(spec, value))
            self._vars[spec.key] = var
            if isinstance(spec, Choice):
                widget = ttk.Combobox(self.form, textvariable=var, values=spec.choices,
                                      state="readonly", width=20)
                widget.bind("<<ComboboxSelected>>", self._event_command(spec, var))
            elif isinstance(spec, (Number, BandLimit)):
                widget = ttk.Spinbox(self.form, textvariable=var, from_=spec.low, to=spec.high,
                                     width=8, command=self._text_command(spec, var))
                self._bind_entry(widget, spec, var)
            else:
                read_only = isinstance(spec, Text) and spec.read_only
                width = 12 if isinstance(spec, (Digits, FmPreset, DtmfCode)) else 16
                widget = ttk.Entry(self.form, textvariable=var, width=width,
                                   state="readonly" if read_only else "normal")
                if not read_only:
                    self._bind_entry(widget, spec, var)
        widget.grid(row=row, column=1, sticky="w", pady=4)
        hint = spec.hint or _unit_hint(spec)
        if hint:
            ttk.Label(self.form, text=hint, style="CardMuted.TLabel").grid(
                row=row, column=2, sticky="w", padx=(12, 0))

    def _switch_command(self, spec: Spec, var: tk.BooleanVar) -> Callable[[], None]:
        return lambda: self._commit(spec, "1" if var.get() else "0")

    def _text_command(self, spec: Spec, var: tk.StringVar) -> Callable[[], None]:
        return lambda: self._commit(spec, var.get())

    def _event_command(self, spec: Spec, var: tk.StringVar) -> Callable[["tk.Event[tk.Misc]"], None]:
        return lambda event: self._commit(spec, var.get())

    def _bind_entry(self, widget: tk.Widget, spec: Spec, var: tk.StringVar) -> None:
        widget.bind("<Return>", lambda e: self._commit(spec, var.get()))
        widget.bind("<FocusOut>", lambda e: self._commit(spec, var.get()))

    def _commit(self, spec: Spec, text: str) -> None:
        current = read_setting(self._memory, spec)
        if not isinstance(current, Err) and fields.setting_text(spec, current) == text and not isinstance(spec, Switch):
            return
        result = self._change(spec, text)
        if isinstance(result, Err):
            self.message.configure(text=result.detail)
            if not isinstance(current, Err):
                var = self._vars.get(spec.key)
                if isinstance(var, tk.StringVar):
                    var.set(fields.setting_text(spec, current))
        else:
            self.message.configure(text=f"{spec.label} changed.")


def _unit_hint(spec: Spec) -> str:
    if isinstance(spec, DtmfCode):
        return "0–9, A–D, * and #, up to 5."
    if isinstance(spec, Text) and spec.read_only:
        return "Set by the radio."
    if isinstance(spec, Text):
        return "Up to 7 characters."
    return ""
