"""The Channels tab: the Channel Table and the Channel Editor beside it.

Widgets are the shell; they turn user actions into calls on `Actions`
and draw whatever `show` is given. See spec: Channels.
"""

from __future__ import annotations

import tkinter as tk
import tkinter.font as tkfont
from dataclasses import dataclass
from tkinter import ttk
from typing import Callable, Literal, Optional, Sequence

from ..channel import BadSlot, Channel, Duplex, DUPLEX_LABELS, Slot
from ..result import Err
from ..validate import Issue
from . import fields
from .fields import ChannelForm, ToneForm
from .theme import Palette


@dataclass(frozen=True)
class Actions:
    """What the Channels tab can ask the app to do.

    Attributes:
        set_slots: Store channels: (slot, Channel or None) pairs and an Undo label.
        move: Move the selected slots by -1 or +1.
        insert: Open an empty slot at a slot number.
        delete: Remove slots and close the gap.
        clear: Empty slots in place.
        sort: Sort the given slots by ``frequency`` or ``name``.
        copy: Copy slots to the clipboard.
        paste: Paste from the clipboard starting at a slot.
        template: Open the Channel Template dialog at a slot.
        bulk: Change one field on many slots: (slots, field, value).
        status: Show a line in the status bar.
    """

    set_slots: Callable[[Sequence[tuple[int, Optional[Channel]]], str], bool]
    move: Callable[[Sequence[int], int], None]
    insert: Callable[[int], None]
    delete: Callable[[Sequence[int]], None]
    clear: Callable[[Sequence[int]], None]
    sort: Callable[[Sequence[int], str], None]
    copy: Callable[[Sequence[int]], None]
    paste: Callable[[int], None]
    template: Callable[[int], None]
    bulk: Callable[[Sequence[int], str, object], None]
    status: Callable[[str], None]


class ToneField:
    """Three widgets for one tone: kind, value and DCS polarity."""

    def __init__(self, parent: ttk.Frame, row: int, label: str, on_change: Callable[[], None]) -> None:
        """Build the widgets in ``parent`` at a grid row.

        Args:
            parent: The editor frame.
            row: Grid row.
            label: ``TX tone`` or ``RX tone``.
            on_change: Called when the user changes anything.
        """
        ttk.Label(parent, text=label, style="Card.TLabel").grid(row=row, column=0, sticky="w", pady=2)
        box = ttk.Frame(parent, style="Card.TFrame")
        box.grid(row=row, column=1, sticky="ew", pady=2)
        box.configure(borderwidth=0)
        self.kind = tk.StringVar(value="None")
        self.value = tk.StringVar()
        self.inverted = tk.BooleanVar()
        self._kind_box = ttk.Combobox(box, textvariable=self.kind, values=fields.TONE_KINDS,
                                      state="readonly", width=6)
        self._kind_box.pack(side="left")
        self._value_box = ttk.Combobox(box, textvariable=self.value, width=7)
        self._value_box.pack(side="left", padx=(4, 0))
        self._pol = ttk.Checkbutton(box, text="Inverted", variable=self.inverted,
                                    style="Card.TCheckbutton", command=on_change)
        self._pol.pack(side="left", padx=(6, 0))
        def kind_picked(event: "tk.Event[ttk.Combobox]") -> None:
            self._sync(True)
            on_change()

        self._kind_box.bind("<<ComboboxSelected>>", kind_picked)
        self._value_box.bind("<<ComboboxSelected>>", lambda e: on_change())
        self._value_box.bind("<KeyRelease>", lambda e: on_change())
        self._sync(False)

    def _sync(self, reset_value: bool) -> None:
        kind = self.kind.get()
        if kind == "CTCSS":
            self._value_box.configure(values=fields.CTCSS_CHOICES, state="normal")
            if reset_value and self.value.get() not in fields.CTCSS_CHOICES:
                self.value.set("88.5")
        elif kind == "DCS":
            self._value_box.configure(values=fields.DCS_CHOICES, state="normal")
            if reset_value and self.value.get() not in fields.DCS_CHOICES:
                self.value.set("023")
        else:
            self._value_box.configure(values=(), state="disabled")
            self.value.set("")
        self._pol.state(["!disabled"] if kind == "DCS" else ["disabled"])

    def get(self) -> ToneForm:
        """Return the fields as a ToneForm."""
        return ToneForm(self.kind.get(), self.value.get(), self.inverted.get())

    def set(self, form: ToneForm) -> None:
        """Show a ToneForm.

        Args:
            form: The tone fields to show.
        """
        self.kind.set(form.kind)
        self._sync(False)
        self.value.set(form.value)
        self.inverted.set(form.inverted)


class ChannelEditor(ttk.Frame):
    """The form on the right that edits the selected channel."""

    def __init__(self, parent: tk.Misc, actions: Actions) -> None:
        """Build the form.

        Args:
            parent: Where it goes.
            actions: The app's callbacks.
        """
        super().__init__(parent, style="Card.TFrame", padding=14)
        self._actions = actions
        self._slot: Optional[int] = None
        self._selection: tuple[int, ...] = ()
        self._loading = False
        self.columnconfigure(1, weight=1)
        self.title = ttk.Label(self, text="No channel selected", style="Heading.TLabel")
        self.title.grid(row=0, column=0, columnspan=2, sticky="w")
        self.subtitle = ttk.Label(self, text="Pick a row on the left.", style="CardMuted.TLabel",
                                  wraplength=300)
        self.subtitle.grid(row=1, column=0, columnspan=2, sticky="w", pady=(0, 10))

        self.name = tk.StringVar()
        self.rx = tk.StringVar()
        self.duplex = tk.StringVar(value=fields.DUPLEX_CHOICES[0])
        self.amount = tk.StringVar()
        self.power = tk.StringVar(value=fields.POWER_CHOICES[0])
        self.wide = tk.StringVar(value="wide")
        self.scan = tk.BooleanVar(value=True)
        self.bcl = tk.BooleanVar()
        self.ptt = tk.StringVar(value=fields.PTT_CHOICES[0])
        self.scode = tk.StringVar(value="1")

        self._widgets: list[tk.Widget] = []
        row = 2
        self.name_entry = self._entry(row, "Name", self.name, "Up to 7 characters.")
        self.name_entry.configure(validate="key",
                                  validatecommand=(self.register(lambda p: len(p) <= 7), "%P"))
        row += 1
        self.rx_entry = self._entry(row, "RX MHz", self.rx, "Receive frequency in MHz, for example 462.5625.")
        row += 1
        ttk.Label(self, text="Duplex", style="Card.TLabel").grid(row=row, column=0, sticky="w", pady=2)
        dup = ttk.Combobox(self, textvariable=self.duplex, values=fields.DUPLEX_CHOICES,
                           state="readonly", width=12)
        dup.grid(row=row, column=1, sticky="w", pady=2)
        dup.bind("<<ComboboxSelected>>", lambda e: self._duplex_changed())
        self._widgets.append(dup)
        row += 1
        self.amount_label = ttk.Label(self, text="Offset MHz", style="Card.TLabel")
        self.amount_label.grid(row=row, column=0, sticky="w", pady=2)
        self.amount_entry = ttk.Entry(self, textvariable=self.amount, width=14)
        self.amount_entry.grid(row=row, column=1, sticky="w", pady=2)
        self.amount_entry.bind("<KeyRelease>", lambda e: self._changed())
        self._widgets.append(self.amount_entry)
        row += 1
        ttk.Separator(self).grid(row=row, column=0, columnspan=2, sticky="ew", pady=6)
        row += 1
        self.tx_tone = ToneField(self, row, "TX tone", self._changed)
        row += 1
        self.rx_tone = ToneField(self, row, "RX tone", self._changed)
        row += 1
        same = ttk.Button(self, text="Copy TX tone to RX", style="Tool.TButton",
                          command=self._rx_same_as_tx)
        same.grid(row=row, column=1, sticky="w", pady=(2, 0))
        self._widgets.append(same)
        row += 1
        ttk.Separator(self).grid(row=row, column=0, columnspan=2, sticky="ew", pady=6)
        row += 1
        self._combo(row, "Power", self.power, fields.POWER_CHOICES)
        row += 1
        ttk.Label(self, text="Bandwidth", style="Card.TLabel").grid(row=row, column=0, sticky="w", pady=2)
        bw = ttk.Frame(self, style="Card.TFrame")
        bw.configure(borderwidth=0)
        bw.grid(row=row, column=1, sticky="w")
        for text, val in (("Wide", "wide"), ("Narrow", "narrow")):
            rb = ttk.Radiobutton(bw, text=text, value=val, variable=self.wide,
                                 style="Card.TRadiobutton", command=self._changed)
            rb.pack(side="left", padx=(0, 8))
        row += 1
        flags = ttk.Frame(self, style="Card.TFrame")
        flags.configure(borderwidth=0)
        flags.grid(row=row, column=1, sticky="w", pady=2)
        ttk.Checkbutton(flags, text="Scan", variable=self.scan, style="Card.TCheckbutton",
                        command=self._changed).pack(side="left", padx=(0, 10))
        bcl = ttk.Checkbutton(flags, text="Busy lockout", variable=self.bcl,
                              style="Card.TCheckbutton", command=self._changed)
        bcl.pack(side="left")
        _Tip(bcl, "Busy Channel Lockout: the radio won't transmit while someone else is.")
        row += 1
        self._combo(row, "PTT ID", self.ptt, fields.PTT_CHOICES)
        row += 1
        self._combo(row, "S-Code", self.scode, fields.SCODE_CHOICES, width=4)
        row += 1
        self.message = ttk.Label(self, text="", style="Error.TLabel", wraplength=300, justify="left")
        self.message.grid(row=row, column=0, columnspan=2, sticky="w", pady=(10, 0))
        row += 1
        buttons = ttk.Frame(self, style="Card.TFrame")
        buttons.configure(borderwidth=0)
        buttons.grid(row=row, column=0, columnspan=2, sticky="ew", pady=(10, 0))
        self.apply_btn = ttk.Button(buttons, text="Apply", style="Accent.TButton", command=self.apply)
        self.apply_btn.pack(side="left")
        self.revert_btn = ttk.Button(buttons, text="Revert", command=self.revert)
        self.revert_btn.pack(side="left", padx=6)
        self.clear_btn = ttk.Button(buttons, text="Clear slot", command=self._clear)
        self.clear_btn.pack(side="right")
        for var in (self.name, self.rx):
            var.trace_add("write", lambda *a: self._changed())
        self._current: Optional[ChannelForm] = None
        self.show_none()

    def _entry(self, row: int, label: str, var: tk.StringVar, hint: str) -> ttk.Entry:
        ttk.Label(self, text=label, style="Card.TLabel").grid(row=row, column=0, sticky="w", pady=(2, 0))
        entry = ttk.Entry(self, textvariable=var, width=16)
        entry.grid(row=row, column=1, sticky="ew", pady=(2, 0))
        entry.bind("<Return>", lambda e: self.apply())
        _Tip(entry, hint)
        self._widgets.append(entry)
        return entry

    def _combo(self, row: int, label: str, var: tk.StringVar, values: Sequence[str],
               width: int = 14) -> None:
        ttk.Label(self, text=label, style="Card.TLabel").grid(row=row, column=0, sticky="w", pady=2)
        box = ttk.Combobox(self, textvariable=var, values=tuple(values), state="readonly", width=width)
        box.grid(row=row, column=1, sticky="w", pady=2)
        box.bind("<<ComboboxSelected>>", lambda e: self._changed())
        self._widgets.append(box)

    def _duplex_changed(self) -> None:
        self._update_amount()
        self._changed()

    def _update_amount(self) -> None:
        choice = self.duplex.get()
        if choice == DUPLEX_LABELS[Duplex.SPLIT]:
            self.amount_label.configure(text="TX MHz")
            self.amount_entry.state(["!disabled"])
        elif choice in (DUPLEX_LABELS[Duplex.PLUS], DUPLEX_LABELS[Duplex.MINUS]):
            self.amount_label.configure(text="Offset MHz")
            self.amount_entry.state(["!disabled"])
            if not self.amount.get() and not self._loading:
                self.amount.set("5.0000")
        else:
            self.amount_label.configure(text="Offset MHz")
            self.amount_entry.state(["disabled"])

    def _rx_same_as_tx(self) -> None:
        self.rx_tone.set(self.tx_tone.get())
        self._changed()

    def form(self) -> ChannelForm:
        """Return what the editor holds now."""
        return ChannelForm(
            name=self.name.get(), rx=self.rx.get(), duplex=self.duplex.get(),
            amount=self.amount.get(), tx_tone=self.tx_tone.get(), rx_tone=self.rx_tone.get(),
            power=self.power.get(), wide=self.wide.get() == "wide", scan=self.scan.get(),
            bcl=self.bcl.get(), ptt_id=self.ptt.get(), scode=self.scode.get(),
        )

    def _load(self, form: ChannelForm) -> None:
        self._loading = True
        self.name.set(form.name)
        self.rx.set(form.rx)
        self.duplex.set(form.duplex)
        self.amount.set(form.amount)
        self.tx_tone.set(form.tx_tone)
        self.rx_tone.set(form.rx_tone)
        self.power.set(form.power)
        self.wide.set("wide" if form.wide else "narrow")
        self.scan.set(form.scan)
        self.bcl.set(form.bcl)
        self.ptt.set(form.ptt_id)
        self.scode.set(form.scode)
        self._update_amount()
        self._current = form
        self._loading = False
        self._changed()

    def _set_enabled(self, enabled: bool) -> None:
        for widget in self._widgets:
            if isinstance(widget, ttk.Widget):
                widget.state(["!disabled"] if enabled else ["disabled"])
        for btn in (self.apply_btn, self.revert_btn, self.clear_btn):
            btn.state(["!disabled"] if enabled else ["disabled"])
        if enabled:
            self._update_amount()

    def show_none(self) -> None:
        """Show that nothing is selected."""
        self._slot = None
        self.title.configure(text="No channel selected")
        self.subtitle.configure(text="Pick a row on the left to edit it.")
        self._load(ChannelForm())
        self._set_enabled(False)
        self.message.configure(text="")

    def show_many(self, selection: Sequence[int]) -> None:
        """Show that several rows are selected.

        Args:
            selection: The selected slots.
        """
        self._slot = None
        self._selection = tuple(selection)
        self.title.configure(text=f"{len(selection)} channels selected")
        self.subtitle.configure(
            text="Right-click the table to change power, width, scan or lockout for all of them, "
                 "or to copy, move, sort or delete them.")
        self._set_enabled(False)
        self.message.configure(text="")

    def show(self, index: int, slot: Slot, near: Optional[Channel], issues: Sequence[Issue]) -> None:
        """Show one slot.

        Args:
            index: Slot number.
            slot: What it holds.
            near: The nearest channel above it, used to pre-fill an empty slot.
            issues: Checks for this slot.
        """
        self._slot = index
        self._selection = (index,)
        self._set_enabled(True)
        if isinstance(slot, BadSlot):
            self.title.configure(text=f"Channel {index}")
            self.subtitle.configure(text=f"This slot can't be read ({slot.reason}). "
                                         "Saving a new channel here replaces it.")
            self._load(fields.new_channel_form(near))
        elif slot is None:
            self.title.configure(text=f"Channel {index} · empty")
            self.subtitle.configure(text="Fill in the fields and press Apply to create it.")
            self._load(fields.new_channel_form(near))
        else:
            self.title.configure(text=f"Channel {index}" + (f" · {slot.name}" if slot.name else ""))
            notes = "\n".join(f"• {i.text}" for i in issues)
            self.subtitle.configure(text=notes or "Changes apply when you press Apply or Enter.")
            self._load(fields.form_from_channel(slot))

    def _changed(self) -> None:
        if self._loading or self._slot is None:
            return
        result = fields.channel_from_form(self.form())
        if isinstance(result, Err):
            self.message.configure(text=result.detail, style="Error.TLabel")
            self.apply_btn.state(["disabled"])
        else:
            dirty = self.form() != self._current
            self.message.configure(text="Not applied yet." if dirty else "", style="Warn.TLabel")
            self.apply_btn.state(["!disabled"])

    def apply(self) -> None:
        """Store the form in the slot, if it is valid."""
        if self._slot is None:
            return
        result = fields.channel_from_form(self.form())
        if isinstance(result, Err):
            self.message.configure(text=result.detail, style="Error.TLabel")
            return
        label = f"Edit channel {self._slot}"
        if self._actions.set_slots([(self._slot, result)], label):
            self._current = self.form()
            self.message.configure(text="")

    def revert(self) -> None:
        """Throw away edits not applied yet."""
        if self._current is not None:
            self._load(self._current)

    def _clear(self) -> None:
        if self._slot is not None:
            self._actions.clear([self._slot])

    def has_pending(self) -> bool:
        """Return True when the form holds edits not applied yet."""
        return self._slot is not None and self._current is not None and self.form() != self._current


class ChannelsTab(ttk.Frame):
    """The whole Channels tab."""

    def __init__(self, parent: tk.Misc, actions: Actions, pal: Palette) -> None:
        """Build the toolbar, table and editor.

        Args:
            parent: The notebook.
            actions: The app's callbacks.
            pal: Colors, for row tags.
        """
        super().__init__(parent, padding=(10, 10, 10, 6))
        self._actions = actions
        self._slots: tuple[Slot, ...] = ()
        self._issues: dict[int, tuple[Issue, ...]] = {}
        self._shown: tuple[tuple[int, ...], tuple[Slot, ...]] = ((), ())
        self.query = tk.StringVar()
        self.show_empty = tk.BooleanVar(value=True)
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)
        self._toolbar()
        body = ttk.Frame(self)
        body.grid(row=1, column=0, sticky="nsew")
        body.columnconfigure(0, weight=1)
        body.rowconfigure(0, weight=1)
        table_box = ttk.Frame(body, style="Card.TFrame")
        table_box.grid(row=0, column=0, sticky="nsew")
        table_box.columnconfigure(0, weight=1)
        table_box.rowconfigure(0, weight=1)
        self.tree = ttk.Treeview(table_box, columns=[c[0] for c in fields.COLUMNS],
                                 show="headings", selectmode="extended")
        for key, title, width in fields.COLUMNS:
            anchor = _anchor(key)
            self.tree.heading(key, text=title, anchor=anchor)
            self.tree.column(key, width=width * 9, minwidth=width * 6, anchor=anchor,
                             stretch=key == "check")
        ys = ttk.Scrollbar(table_box, orient="vertical", command=self.tree.yview)
        xs = ttk.Scrollbar(table_box, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=ys.set, xscrollcommand=xs.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        ys.grid(row=0, column=1, sticky="ns")
        xs.grid(row=1, column=0, sticky="ew")
        self.editor = ChannelEditor(body, actions)
        self.editor.grid(row=0, column=1, sticky="ns", padx=(10, 0))
        self.tree.bind("<<TreeviewSelect>>", lambda e: self._selection_changed())
        self.tree.bind("<Button-3>", self._context_menu)
        self.tree.bind("<Delete>", lambda e: self._do(actions.clear))
        self.tree.bind("<Return>", lambda e: self.editor.name_entry.focus_set())
        self.tree.bind("<Control-Up>", self._move_key(-1))
        self.tree.bind("<Control-Down>", self._move_key(1))
        self.recolor(pal)

    def _toolbar(self) -> None:
        bar = ttk.Frame(self)
        bar.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        ttk.Label(bar, text="Search").pack(side="left")
        search = ttk.Entry(bar, textvariable=self.query, width=18)
        search.pack(side="left", padx=(6, 10))
        self.search_entry = search
        self.query.trace_add("write", lambda *a: self.refresh())
        ttk.Checkbutton(bar, text="Show empty slots", variable=self.show_empty,
                        command=self.refresh).pack(side="left", padx=(0, 14))
        a = self._actions
        for text, cmd in (
            ("Insert slot", lambda: self._first(a.insert)),
            ("Delete", lambda: self._do(a.delete)),
            ("Clear", lambda: self._do(a.clear)),
            ("Move up", lambda: self._do(lambda s: a.move(s, -1))),
            ("Move down", lambda: self._do(lambda s: a.move(s, 1))),
            ("Sort by frequency", lambda: self._do_or_all(lambda s: a.sort(s, "frequency"))),
        ):
            ttk.Button(bar, text=text, style="Tool.TButton", command=cmd).pack(side="left", padx=2)
        ttk.Button(bar, text="GMRS / weather…", style="Tool.TButton",
                   command=lambda: self._first(a.template, default=1)).pack(side="right")

    def _move_key(self, step: int) -> Callable[["tk.Event[ttk.Treeview]"], str]:
        def handler(event: "tk.Event[ttk.Treeview]") -> str:
            self._do(lambda s: self._actions.move(s, step))
            return "break"
        return handler

    def recolor(self, pal: Palette) -> None:
        """Set the row colors for a Palette.

        Args:
            pal: Colors.
        """
        self.tree.tag_configure("empty", foreground=pal.muted)
        self.tree.tag_configure("error", foreground=pal.danger)
        self.tree.tag_configure("warning", foreground=pal.warn)
        self.tree.tag_configure("ok", foreground=pal.text)
        self.tree.tag_configure("zebra", background=pal.zebra)
        self.tree.tag_configure("plain", background=pal.surface)
        digit = tkfont.nametofont("TkDefaultFont").measure("0")
        for key, _title, chars in fields.COLUMNS:
            self.tree.column(key, width=chars * digit + digit * 2, minwidth=max(3, chars // 2) * digit)

    def selection(self) -> tuple[int, ...]:
        """Return the selected slot numbers, ascending."""
        return tuple(sorted(int(i) for i in self.tree.selection()))

    def select(self, slots: Sequence[int]) -> None:
        """Select slots and scroll to the first.

        Args:
            slots: Slot numbers.
        """
        ids = [str(s) for s in slots if self.tree.exists(str(s))]
        self.tree.selection_set(ids)
        if ids:
            self.tree.see(ids[0])
            self.tree.focus(ids[0])

    def _do(self, fn: Callable[[Sequence[int]], None]) -> None:
        chosen = self.selection()
        if not chosen:
            self._actions.status("Select one or more channels first.")
            return
        fn(chosen)

    def _do_or_all(self, fn: Callable[[Sequence[int]], None]) -> None:
        chosen = self.selection()
        fn(chosen if len(chosen) > 1 else tuple(range(len(self._slots))))

    def _first(self, fn: Callable[[int], None], default: Optional[int] = None) -> None:
        chosen = self.selection()
        if chosen:
            fn(chosen[0])
        elif default is not None:
            fn(default)
        else:
            self._actions.status("Select a channel first.")

    def show(self, slots: Sequence[Slot], issues: Sequence[Issue]) -> None:
        """Draw the table for new data, keeping the selection.

        Args:
            slots: All 128 slots.
            issues: All Checks.
        """
        self._slots = tuple(slots)
        grouped: dict[int, list[Issue]] = {}
        for issue in issues:
            grouped.setdefault(issue.slot, []).append(issue)
        self._issues = {k: tuple(v) for k, v in grouped.items()}
        self.refresh()

    def refresh(self) -> None:
        """Redraw rows from the last data, applying the search and empty-slot filter."""
        keep = self.selection()
        query = self.query.get()
        show_empty = self.show_empty.get() and not query.strip()
        self.tree.delete(*self.tree.get_children())
        shown = 0
        for index, slot in enumerate(self._slots):
            if slot is None and not show_empty:
                continue
            if not fields.matches(index, slot, query):
                continue
            issues = self._issues.get(index, ())
            tags = (fields.slot_tag(slot, issues), "zebra" if shown % 2 else "plain")
            self.tree.insert("", "end", iid=str(index), values=fields.slot_values(index, slot, issues),
                             tags=tags)
            shown += 1
        self.select(keep)
        self._selection_changed()

    def _selection_changed(self) -> None:
        chosen = self.selection()
        shown = (chosen, tuple(self._slots[i] for i in chosen))
        if shown == self._shown:
            return  # Redraws re-select the same rows; keep any edits not applied yet.
        self._shown = shown
        if len(chosen) == 1:
            index = chosen[0]
            near = next((s for s in reversed(self._slots[:index]) if isinstance(s, Channel)), None)
            self.editor.show(index, self._slots[index], near, self._issues.get(index, ()))
        elif chosen:
            self.editor.show_many(chosen)
        else:
            self.editor.show_none()

    def _context_menu(self, event: "tk.Event[ttk.Treeview]") -> None:
        row = self.tree.identify_row(event.y)
        if row and row not in self.tree.selection():
            self.tree.selection_set([row])
        chosen = self.selection()
        if not chosen:
            return
        a = self._actions
        menu = tk.Menu(self, tearoff=False)
        menu.add_command(label="Copy", accelerator="Ctrl+C", command=lambda: a.copy(chosen))
        menu.add_command(label="Paste here", accelerator="Ctrl+V", command=lambda: a.paste(chosen[0]))
        menu.add_separator()
        menu.add_command(label="Insert empty slot above", command=lambda: a.insert(chosen[0]))
        menu.add_command(label="Delete (close the gap)", command=lambda: a.delete(chosen))
        menu.add_command(label="Clear", accelerator="Del", command=lambda: a.clear(chosen))
        menu.add_command(label="Move up", accelerator="Ctrl+↑", command=lambda: a.move(chosen, -1))
        menu.add_command(label="Move down", accelerator="Ctrl+↓", command=lambda: a.move(chosen, 1))
        menu.add_separator()
        for title, field, options in (
            ("Power", "power", (("High", "HIGH"), ("Mid", "MID"), ("Low", "LOW"))),
            ("Bandwidth", "wide", (("Wide", True), ("Narrow", False))),
            ("Scan", "scan", (("Include", True), ("Skip", False))),
            ("Busy lockout", "bcl", (("On", True), ("Off", False))),
            ("Transmit", "tx", (("Off (receive only)", False),)),
        ):
            sub = tk.Menu(menu, tearoff=False)
            for text, value in options:
                sub.add_command(label=text, command=_bulk_command(a, chosen, field, value))
            menu.add_cascade(label=title, menu=sub)
        menu.add_separator()
        if len(chosen) > 1:
            menu.add_command(label="Sort selected by frequency", command=lambda: a.sort(chosen, "frequency"))
            menu.add_command(label="Sort selected by name", command=lambda: a.sort(chosen, "name"))
        menu.add_command(label="Add GMRS / weather channels here…", command=lambda: a.template(chosen[0]))
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()



def _anchor(key: str) -> Literal["e", "center", "w"]:
    if key in ("slot", "rx", "tx"):
        return "e"
    return "center" if key in ("scan", "bcl") else "w"


def _bulk_command(actions: Actions, chosen: Sequence[int], field: str,
                  value: object) -> Callable[[], None]:
    return lambda: actions.bulk(chosen, field, value)


class _Tip:
    """A small tooltip that shows after the pointer rests on a widget."""

    def __init__(self, widget: tk.Widget, text: str) -> None:
        """Attach to a widget.

        Args:
            widget: The widget.
            text: The tip.
        """
        self._widget = widget
        self._text = text
        self._win: Optional[tk.Toplevel] = None
        self._job: Optional[str] = None
        widget.bind("<Enter>", lambda e: self._schedule(), add="+")
        widget.bind("<Leave>", lambda e: self._hide(), add="+")

    def _schedule(self) -> None:
        self._job = self._widget.after(600, self._show)

    def _show(self) -> None:
        if self._win is not None:
            return
        x = self._widget.winfo_rootx() + 12
        y = self._widget.winfo_rooty() + self._widget.winfo_height() + 4
        self._win = tk.Toplevel(self._widget)
        self._win.wm_overrideredirect(True)
        self._win.geometry(f"+{x}+{y}")
        ttk.Label(self._win, text=self._text, style="Pill.TLabel", wraplength=320).pack()

    def _hide(self) -> None:
        if self._job is not None:
            self._widget.after_cancel(self._job)
            self._job = None
        if self._win is not None:
            self._win.destroy()
            self._win = None
