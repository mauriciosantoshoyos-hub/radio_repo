"""The main window: header, tabs, menus, status bar, and the radio jobs.

`App` is the stateful shell. It holds the current Document and Preferences,
asks pure functions what to do, and applies the result to the widgets.
See spec: Architecture.
"""

from __future__ import annotations

import logging
import platform
import queue
import shutil
import subprocess
import sys
import threading
import time
import tkinter as tk
import webbrowser
import zipfile
from dataclasses import replace
from datetime import datetime
from importlib import resources
from pathlib import Path
from tkinter import filedialog, ttk
from typing import Callable, Optional, Sequence, Union

from .. import document as docs
from .. import edits, rules, tutorial
from ..bandplan import template_channels
from ..channel import Channel
from ..csvio import export_csv, import_csv
from ..document import Document, Origin
from ..fake_radio import FakeRadio, demo_radio
from ..image import APP_VERSION, Image, blank_image, image_file_bytes, parse_image_file
from ..logs import JsonFileHandler, log_event
from ..protocol import (Job, Progress, ReadResult, WriteMode, WriteResult, read_radio,
                        write_radio)
from ..result import Err, Result
from ..serialport import UNPLUGGED, PortInfo, SerialPort, list_ports, means_unplugged, open_port
from ..settings import SPECS, Spec
from ..storage import (BackupInfo, Paths, Prefs, change_font, list_backups, save_backup,
                       save_prefs, stamped_name, write_atomic)
from ..validate import check_all
from . import dialogs, fields
from .backups_tab import BackupActions, BackupsTab
from .channels import Actions, ChannelsTab
from .lesson_view import LessonView
from .settings_tab import SettingsTab
from .theme import apply_theme, palette

DEMO = "demo"
DEMO_LABEL = "Demo radio (no cable)"
FILE_TYPES = [("Radio images", "*.img"), ("All files", "*")]
CSV_TYPES = [("CSV files", "*.csv"), ("All files", "*")]
JobResult = Union[ReadResult, WriteResult, Err]


def load_demo_memory() -> bytes:
    """Return the memory the Demo Radio starts with (the recorded UV-9G image)."""
    data = resources.files("uv9g").joinpath("data/demo.img").read_bytes()
    image = parse_image_file(data)
    return blank_image().memory if isinstance(image, Err) else image.memory


class App:
    """The running program's window and state."""

    def __init__(self, root: tk.Tk, paths: Paths, prefs: Prefs, logger: logging.Logger,
                 log_handler: JsonFileHandler, scale: float, demo: bool) -> None:
        """Build the window.

        Args:
            root: The Tk root.
            paths: The app's folders.
            prefs: Preferences from last time.
            logger: The app logger.
            log_handler: The log file handler, for the halted state.
            scale: DPI scale relative to 96 DPI.
            demo: Start with the Demo Radio chosen.
        """
        self.root = root
        self.paths = paths
        self.prefs = replace(prefs, port=DEMO) if demo else prefs
        self.log = logger
        self.log_handler = log_handler
        self.scale = scale
        self.doc: Document = docs.new_document(blank_image(), Origin.NEW)
        self.demo_radio: FakeRadio = demo_radio(load_demo_memory())
        self.ports: tuple[PortInfo, ...] = ()
        self.busy = False
        self.halted = False
        self._halt_seen = False
        self._clipboard: str = ""
        self._jobs: "queue.Queue[tuple[str, object]]" = queue.Queue()
        self._cancel = threading.Event()
        self.verify = tk.BooleanVar(value=self.prefs.verify_after_write)
        self.port_choice = tk.StringVar()
        self.status_text = tk.StringVar(value="Ready. Read the radio, open an image, or start a new one.")
        root.title("UV-9G Programmer")
        root.minsize(int(1100 * scale), int(640 * scale))
        if self.prefs.geometry:
            root.geometry(self.prefs.geometry)
        else:
            root.geometry(f"{int(1360 * scale)}x{int(820 * scale)}")
        root.iconphoto(True, _icon(root))
        apply_theme(root, palette(self.prefs.theme), self.prefs.font_pt)
        self._build()
        self._menus()
        self._keys()
        self.refresh_ports()
        self.render()
        self.refresh_backups()
        root.protocol("WM_DELETE_WINDOW", self.quit)
        root.after(500, self._watch_halt)
        if not self.prefs.tutorial_offered:
            root.after(700, self._offer_tutorial)

    # ----- layout ---------------------------------------------------------

    def _build(self) -> None:
        root = self.root
        root.columnconfigure(0, weight=1)
        root.rowconfigure(2, weight=1)
        header = ttk.Frame(root, style="Bar.TFrame", padding=(16, 10))
        header.grid(row=0, column=0, sticky="ew")
        header.columnconfigure(1, weight=1)
        title_box = ttk.Frame(header, style="Bar.TFrame")
        title_box.grid(row=0, column=0, sticky="w")
        ttk.Label(title_box, text="UV-9G Programmer", style="Title.TLabel").pack(anchor="w")
        self.file_label = ttk.Label(title_box, text="", style="BarMuted.TLabel")
        self.file_label.pack(anchor="w")
        radio = ttk.Frame(header, style="Bar.TFrame")
        radio.grid(row=0, column=2, sticky="e")
        ttk.Label(radio, text="Port", style="Bar.TLabel").pack(side="left")
        self.port_box = ttk.Combobox(radio, textvariable=self.port_choice, state="readonly", width=34)
        self.port_box.pack(side="left", padx=(6, 4))
        self.port_box.bind("<<ComboboxSelected>>", lambda e: self._port_picked())
        ttk.Button(radio, text="Refresh", style="Tool.TButton", command=self.refresh_ports).pack(side="left")
        self.read_btn = ttk.Button(radio, text="Read from radio", style="Accent.TButton",
                                   command=self.read_from_radio)
        self.read_btn.pack(side="left", padx=(14, 6))
        self.write_btn = ttk.Button(radio, text="Write to radio", style="Danger.TButton",
                                    command=self.write_to_radio)
        self.write_btn.pack(side="left")
        self._view_buttons(header)
        self.halt_bar = ttk.Frame(root, style="Halt.TFrame", padding=(16, 6))
        self.halt_label = ttk.Label(self.halt_bar, style="Halt.TLabel",
                                    text=f"Logs are full. Please troubleshoot. ({self.paths.state})")
        self.halt_label.pack(side="left")
        ttk.Button(self.halt_bar, text="Retry", command=self._retry_logs).pack(side="right")
        ttk.Button(self.halt_bar, text="Open folder",
                   command=lambda: _open_folder(self.paths.state)).pack(side="right", padx=6)
        self.tabs = ttk.Notebook(root)
        self.tabs.grid(row=2, column=0, sticky="nsew", padx=8, pady=(6, 0))
        pal = palette(self.prefs.theme)
        self.channels = ChannelsTab(self.tabs, self._channel_actions(), pal)
        self.channels.show_empty.set(self.prefs.show_empty)
        self.settings = SettingsTab(self.tabs, self.change_setting)
        self.settings.recolor(pal.surface, pal.text, pal.select)
        self.backups = BackupsTab(self.tabs, BackupActions(
            open=self.open_backup, restore=self.restore_backup,
            open_folder=lambda: _open_folder(self.paths.backups), refresh=self.refresh_backups),
            str(self.paths.backups))
        self.learn = LessonView(self.tabs, tutorial.LESSONS, tutorial.SECTIONS, self.run_lesson_action,
                                self.open_url, pal)
        self.rules = LessonView(self.tabs, rules.PAGES, ("GMRS Rules",), self.run_lesson_action,
                                self.open_url, pal)
        self.tabs.add(self.channels, text="Channels")
        self.tabs.add(self.settings, text="Settings")
        self.tabs.add(self.backups, text="Backups")
        self.tabs.add(self.learn, text="Learn")
        self.tabs.add(self.rules, text="GMRS Rules")
        status = ttk.Frame(root, style="Bar.TFrame", padding=(16, 5))
        status.grid(row=3, column=0, sticky="ew")
        ttk.Label(status, textvariable=self.status_text, style="Bar.TLabel").pack(side="left")
        self.checks_btn = ttk.Button(status, text="", style="Tool.TButton", command=self.show_checks)
        self.checks_btn.pack(side="right")
        self.radio_info = ttk.Label(status, text="", style="BarMuted.TLabel")
        self.radio_info.pack(side="right", padx=12)
        self._update_theme_button()

    def _view_buttons(self, header: ttk.Frame) -> None:
        # One click each, always on screen (M asked for no menu in the way): text size
        # and an explicit Light / Dark choice, under the radio controls.
        view = ttk.Frame(header, style="Bar.TFrame")
        view.grid(row=1, column=2, sticky="e", pady=(8, 0))
        ttk.Label(view, text="Text size", style="Bar.TLabel").pack(side="left", padx=(0, 6))
        ttk.Button(view, text="A−", style="Seg.TButton",
                   command=self._font_command(-1)).pack(side="left")
        self.size_label = ttk.Label(view, text="", style="Bar.TLabel", width=6, anchor="center")
        self.size_label.pack(side="left")
        ttk.Button(view, text="A+", style="Seg.TButton",
                   command=self._font_command(1)).pack(side="left")
        ttk.Button(view, text="Reset", style="Seg.TButton",
                   command=self._font_command(0)).pack(side="left", padx=(6, 0))
        ttk.Label(view, text="Theme", style="Bar.TLabel").pack(side="left", padx=(24, 6))
        self.light_btn = ttk.Button(view, text="☀ Light", style="Seg.TButton",
                                    command=lambda: self.set_theme("light"))
        self.light_btn.pack(side="left")
        self.dark_btn = ttk.Button(view, text="☾ Dark", style="Seg.TButton",
                                   command=lambda: self.set_theme("dark"))
        self.dark_btn.pack(side="left", padx=(4, 0))

    def _font_command(self, step: int) -> Callable[[], None]:
        return lambda: self.font_step(step)

    def _channel_actions(self) -> Actions:
        return Actions(
            set_slots=self.set_slots, move=self.move_slots, insert=self.insert_slot,
            delete=self.delete_slots, clear=self.clear_slots, sort=self.sort_slots,
            copy=self.copy_slots, paste=self.paste_at, template=self.add_template,
            bulk=self.bulk_change, status=self.status,
        )

    def _menus(self) -> None:
        bar = tk.Menu(self.root)
        file = tk.Menu(bar, tearoff=False)
        file.add_command(label="New", accelerator="Ctrl+N", command=self.new_file)
        file.add_command(label="Open image…", accelerator="Ctrl+O", command=self.open_file)
        file.add_command(label="Save", accelerator="Ctrl+S", command=self.save)
        file.add_command(label="Save as…", accelerator="Ctrl+Shift+S", command=self.save_as)
        file.add_separator()
        file.add_command(label="Import channels from CSV…", command=self.import_csv_file)
        file.add_command(label="Export channels to CSV…", command=self.export_csv_file)
        file.add_separator()
        file.add_command(label="Quit", accelerator="Ctrl+Q", command=self.quit)
        bar.add_cascade(label="File", menu=file)
        edit = tk.Menu(bar, tearoff=False, postcommand=lambda: self._undo_labels(edit))
        edit.add_command(label="Undo", accelerator="Ctrl+Z", command=self.undo)
        edit.add_command(label="Redo", accelerator="Ctrl+Y", command=self.redo)
        edit.add_separator()
        edit.add_command(label="Copy channels", accelerator="Ctrl+C",
                         command=lambda: self.copy_slots(self.channels.selection()))
        edit.add_command(label="Paste channels", accelerator="Ctrl+V", command=self._paste_selected)
        edit.add_command(label="Select all channels", accelerator="Ctrl+A", command=self._select_all)
        edit.add_separator()
        edit.add_command(label="Add GMRS / weather channels…",
                         command=lambda: self.add_template(1))
        edit.add_command(label="Find", accelerator="Ctrl+F", command=self._focus_search)
        bar.add_cascade(label="Edit", menu=edit)
        self.edit_menu = edit
        radio = tk.Menu(bar, tearoff=False)
        radio.add_command(label="Read from radio", accelerator="Ctrl+R", command=self.read_from_radio)
        radio.add_command(label="Write to radio…", accelerator="Ctrl+W", command=self.write_to_radio)
        radio.add_checkbutton(label="Check the radio after writing", variable=self.verify,
                              command=self._verify_changed)
        radio.add_separator()
        radio.add_command(label="Refresh ports", command=self.refresh_ports)
        radio.add_command(label="Show cable steps before each transfer", command=self._steps_on)
        bar.add_cascade(label="Radio", menu=radio)
        view = tk.Menu(bar, tearoff=False)
        view.add_command(label="Light theme", command=lambda: self.set_theme("light"))
        view.add_command(label="Dark theme", command=lambda: self.set_theme("dark"))
        view.add_separator()
        view.add_command(label="Larger text", accelerator="Ctrl++", command=lambda: self.font_step(1))
        view.add_command(label="Smaller text", accelerator="Ctrl+−", command=lambda: self.font_step(-1))
        view.add_command(label="Reset text size", accelerator="Ctrl+0", command=lambda: self.font_step(0))
        view.add_separator()
        view.add_command(label="Show all checks…", command=self.show_checks)
        bar.add_cascade(label="View", menu=view)
        help_menu = tk.Menu(bar, tearoff=False)
        help_menu.add_command(label="Tutorial", accelerator="F1", command=self.open_tutorial)
        help_menu.add_command(label="How channels work (overview)",
                              command=lambda: self.open_lesson("overview"))
        help_menu.add_command(label="GMRS rules", command=lambda: self._show_tab(self.rules))
        help_menu.add_command(label="How to connect the radio", command=self._show_steps)
        help_menu.add_command(label="Open the log folder", command=lambda: _open_folder(self.paths.state))
        help_menu.add_command(label="Save diagnostics…", command=self.save_diagnostics)
        help_menu.add_separator()
        help_menu.add_command(label="About", command=self.about)
        bar.add_cascade(label="Help", menu=help_menu)
        self.root.configure(menu=bar)
        self.menubar = bar

    def _keys(self) -> None:
        r = self.root

        def bind(seq: str, fn: Callable[[], object], in_entries: bool = True) -> None:
            def handler(event: "tk.Event[tk.Misc]") -> Optional[str]:
                if not in_entries and isinstance(event.widget, (tk.Entry, ttk.Entry, ttk.Spinbox)):
                    return None
                fn()
                return "break"
            r.bind_all(seq, handler)

        bind("<Control-n>", self.new_file)
        bind("<Control-o>", self.open_file)
        bind("<Control-s>", self.save)
        bind("<Control-S>", self.save_as)
        bind("<Control-q>", self.quit)
        bind("<Control-r>", self.read_from_radio)
        bind("<Control-w>", self.write_to_radio)
        bind("<Control-z>", self.undo, in_entries=False)
        bind("<Control-y>", self.redo, in_entries=False)
        bind("<Control-Z>", self.redo, in_entries=False)
        bind("<Control-c>", lambda: self.copy_slots(self.channels.selection()), in_entries=False)
        bind("<Control-v>", self._paste_selected, in_entries=False)
        bind("<Control-a>", self._select_all, in_entries=False)
        bind("<Control-f>", self._focus_search)
        bind("<Control-plus>", lambda: self.font_step(1))
        bind("<Control-equal>", lambda: self.font_step(1))
        bind("<Control-minus>", lambda: self.font_step(-1))
        bind("<Control-0>", lambda: self.font_step(0))
        bind("<F1>", self.open_tutorial)

    # ----- drawing --------------------------------------------------------

    def render(self) -> None:
        """Redraw everything from the current Document."""
        doc = self.doc
        slots = docs.slots_of(doc.image)
        issues = check_all(slots, doc.image.memory)
        self.channels.show(slots, issues)
        self.settings.show(doc.image.memory)
        name = Path(doc.path).name if doc.path else {
            Origin.NEW: "New image (not saved)", Origin.RADIO: "Read from radio (not saved to a file)",
            Origin.FILE: "Image"}[doc.origin]
        dot = "  •  unsaved changes" if doc.dirty else ""
        self.file_label.configure(text=f"{name}{dot}")
        self.root.title(f"{'• ' if doc.dirty else ''}{name} — UV-9G Programmer")
        used = sum(1 for s in slots if s is not None)
        errors = sum(1 for i in issues if i.severity.value == "error")
        warns = sum(1 for i in issues if i.severity.value == "warning")
        self.checks_btn.configure(
            text=f"Checks: {errors} errors, {warns} warnings" if errors or warns else "Checks: all good")
        fw = self._firmware(doc.image)
        self.radio_info.configure(text=f"{used} of 128 channels used{fw}")
        self._update_buttons()

    def _firmware(self, image: Image) -> str:
        from ..settings import SPEC_BY_KEY, read_setting
        line = read_setting(image.memory, SPEC_BY_KEY["six_power_on_1"])
        return f"  ·  radio {line}" if isinstance(line, str) and line.strip("? ") else ""

    def _update_buttons(self) -> None:
        idle = not self.busy and not self.halted
        for btn in (self.read_btn, self.write_btn):
            btn.state(["!disabled"] if idle else ["disabled"])

    def status(self, text: str) -> None:
        """Show a line in the status bar.

        Args:
            text: The words.
        """
        self.status_text.set(text)

    def _undo_labels(self, menu: tk.Menu) -> None:
        u = self.doc.undo[-1].label if self.doc.undo else ""
        r = self.doc.redo[-1].label if self.doc.redo else ""
        menu.entryconfigure(0, label=f"Undo {u}".strip(), state="normal" if u else "disabled")
        menu.entryconfigure(1, label=f"Redo {r}".strip(), state="normal" if r else "disabled")

    # ----- editing --------------------------------------------------------

    def _commit(self, image: Image, label: str) -> None:
        self.doc = docs.commit(self.doc, image, label)
        self.render()

    def set_slots(self, changes: Sequence[tuple[int, Optional[Channel]]], label: str) -> bool:
        """Store channels; returns False and tells the user when one can't be stored.

        Args:
            changes: (slot, Channel or None) pairs.
            label: Undo label.
        """
        image = docs.set_slots(self.doc.image, changes)
        if isinstance(image, Err):
            self.status(image.detail)
            return False
        self._commit(image, label)
        self.status(f"{label}.")
        return True

    def _permute(self, order: Sequence[int], label: str, select: Sequence[int]) -> None:
        self._commit(docs.permute_slots(self.doc.image, order), label)
        self.channels.select(select)
        self.status(f"{label}.")

    def move_slots(self, selected: Sequence[int], step: int) -> None:
        """Move channels up or down one slot.

        Args:
            selected: Slot numbers.
            step: -1 for up, +1 for down.
        """
        order = docs.move_order(selected, step)
        if order is None:
            self.status("Already at the edge.")
            return
        self._permute(order, f"Move {len(selected)} channel{'s' if len(selected) > 1 else ''}",
                      [s + step for s in selected])

    def insert_slot(self, at: int) -> None:
        """Open an empty slot, pushing the channels below down by one.

        Args:
            at: Slot to empty.
        """
        if docs.slots_of(self.doc.image)[-1] is not None:
            self.status("Channel 127 is in use, so nothing can move down. Clear it first.")
            return
        self._permute(docs.insert_order(at, 1), f"Insert slot at {at}", [at])

    def delete_slots(self, selected: Sequence[int]) -> None:
        """Remove channels and move the ones below up.

        Args:
            selected: Slot numbers.
        """
        self._permute(docs.delete_order(selected), f"Delete {len(selected)} slot{'s' if len(selected) > 1 else ''}",
                      [min(selected)])

    def clear_slots(self, selected: Sequence[int]) -> None:
        """Empty slots in place.

        Args:
            selected: Slot numbers.
        """
        plan = edits.clear_plan(selected)
        self.set_slots(plan.changes, f"Clear {len(plan.changes)} slot{'s' if len(plan.changes) > 1 else ''}")

    def sort_slots(self, selected: Sequence[int], by: str) -> None:
        """Sort channels among the given slots.

        Args:
            selected: Slot numbers taking part.
            by: ``frequency`` or ``name``.
        """
        key = docs.by_frequency if by == "frequency" else docs.by_name
        order = docs.sort_order(docs.slots_of(self.doc.image), selected, key)
        self._permute(order, f"Sort by {by}", list(selected)[:1])

    def bulk_change(self, selected: Sequence[int], field: str, value: object) -> None:
        """Change one field on many channels.

        Args:
            selected: Slot numbers.
            field: Which field (see `fields.bulk_change`).
            value: New value.
        """
        plan = edits.bulk_plan(docs.slots_of(self.doc.image), selected,
                               lambda ch: fields.bulk_change(ch, field, value))
        if plan.changes:
            self.set_slots(plan.changes, f"Change {len(plan.changes)} channels")

    def copy_slots(self, selected: Sequence[int]) -> None:
        """Copy channels to the clipboard as CSV.

        Args:
            selected: Slot numbers.
        """
        slots = docs.slots_of(self.doc.image)
        rows = [(i, s) for i in selected if isinstance((s := slots[i]), Channel)]
        if not rows:
            self.status("Select one or more channels to copy.")
            return
        text = export_csv(rows)
        self._clipboard = text
        self.root.clipboard_clear()
        self.root.clipboard_append(text)
        self.status(f"Copied {len(rows)} channel{'s' if len(rows) > 1 else ''}. Paste here or in a spreadsheet.")

    def _paste_selected(self) -> None:
        chosen = self.channels.selection()
        self.paste_at(chosen[0] if chosen else 0)

    def paste_at(self, start: int) -> None:
        """Paste channels from the clipboard, the first one at ``start``.

        Args:
            start: First slot.
        """
        try:
            text = self.root.clipboard_get()
        except tk.TclError:
            text = self._clipboard
        parsed = import_csv(text)
        if isinstance(parsed, Err) or not parsed.rows:
            self.status("The clipboard holds no channels.")
            return
        plan = edits.place_rows(docs.slots_of(self.doc.image), parsed.rows, start)
        if plan.replaced and not dialogs.ask(
                self.root, f"Replace {plan.replaced} channels?",
                "Pasting lands on channels that are in use.", "Replace"):
            return
        if self.set_slots(plan.changes, f"Paste {len(plan.changes)} channels"):
            self.channels.select([i for i, _ in plan.changes])
            if plan.dropped:
                self.status(f"Pasted {len(plan.changes)}; {plan.dropped} didn't fit past channel 127.")

    def add_template(self, start: int) -> None:
        """Ask for and add Channel Template channels.

        Args:
            start: Suggested first slot.
        """
        picked = dialogs.template_dialog(self.root, start)
        if picked is None:
            return
        choice, at = picked
        plan = edits.place_sequence(docs.slots_of(self.doc.image), template_channels(choice), at)
        if not plan.changes:
            return
        if plan.replaced and not dialogs.ask(
                self.root, f"Replace {plan.replaced} channels?",
                f"Channels {at} to {at + len(plan.changes) - 1} will be overwritten.", "Replace"):
            return
        if self.set_slots(plan.changes, f"Add {len(plan.changes)} template channels"):
            self.channels.select([i for i, _ in plan.changes])
            if plan.dropped:
                self.status(f"Added {len(plan.changes)}; {plan.dropped} didn't fit past channel 127.")

    def change_setting(self, spec: Spec, text: str) -> Result[None]:
        """Change one setting from its field text.

        Args:
            spec: Which setting.
            text: The field's text.
        """
        value = fields.setting_from_text(spec, text)
        if isinstance(value, Err):
            return value
        image = docs.apply_setting(self.doc.image, spec, value)
        if isinstance(image, Err):
            return image
        self._commit(image, f"Change {spec.label}")
        return None

    def undo(self) -> None:
        """Undo the last edit."""
        if self.doc.undo:
            label = self.doc.undo[-1].label
            self.doc = docs.undo(self.doc)
            self.render()
            self.status(f"Undid: {label}.")

    def redo(self) -> None:
        """Redo the last undone edit."""
        if self.doc.redo:
            label = self.doc.redo[-1].label
            self.doc = docs.redo(self.doc)
            self.render()
            self.status(f"Redid: {label}.")

    def _select_all(self) -> None:
        self.channels.select([int(i) for i in self.channels.tree.get_children()])

    def _show_tab(self, tab: ttk.Frame) -> None:
        self.tabs.select(tab)  # type: ignore[no-untyped-call]  # typeshed leaves Notebook.select untyped

    def _focus_search(self) -> None:
        self._show_tab(self.channels)
        self.channels.search_entry.focus_set()

    def show_checks(self) -> None:
        """List every Check."""
        issues = check_all(docs.slots_of(self.doc.image), self.doc.image.memory)
        lines = [f"Channel {i.slot} · {i.severity.value}: {i.text}" for i in issues]
        dialogs.list_dialog(self.root, f"{len(lines)} checks", lines)

    # ----- files ----------------------------------------------------------

    def _keep_or_discard(self, what: str) -> bool:
        """Return True when it's fine to replace the Document."""
        if self.channels.editor.has_pending():
            self.channels.editor.apply()
        if not self.doc.dirty:
            return True
        choice = dialogs.ask_save(self.root, what)
        if choice is None:
            return False
        return self.save() if choice else True

    def new_file(self) -> None:
        """Start a new, empty Image."""
        if self._keep_or_discard("Starting a new image"):
            self.doc = docs.new_document(blank_image(), Origin.NEW)
            self.render()
            self.status("New image. Add channels, then save or write it to the radio.")

    def open_file(self) -> None:
        """Ask for an Image File and open it."""
        if not self._keep_or_discard("Opening a file"):
            return
        path = filedialog.askopenfilename(parent=self.root, title="Open radio image",
                                          filetypes=FILE_TYPES, initialdir=self._dir())
        if path:
            self.open_path(path)

    def open_path(self, path: str) -> bool:
        """Open an Image File.

        Args:
            path: The file.

        Returns:
            True when it opened.
        """
        try:
            data = Path(path).read_bytes()
        except OSError as exc:
            self._fail("Couldn't open the file", Err("open_failed", f"{Path(path).name}: {exc.strerror}."), "file.open_failed")
            return False
        image = parse_image_file(data)
        if isinstance(image, Err):
            self._fail("Couldn't open the file", image, "file.open_failed")
            return False
        self.doc = docs.new_document(image, Origin.FILE, path)
        self._remember_dir(path)
        self.render()
        self.status(f"Opened {Path(path).name}.")
        return True

    def save(self) -> bool:
        """Save to the current file, or ask for one. Returns True when saved."""
        if self.doc.path is None:
            return self.save_as()
        return self._save_to(self.doc.path)

    def save_as(self) -> bool:
        """Ask for a file name and save. Returns True when saved."""
        default = stamped_name(datetime.now(), "uv9g.img", [])
        path = filedialog.asksaveasfilename(parent=self.root, title="Save radio image",
                                            defaultextension=".img", filetypes=FILE_TYPES,
                                            initialdir=self._save_dir(), initialfile=default)
        if not (isinstance(path, str) and path and self._save_to(path)):
            return False
        self._remember_save_dir(path)
        return True

    def _save_to(self, path: str) -> bool:
        if self.channels.editor.has_pending():
            self.channels.editor.apply()
        result = write_atomic(Path(path), image_file_bytes(self.doc.image))
        if isinstance(result, Err):
            self._fail("Couldn't save", result, "file.save_failed")
            return False
        self.doc = docs.mark_saved(self.doc, path)
        self._remember_dir(path)
        self.render()
        self.status(f"Saved {Path(path).name}. CHIRP can open this file too.")
        return True

    def import_csv_file(self) -> None:
        """Ask for a CSV and import its channels into their slots."""
        path = filedialog.askopenfilename(parent=self.root, title="Import channels",
                                          filetypes=CSV_TYPES, initialdir=self._dir())
        if not path:
            return
        try:
            text = Path(path).read_text(encoding="utf-8-sig")
        except (OSError, UnicodeDecodeError) as exc:
            self._fail("Couldn't read the CSV", Err("open_failed", str(exc)), "file.open_failed")
            return
        parsed = import_csv(text)
        if isinstance(parsed, Err):
            self._fail("Couldn't import", parsed, "file.open_failed")
            return
        plan = edits.place_rows(docs.slots_of(self.doc.image), parsed.rows, None)
        if plan.replaced and not dialogs.ask(
                self.root, f"Replace {plan.replaced} channels?",
                "The CSV puts channels on slots that are in use.", "Import"):
            return
        if plan.changes:
            self.set_slots(plan.changes, f"Import {len(plan.changes)} channels")
        if parsed.problems:
            dialogs.list_dialog(self.root, f"{len(parsed.problems)} rows were skipped", parsed.problems)
        self.status(f"Imported {len(plan.changes)} channels from {Path(path).name}.")

    def export_csv_file(self) -> None:
        """Ask for a file and export all channels as CSV."""
        slots = docs.slots_of(self.doc.image)
        rows = [(i, s) for i, s in enumerate(slots) if isinstance(s, Channel)]
        default = stamped_name(datetime.now(), "uv9g-channels.csv", [])
        path = filedialog.asksaveasfilename(parent=self.root, title="Export channels",
                                            defaultextension=".csv", filetypes=CSV_TYPES,
                                            initialdir=self._save_dir(), initialfile=default)
        if not path:
            return
        result = write_atomic(Path(path), export_csv(rows).encode("utf-8"))
        if isinstance(result, Err):
            self._fail("Couldn't export", result, "file.save_failed")
        else:
            self._remember_save_dir(path)
            self.status(f"Exported {len(rows)} channels to {Path(path).name}.")

    def _dir(self) -> str:
        return self.prefs.last_dir if self.prefs.last_dir and Path(self.prefs.last_dir).is_dir() else str(Path.home())

    def _remember_dir(self, path: str) -> None:
        self.prefs = replace(self.prefs, last_dir=str(Path(path).parent))
        self._save_prefs()

    def _save_dir(self) -> str:
        # Saves and exports start in the folder last saved to, else the app's exports
        # folder (ignored by git in a checkout), made on first use.
        if self.prefs.export_dir and Path(self.prefs.export_dir).is_dir():
            return self.prefs.export_dir
        try:
            self.paths.exports.mkdir(parents=True, exist_ok=True)
        except OSError:
            return str(Path.home())
        return str(self.paths.exports)

    def _remember_save_dir(self, path: str) -> None:
        self.prefs = replace(self.prefs, export_dir=str(Path(path).parent))
        self._save_prefs()

    # ----- backups --------------------------------------------------------

    def refresh_backups(self) -> None:
        """Reload the Backups list."""
        self.backups.show(list_backups(self.paths))

    def _load_backup(self, info: BackupInfo) -> Optional[Image]:
        try:
            image = parse_image_file(Path(info.path).read_bytes())
        except OSError as exc:
            image = Err("open_failed", f"{info.name}: {exc.strerror}.")
        if isinstance(image, Err):
            self._fail("Couldn't open the backup", image, "file.open_failed")
            return None
        return image

    def open_backup(self, info: BackupInfo) -> None:
        """Load a Backup into the editor.

        Args:
            info: The Backup.
        """
        if not self._keep_or_discard("Opening a backup"):
            return
        image = self._load_backup(info)
        if image is not None:
            self.doc = docs.new_document(image, Origin.FILE, None)
            self.render()
            self._show_tab(self.channels)
            self.status(f"Opened backup {info.name}. Save as to keep a copy elsewhere.")

    def restore_backup(self, info: BackupInfo) -> None:
        """Write a Backup back to the radio, byte for byte.

        Args:
            info: The Backup.
        """
        image = self._load_backup(info)
        if image is not None:
            self._start_write(image, WriteMode.EXACT, f"The backup {info.name}.")

    # ----- radio ----------------------------------------------------------

    def refresh_ports(self) -> None:
        """Look for programming cables again."""
        self.ports = list_ports()
        labels = [p.label for p in self.ports] + [DEMO_LABEL]
        self.port_box.configure(values=labels)
        wanted = self.prefs.port
        if wanted == DEMO:
            self.port_choice.set(DEMO_LABEL)
        else:
            match = next((p.label for p in self.ports if p.device == wanted), None)
            self.port_choice.set(match or (self.ports[0].label if self.ports else DEMO_LABEL))
        found = len(self.ports)
        self.status(f"Found {found} USB serial port{'s' if found != 1 else ''}."
                    if found else "No programming cable found. Plug it in and press Refresh, or try the Demo radio.")

    def _port_picked(self) -> None:
        device = self._device()
        self.prefs = replace(self.prefs, port=device)
        self._save_prefs()

    def _device(self) -> str:
        label = self.port_choice.get()
        return next((p.device for p in self.ports if p.label == label), DEMO)

    def _ready_steps(self, action: str) -> bool:
        if self._device() == DEMO or not self.prefs.show_connect_steps:
            return True
        skip = dialogs.connect_steps(self.root, action)
        if skip is None:
            return False
        if skip:
            self.prefs = replace(self.prefs, show_connect_steps=False)
            self._save_prefs()
        return True

    def read_from_radio(self) -> None:
        """Read the whole radio into a new Document."""
        if self.busy or self.halted:
            return
        if not self._keep_or_discard("Reading the radio") or not self._ready_steps("Read"):
            return
        self._run_job("Reading from radio", lambda job: read_radio(job), self._read_done)

    def _read_done(self, result: JobResult) -> None:
        if isinstance(result, Err):
            self._fail("Reading the radio didn't work", result, "radio.read_failed")
            return
        assert isinstance(result, ReadResult)
        saved = save_backup(self.paths, datetime.now(), "read", image_file_bytes(result.image))
        self.doc = docs.new_document(result.image, Origin.RADIO)
        self.render()
        self.refresh_backups()
        self._show_tab(self.channels)
        if isinstance(saved, Err):
            log_event(self.log, logging.WARNING, "backup.save_failed", "Backup after read failed",
                      reason=saved.kind)
            self.status(f"Read the radio, but the backup couldn't be saved: {saved.detail}")
        else:
            log_event(self.log, logging.DEBUG, "radio.read_done", "Read the radio",
                      dropped_byte=result.dropped_byte)
            self.status(f"Read the radio. Backup saved as {Path(saved).name}.")

    def write_to_radio(self) -> None:
        """Write the Document to the radio, after confirming."""
        if self.channels.editor.has_pending():
            self.channels.editor.apply()
        source = {Origin.RADIO: "Your edits to what was read from the radio.",
                  Origin.FILE: f"The image {Path(self.doc.path).name if self.doc.path else 'you opened'}.",
                  Origin.NEW: "The new image you made."}[self.doc.origin]
        self._start_write(self.doc.image, WriteMode.MERGED, source)

    def _start_write(self, image: Image, mode: WriteMode, source: str) -> None:
        if self.busy or self.halted:
            return
        doc = self.doc
        before = doc.baseline if mode is WriteMode.MERGED else image
        slots_now = docs.slots_of(doc.image)
        changed = docs.changed_slots(before, image) if mode is WriteMode.MERGED else ()
        channel_lines = tuple(
            f"Channel {i}: {s.name or fields.slot_values(i, s, ())[2]}" if isinstance(s := slots_now[i], Channel)
            else f"Channel {i}: emptied" for i in changed)
        settings = tuple(s.label for s in docs.changed_settings(before, image, SPECS)) \
            if mode is WriteMode.MERGED else ()
        summary = dialogs.WriteSummary(self.port_choice.get(), channel_lines, settings, source,
                                       mode is WriteMode.EXACT)
        if not dialogs.confirm_write(self.root, summary, self.verify):
            return
        self._verify_changed()
        if not self._ready_steps("Write"):
            return
        verify = self.verify.get()
        paths = self.paths

        def save(radio_image: Image) -> Result[str]:
            return save_backup(paths, datetime.now(), "before-write", image_file_bytes(radio_image))

        self._run_job("Writing to radio",
                      lambda job: write_radio(job, image, mode, save, verify),
                      lambda r: self._write_done(r, image, mode))

    def _write_done(self, result: JobResult, image: Image, mode: WriteMode) -> None:
        self.refresh_backups()
        if isinstance(result, Err):
            self._fail("Writing to the radio didn't finish", result, "radio.write_failed")
            return
        assert isinstance(result, WriteResult)
        if mode is WriteMode.MERGED:
            self.doc = replace(self.doc, baseline=image)
        log_event(self.log, logging.DEBUG, "radio.write_done", "Wrote the radio",
                  blocks=result.blocks_written, verified=result.verified)
        if result.blocks_written == 0:
            text = "The radio already holds all of this. Nothing needed writing."
        else:
            check = " and checked" if result.verified else ""
            text = f"Wrote {result.blocks_written} blocks{check}. Turn the radio off and on to use the new programming."
        dialogs.show_message(self.root, "Done", text,
                             f"The radio's previous contents were saved as {Path(result.backup).name}.")
        self.status(text)

    def _run_job(self, title: str, work: Callable[[Job], JobResult],
                 done: Callable[[JobResult], None]) -> None:
        device = self._device()
        self.busy = True
        self._update_buttons()
        self._cancel = threading.Event()
        window = dialogs.ProgressWindow(self.root, title, self._ask_cancel)
        jobs: "queue.Queue[tuple[str, object]]" = queue.Queue()
        demo = self.demo_radio

        def worker() -> None:
            port: Optional[SerialPort] = None
            try:
                if device == DEMO:
                    job = Job(demo, lambda p: jobs.put(("progress", p)), self._cancel.is_set,
                              lambda s: time.sleep(s / 4))
                    result: JobResult = work(job)
                else:
                    opened = open_port(device)
                    if isinstance(opened, Err):
                        result = opened
                    else:
                        port = opened
                        job = Job(port, lambda p: jobs.put(("progress", p)), self._cancel.is_set, time.sleep)
                        result = work(job)
            except OSError as exc:
                if means_unplugged(exc):
                    result = Err("unplugged", UNPLUGGED)
                else:
                    result = Err("port_error", f"The port failed: {exc.strerror or exc}.")
                    jobs.put(("exception", exc))
            except Exception as exc:  # A bug; reported, and the app stays alive.
                result = Err("bug", f"Something went wrong inside the app: {type(exc).__name__}.")
                jobs.put(("exception", exc))
            finally:
                if port is not None:
                    port.close()
            jobs.put(("done", result))

        threading.Thread(target=worker, daemon=True).start()

        def poll() -> None:
            while True:
                try:
                    kind, payload = jobs.get_nowait()
                except queue.Empty:
                    self.root.after(40, poll)
                    return
                if kind == "progress" and isinstance(payload, Progress):
                    window.update_progress(payload.stage, payload.done, payload.total)
                elif kind == "exception" and isinstance(payload, BaseException):
                    self.log.error("Radio job crashed", exc_info=payload,
                                   extra={"ev": "app.exception", "fields": {}})
                elif kind == "done":
                    window.close()
                    self.busy = False
                    self._update_buttons()
                    done(payload)  # type: ignore[arg-type]  # the worker only puts JobResult here
                    return

        self.root.after(40, poll)

    def _ask_cancel(self) -> None:
        self._cancel.set()
        self.status("Stopping…")

    def _fail(self, heading: str, err: Err, event: str) -> None:
        log_event(self.log, logging.WARNING, event, heading, reason=err.kind)
        dialogs.show_message(self.root, heading, err.detail, fields.advice(err.kind))
        self.status(err.detail)

    # ----- preferences ----------------------------------------------------

    def _save_prefs(self) -> None:
        result = save_prefs(self.paths, self.prefs)
        if isinstance(result, Err):
            log_event(self.log, logging.WARNING, "prefs.save_failed", "Couldn't save preferences",
                      reason=result.kind)

    def set_theme(self, theme: str) -> None:
        """Switch between the Light and Dark themes.

        Args:
            theme: ``light`` or ``dark``.
        """
        self.prefs = replace(self.prefs, theme=theme)
        self._restyle()
        self._save_prefs()

    def toggle_theme(self) -> None:
        """Switch to the other theme."""
        self.set_theme("light" if self.prefs.theme == "dark" else "dark")

    def font_step(self, step: int) -> None:
        """Make text one point bigger or smaller, or reset it.

        Args:
            step: +1, -1, or 0 to reset.
        """
        self.prefs = change_font(self.prefs, step)
        self._restyle()
        self._save_prefs()
        self.status(f"Text size {self.prefs.font_pt} pt.")

    def _restyle(self) -> None:
        pal = palette(self.prefs.theme)
        apply_theme(self.root, pal, self.prefs.font_pt)
        self.channels.recolor(pal)
        self.settings.recolor(pal.surface, pal.text, pal.select)
        self._recolor_menus(self.menubar, pal.surface, pal.text, pal.select)
        self.learn.recolor(pal)
        self.rules.recolor(pal)
        self._update_theme_button()

    def _recolor_menus(self, menu: tk.Menu, bg: str, fg: str, active: str) -> None:
        # Menus are classic Tk widgets that exist already; the option database only
        # reaches new ones.
        menu.configure(background=bg, foreground=fg, activebackground=active, activeforeground=fg)
        for child in menu.winfo_children():
            if isinstance(child, tk.Menu):
                self._recolor_menus(child, bg, fg, active)

    def _update_theme_button(self) -> None:
        light = self.prefs.theme == "light"
        self.light_btn.configure(style="SegOn.TButton" if light else "Seg.TButton")
        self.dark_btn.configure(style="Seg.TButton" if light else "SegOn.TButton")
        self.size_label.configure(text=f"{self.prefs.font_pt} pt")

    def _verify_changed(self) -> None:
        self.prefs = replace(self.prefs, verify_after_write=self.verify.get())
        self._save_prefs()

    def _steps_on(self) -> None:
        self.prefs = replace(self.prefs, show_connect_steps=True)
        self._save_prefs()
        self.status("The cable steps will show before each transfer.")

    def _show_steps(self) -> None:
        dialogs.connect_steps(self.root, "Read")

    # ----- learning ---------------------------------------------------------

    def _offer_tutorial(self) -> None:
        self.prefs = replace(self.prefs, tutorial_offered=True)
        self._save_prefs()
        if dialogs.ask(self.root, "New to radios?",
                       "The Learn tab has a short step-by-step tutorial: radio words, the UV-9G's "
                       "buttons, GMRS and its rules, and how to use this app. You can open it any "
                       "time from Help ▸ Tutorial (F1).", "Open the tutorial", "Not now"):
            self.open_tutorial()

    def open_tutorial(self) -> None:
        """Show the Learn tab."""
        self._show_tab(self.learn)

    def open_lesson(self, key: str) -> None:
        """Show one lesson of the Learn tab.

        Args:
            key: The lesson's key, such as ``overview``.
        """
        self.learn.show_key(key)
        self._show_tab(self.learn)

    def run_lesson_action(self, action: str) -> None:
        """Do what a lesson's button asks.

        Args:
            action: One of `uv9g.tutorial.ACTIONS`.
        """
        if action == "channels":
            self._show_tab(self.channels)
        elif action == "settings":
            self._show_tab(self.settings)
        elif action == "backups":
            self._show_tab(self.backups)
        elif action == "rules":
            self._show_tab(self.rules)
        elif action == "template":
            self._show_tab(self.channels)
            self.add_template(1)
        elif action == "demo":
            self.port_choice.set(DEMO_LABEL)
            self._port_picked()
            self.status("The Demo radio is chosen. Try Read from radio.")
        elif action == "read":
            self.read_from_radio()

    def open_url(self, url: str) -> None:
        """Open a web page in the browser.

        Args:
            url: The address.
        """
        if webbrowser.open(url):
            self.status(f"Opened {url} in your browser.")
        else:
            self.root.clipboard_clear()
            self.root.clipboard_append(url)
            self.status(f"No browser found; copied {url} to the clipboard.")

    # ----- logs and help ---------------------------------------------------

    def on_halt(self, halted: bool) -> None:
        """Note that the logs filled up or recovered (may be called from any thread).

        Args:
            halted: True when the logs are full.
        """
        self._halt_seen = halted

    def _watch_halt(self) -> None:
        if self._halt_seen != self.halted:
            self.halted = self._halt_seen
            if self.halted:
                self.halt_bar.grid(row=1, column=0, sticky="ew")
                _notify("UV-9G Programmer halted: logs are full. Open UV-9G Programmer to fix.")
            else:
                self.halt_bar.grid_remove()
                log_event(self.log, logging.INFO, "logs.resumed", "Logs have room again")
            self._update_buttons()
        if self.halted and int(time.monotonic()) % 60 == 0:
            self.log_handler.retry()
        self.root.after(1000, self._watch_halt)

    def _retry_logs(self) -> None:
        if self.log_handler.retry():
            self.status("The logs have room again.")

    def save_diagnostics(self) -> None:
        """Zip the logs and version details for a bug report."""
        name = stamped_name(datetime.now(), "uv9g-programmer-diagnostics.zip", [])
        path = filedialog.asksaveasfilename(parent=self.root, title="Save diagnostics",
                                            initialfile=name, initialdir=self._save_dir(),
                                            defaultextension=".zip")
        if not path:
            return
        self._remember_save_dir(path)
        try:
            with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
                for log in sorted(self.paths.state.glob("*.log")):
                    zf.write(log, log.name)
                zf.writestr("about.txt", _about_text())
        except OSError as exc:
            self._fail("Couldn't save diagnostics", Err("write_failed", str(exc)), "file.save_failed")
            return
        self.status(f"Saved {Path(path).name}. Your settings and radio images aren't in it.")

    def about(self) -> None:
        """Show the About box."""
        dialogs.show_message(
            self.root, "UV-9G Programmer",
            f"Version {APP_VERSION}. Reads, edits and writes the programming of the Baofeng UV-9G.",
            "The radio protocol and memory map come from the CHIRP project's UV-9G driver. "
            "This app has not been tried on a real radio yet: keep the backups it makes.",
            title="About")

    def quit(self) -> None:
        """Close the app, asking about Unsaved Changes first."""
        if self.busy:
            self.status("Wait for the radio transfer to finish first.")
            return
        if not self._keep_or_discard("Quitting"):
            return
        self.prefs = replace(self.prefs, geometry=self.root.winfo_geometry(),
                             show_empty=self.channels.show_empty.get())
        self._save_prefs()
        log_event(self.log, logging.INFO, "app.stop", "App closed", reason="user")
        self.root.destroy()


def _about_text() -> str:
    return (f"UV-9G Programmer {APP_VERSION}\nPython {sys.version.split()[0]}\n"
            f"Tk {tk.TkVersion}\nSystem {platform.platform()}\n")


def _open_folder(folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    opener = shutil.which("xdg-open")
    if opener:
        subprocess.Popen([opener, str(folder)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def _notify(text: str) -> None:
    sender = shutil.which("notify-send")
    if sender:
        subprocess.Popen([sender, "UV-9G Programmer", text], stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL)


def icon_rows(size: int, body: str, accent: str) -> list[str]:
    """Return the app icon as Tk photo rows: a handheld radio with an antenna.

    Args:
        size: Width and height in pixels.
        body: Color of the radio's body.
        accent: Color of the screen and antenna.
    """
    rows = []
    for y in range(size):
        cells = []
        for x in range(size):
            fx, fy = x / size, y / size
            antenna = 0.30 <= fx <= 0.38 and 0.04 <= fy <= 0.30
            case = 0.22 <= fx <= 0.78 and 0.26 <= fy <= 0.96
            screen = 0.32 <= fx <= 0.68 and 0.36 <= fy <= 0.52
            keys = 0.32 <= fx <= 0.68 and 0.60 <= fy <= 0.86 and (int(fx * size) // 3 + int(fy * size) // 3) % 2 == 0
            if screen or antenna:
                cells.append(accent)
            elif keys:
                cells.append("#9fb3c8")
            elif case:
                cells.append(body)
            else:
                cells.append("")
        rows.append("{" + " ".join(c or "#000000" for c in cells) + "}")
    return rows


def _icon(root: tk.Tk) -> tk.PhotoImage:
    size = 48
    img = tk.PhotoImage(master=root, width=size, height=size)
    img.put(" ".join(icon_rows(size, "#2c313b", "#4c9aff")))
    # Make the background clear.
    for y in range(size):
        for x in range(size):
            if img.get(x, y) == (0, 0, 0):
                img.transparency_set(x, y, True)
    return img
