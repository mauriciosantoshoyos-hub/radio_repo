"""The Backups tab: every Backup, newest first, with Open and Restore.

See spec: Backups.
"""

from __future__ import annotations

import tkinter as tk
from dataclasses import dataclass
from tkinter import ttk
from typing import Callable, Optional, Sequence

from ..storage import BackupInfo


@dataclass(frozen=True)
class BackupActions:
    """What the Backups tab can ask the app to do.

    Attributes:
        open: Load a Backup into the editor.
        restore: Write a Backup back to the radio, byte for byte.
        open_folder: Show the Backups folder in the file manager.
        refresh: Ask for the list again.
    """

    open: Callable[[BackupInfo], None]
    restore: Callable[[BackupInfo], None]
    open_folder: Callable[[], None]
    refresh: Callable[[], None]


def describe(name: str) -> tuple[str, str]:
    """Return (when, kind) for a Backup's file name.

    Args:
        name: Such as ``2026-12-25T143005-uv9g-before-write.img``.

    Returns:
        A readable time such as ``2026-12-25 14:30:05`` and a kind such as
        ``Before a write``.
    """
    stamp = name[:17]
    when = stamp
    if len(stamp) == 17 and stamp[10] == "T":
        when = f"{stamp[:10]} {stamp[11:13]}:{stamp[13:15]}:{stamp[15:17]}"
    if "before-write" in name:
        kind = "Before a write"
    elif "-read" in name:
        kind = "After a read"
    else:
        kind = "Backup"
    return when, kind


class BackupsTab(ttk.Frame):
    """The Backups tab."""

    def __init__(self, parent: tk.Misc, actions: BackupActions, folder: str) -> None:
        """Build the list and buttons.

        Args:
            parent: The notebook.
            actions: The app's callbacks.
            folder: The Backups folder, shown to the user.
        """
        super().__init__(parent, padding=10)
        self._actions = actions
        self._items: dict[str, BackupInfo] = {}
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)
        ttk.Label(self, text="A backup of the whole radio is saved every time it is read, and "
                             "again just before every write. Nothing here is ever deleted for you.",
                  style="Muted.TLabel", wraplength=900).grid(row=0, column=0, sticky="w", pady=(0, 8))
        box = ttk.Frame(self, style="Card.TFrame")
        box.grid(row=1, column=0, sticky="nsew")
        box.columnconfigure(0, weight=1)
        box.rowconfigure(0, weight=1)
        self.tree = ttk.Treeview(box, columns=("when", "kind", "name"), show="headings",
                                 selectmode="browse")
        for key, title, width in (("when", "Saved", 190), ("kind", "Kind", 160), ("name", "File", 420)):
            self.tree.heading(key, text=title, anchor="w")
            self.tree.column(key, width=width, anchor="w", stretch=key == "name")
        ys = ttk.Scrollbar(box, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=ys.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        ys.grid(row=0, column=1, sticky="ns")
        self.tree.bind("<Double-1>", lambda e: self._with(actions.open))
        bar = ttk.Frame(self)
        bar.grid(row=2, column=0, sticky="ew", pady=(8, 0))
        ttk.Button(bar, text="Open in editor", command=lambda: self._with(actions.open)).pack(side="left")
        ttk.Button(bar, text="Restore to radio…", style="Danger.TButton",
                   command=lambda: self._with(actions.restore)).pack(side="left", padx=8)
        ttk.Button(bar, text="Refresh", command=actions.refresh).pack(side="left")
        ttk.Button(bar, text="Open folder", command=actions.open_folder).pack(side="right")
        ttk.Label(bar, text=folder, style="Muted.TLabel").pack(side="right", padx=8)

    def show(self, backups: Sequence[BackupInfo]) -> None:
        """Draw the list.

        Args:
            backups: Backups, newest first.
        """
        self.tree.delete(*self.tree.get_children())
        self._items = {}
        for info in backups:
            when, kind = describe(info.name)
            iid = self.tree.insert("", "end", values=(when, kind, info.name))
            self._items[iid] = info

    def _with(self, fn: Callable[[BackupInfo], None]) -> None:
        chosen: Optional[BackupInfo] = next((self._items[i] for i in self.tree.selection()), None)
        if chosen is not None:
            fn(chosen)
