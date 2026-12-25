"""Themed dialogs: messages, questions, cable steps, Write confirmation,
templates and the progress window. See spec: Read, Write, Channel Templates.
"""

from __future__ import annotations

import tkinter as tk
from dataclasses import dataclass
from tkinter import ttk
from typing import Callable, Optional, Sequence

from ..bandplan import TemplateChoice


class Dialog(tk.Toplevel):
    """A modal window with a title, a body frame and a row of buttons."""

    def __init__(self, parent: tk.Misc, title: str, heading: str) -> None:
        """Create the window.

        Args:
            parent: The main window.
            title: Window title.
            heading: Big text at the top.
        """
        super().__init__(parent)
        self.withdraw()
        self.title(title)
        self.transient(parent.winfo_toplevel())
        self.resizable(False, False)
        self.result: object = None
        outer = ttk.Frame(self, style="Card.TFrame", padding=20)
        outer.pack(fill="both", expand=True)
        ttk.Label(outer, text=heading, style="Heading.TLabel").pack(anchor="w")
        self.body = ttk.Frame(outer, style="Card.TFrame")
        self.body.configure(borderwidth=0)
        self.body.pack(fill="both", expand=True, pady=(10, 14))
        self.buttons = ttk.Frame(outer, style="Card.TFrame")
        self.buttons.configure(borderwidth=0)
        self.buttons.pack(fill="x")
        self.protocol("WM_DELETE_WINDOW", lambda: self.finish(None))
        self.bind("<Escape>", lambda e: self.finish(None))

    def text(self, text: str, muted: bool = False, wrap: int = 460) -> ttk.Label:
        """Add a paragraph to the body.

        Args:
            text: The words.
            muted: Use the secondary text color.
            wrap: Wrap width in pixels.
        """
        label = ttk.Label(self.body, text=text, wraplength=wrap, justify="left",
                          style="CardMuted.TLabel" if muted else "Card.TLabel")
        label.pack(anchor="w", pady=2)
        return label

    def button(self, text: str, value: object, primary: bool = False, danger: bool = False) -> ttk.Button:
        """Add a button that closes the dialog with ``value``.

        Args:
            text: Button words.
            value: What `run` returns when it's pressed.
            primary: Accent style; also pressed by Enter.
            danger: Red style for a step that changes the radio.
        """
        style = "Danger.TButton" if danger else ("Accent.TButton" if primary else "TButton")
        btn = ttk.Button(self.buttons, text=text, style=style, command=lambda: self.finish(value))
        btn.pack(side="right", padx=(8, 0))
        if primary or danger:
            self.bind("<Return>", lambda e: self.finish(value))
            btn.focus_set()
        return btn

    def finish(self, value: object) -> None:
        """Close with a result.

        Args:
            value: The result.
        """
        self.result = value
        self.grab_release()
        self.destroy()

    def run(self) -> object:
        """Show the dialog centered on its parent and wait for it to close."""
        self.update_idletasks()
        parent = self.master.winfo_toplevel()
        x = parent.winfo_rootx() + (parent.winfo_width() - self.winfo_reqwidth()) // 2
        y = parent.winfo_rooty() + (parent.winfo_height() - self.winfo_reqheight()) // 3
        self.geometry(f"+{max(0, x)}+{max(0, y)}")
        self.deiconify()
        self.wait_visibility()
        self.grab_set()
        self.wait_window()
        return self.result


def show_message(parent: tk.Misc, heading: str, text: str, advice: str = "",
                 title: str = "UV-9G Programmer") -> None:
    """Show a message with an OK button.

    Args:
        parent: The main window.
        heading: Big text.
        text: What happened.
        advice: What to do about it, or empty.
        title: Window title.
    """
    dlg = Dialog(parent, title, heading)
    dlg.text(text)
    if advice:
        dlg.text(advice, muted=True)
    dlg.button("OK", True, primary=True)
    dlg.run()


def ask(parent: tk.Misc, heading: str, text: str, yes: str, no: str = "Cancel",
        danger: bool = False) -> bool:
    """Ask a yes/no question.

    Args:
        parent: The main window.
        heading: The question.
        text: Details.
        yes: Words on the yes button.
        no: Words on the no button.
        danger: Show the yes button in red.

    Returns:
        True for yes.
    """
    dlg = Dialog(parent, "UV-9G Programmer", heading)
    dlg.text(text)
    dlg.button(yes, True, primary=not danger, danger=danger)
    dlg.button(no, False)
    return dlg.run() is True


def ask_save(parent: tk.Misc, what: str) -> Optional[bool]:
    """Ask what to do with Unsaved Changes.

    Args:
        parent: The main window.
        what: What is about to happen, such as ``Opening a file``.

    Returns:
        True to save first, False to discard, None to cancel.
    """
    dlg = Dialog(parent, "Unsaved changes", "Save your changes first?")
    dlg.text(f"{what} replaces the channels and settings you are editing.")
    dlg.button("Save", True, primary=True)
    dlg.button("Don't save", False)
    dlg.button("Cancel", None)
    value = dlg.run()
    return value if isinstance(value, bool) else None


_STEPS = (
    "Turn the radio off.",
    "Screw the programming cable firmly into the radio's accessory jack, "
    "and plug the USB end into this computer.",
    "Turn the radio on and turn the volume up. Don't press any keys.",
)


def connect_steps(parent: tk.Misc, action: str) -> Optional[bool]:
    """Show the Cable Steps before a Read or Write.

    Args:
        parent: The main window.
        action: ``Read`` or ``Write``.

    Returns:
        None to cancel; otherwise True when "don't show this again" was ticked.
    """
    dlg = Dialog(parent, "Connect the radio", f"Get the radio ready to {action.lower()}")
    for n, step in enumerate(_STEPS, start=1):
        dlg.text(f"{n}.  {step}")
    dlg.text("The radio's screen may go dark or show nothing during the transfer. That's normal.",
             muted=True)
    skip = tk.BooleanVar()
    ttk.Checkbutton(dlg.body, text="Don't show these steps again", variable=skip,
                    style="Card.TCheckbutton").pack(anchor="w", pady=(8, 0))
    dlg.button(action, "go", primary=True)
    dlg.button("Cancel", None)
    if dlg.run() != "go":
        return None
    return skip.get()


@dataclass(frozen=True, slots=True)
class WriteSummary:
    """What a Write will change, for the confirmation.

    Attributes:
        port_label: Which port or Demo Radio.
        channels: Lines about changed channels.
        settings: Labels of changed settings.
        source: Where the Image came from, in a few words.
        exact: True when restoring a Backup byte for byte.
    """

    port_label: str
    channels: tuple[str, ...]
    settings: tuple[str, ...]
    source: str
    exact: bool


def confirm_write(parent: tk.Misc, summary: WriteSummary, verify: tk.BooleanVar) -> bool:
    """Ask before writing to the radio.

    Args:
        parent: The main window.
        summary: What will change.
        verify: Bound to the "check after writing" box.

    Returns:
        True to write.
    """
    heading = "Restore this backup to the radio?" if summary.exact else "Write to the radio?"
    dlg = Dialog(parent, "Write to radio", heading)
    dlg.text(f"Port: {summary.port_label}", muted=True)
    dlg.text(summary.source)
    if summary.exact:
        dlg.text("Every byte of the backup is written, including settings this app doesn't show.")
    else:
        n_ch, n_set = len(summary.channels), len(summary.settings)
        dlg.text(f"Compared with what was last read or opened: {n_ch} channel"
                 f"{'' if n_ch == 1 else 's'} and {n_set} setting{'' if n_set == 1 else 's'} changed.")
        lines = list(summary.channels[:6]) + [f"Setting: {s}" for s in summary.settings[:4]]
        hidden = n_ch + n_set - len(lines)
        for line in lines:
            dlg.text(f"  • {line}", muted=True)
        if hidden > 0:
            dlg.text(f"  … and {hidden} more", muted=True)
        dlg.text("The radio keeps its own calibration and any bytes this app doesn't edit.",
                 muted=True)
    dlg.text("First the whole radio is read and saved as a backup. Only the parts that differ "
             "are written.")
    ttk.Checkbutton(dlg.body, text="Check the radio after writing (reads it back)",
                    variable=verify, style="Card.TCheckbutton").pack(anchor="w", pady=(8, 0))
    dlg.button("Restore" if summary.exact else "Write to radio", True, danger=True)
    dlg.button("Cancel", False)
    return dlg.run() is True


def template_dialog(parent: tk.Misc, start: int) -> Optional[tuple[TemplateChoice, int]]:
    """Ask which Channel Template sets to add and where.

    Args:
        parent: The main window.
        start: Suggested first slot.

    Returns:
        The choice and first slot, or None to cancel.
    """
    dlg = Dialog(parent, "Add channels", "Add GMRS and weather channels")
    dlg.text("Adds the standard US channels in the radio's factory order. "
             "Slots they land on are replaced.", muted=True)
    gmrs, rpt, wx = tk.BooleanVar(value=True), tk.BooleanVar(value=True), tk.BooleanVar(value=True)
    for var, text in ((gmrs, "GMRS 1–22 (8–14 narrow, low power)"),
                      (rpt, "GMRS repeaters 15R–22R (+5 MHz)"),
                      (wx, "NOAA weather WX1–WX7 (receive only)")):
        ttk.Checkbutton(dlg.body, text=text, variable=var, style="Card.TCheckbutton").pack(anchor="w")
    row = ttk.Frame(dlg.body, style="Card.TFrame")
    row.configure(borderwidth=0)
    row.pack(anchor="w", pady=(10, 0))
    ttk.Label(row, text="Start at channel", style="Card.TLabel").pack(side="left")
    first = tk.StringVar(value=str(start))
    ttk.Spinbox(row, from_=0, to=127, textvariable=first, width=5).pack(side="left", padx=8)
    dlg.button("Add", "go", primary=True)
    dlg.button("Cancel", None)
    if dlg.run() != "go":
        return None
    try:
        at = max(0, min(127, int(first.get())))
    except ValueError:
        at = start
    return TemplateChoice(gmrs.get(), rpt.get(), wx.get()), at


class ProgressWindow(tk.Toplevel):
    """Shows a radio job's stage and progress, with a Cancel button."""

    STAGES = {"connect": "Connecting to the radio…", "read": "Reading the radio",
              "backup": "Saving a backup", "write": "Writing to the radio",
              "verify": "Checking what was written"}

    def __init__(self, parent: tk.Misc, title: str, on_cancel: Callable[[], None]) -> None:
        """Open the window.

        Args:
            parent: The main window.
            title: What the job is, such as ``Reading from radio``.
            on_cancel: Called when Cancel is pressed.
        """
        super().__init__(parent)
        self.title(title)
        self.transient(parent.winfo_toplevel())
        self.resizable(False, False)
        self.protocol("WM_DELETE_WINDOW", on_cancel)
        outer = ttk.Frame(self, style="Card.TFrame", padding=22)
        outer.pack(fill="both", expand=True)
        ttk.Label(outer, text=title, style="Heading.TLabel").pack(anchor="w")
        self.stage = ttk.Label(outer, text=self.STAGES["connect"], style="Card.TLabel")
        self.stage.pack(anchor="w", pady=(10, 4))
        self.bar = ttk.Progressbar(outer, length=420, mode="indeterminate")
        self.bar.pack(fill="x")
        self.bar.start(12)
        self.detail = ttk.Label(outer, text="Don't unplug the cable or turn the radio off.",
                                style="CardMuted.TLabel")
        self.detail.pack(anchor="w", pady=(6, 12))
        self.cancel_btn = ttk.Button(outer, text="Cancel", command=on_cancel)
        self.cancel_btn.pack(anchor="e")
        self.update_idletasks()
        top = parent.winfo_toplevel()
        x = top.winfo_rootx() + (top.winfo_width() - self.winfo_reqwidth()) // 2
        y = top.winfo_rooty() + (top.winfo_height() - self.winfo_reqheight()) // 3
        self.geometry(f"+{max(0, x)}+{max(0, y)}")
        self.wait_visibility()
        self.grab_set()

    def update_progress(self, stage: str, done: int, total: int) -> None:
        """Show a new step.

        Args:
            stage: The Progress stage.
            done: Blocks done.
            total: Blocks in the stage, 0 when unknown.
        """
        self.stage.configure(text=self.STAGES.get(stage, stage))
        if total:
            if str(self.bar.cget("mode")) != "determinate":
                self.bar.stop()
                self.bar.configure(mode="determinate")
            self.bar.configure(maximum=total, value=done)
            self.detail.configure(text=f"{done} of {total} blocks · don't unplug the cable.")
        if stage == "write":
            self.cancel_btn.configure(text="Stop writing")

    def close(self) -> None:
        """Close the window."""
        self.grab_release()
        self.destroy()


def list_dialog(parent: tk.Misc, heading: str, lines: Sequence[str]) -> None:
    """Show a scrollable list of lines, such as all Checks.

    Args:
        parent: The main window.
        heading: Big text.
        lines: The lines.
    """
    dlg = Dialog(parent, "UV-9G Programmer", heading)
    dlg.resizable(True, True)
    text = tk.Text(dlg.body, width=80, height=min(20, max(4, len(lines))), wrap="word",
                   borderwidth=0, highlightthickness=0)
    text.insert("1.0", "\n".join(lines) if lines else "Nothing to show.")
    text.configure(state="disabled")
    text.pack(fill="both", expand=True)
    dlg.button("Close", True, primary=True)
    dlg.run()

