"""JSON line logging with timestamp-first rotation and capped cleanup (see spec: Logging).

Never log memory contents, names typed by the person, keys pressed, or file contents.
"""

from __future__ import annotations

import json
import logging
import os
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from ws1040.core.files import stamped_name
from ws1040.core.result import Err, Result

PROGRAM = "ws1040-programmer"
MAX_FILE = 5 * 1024 * 1024
MAX_AGE_S = 10 * 24 * 3600
MAX_BACKUPS = 20
MAX_FOLDER = 50 * 1024 * 1024

EVENTS = frozenset(
    {
        "app.start", "app.stop", "app.crash",
        "port.open", "port.open_failed", "port.closed",
        "read.done", "read.failed", "write.done", "write.failed", "write.backup",
        "vscanner.done", "vscanner.failed",
        "file.open", "file.open_failed", "file.save", "file.save_failed",
        "logs.rotated", "logs.cleanup", "logs.cleanup_failed",
    }
)


def log_folder() -> Path:
    """Return $XDG_STATE_HOME/ws1040-programmer, falling back to ~/.local/state."""
    base = os.environ.get("XDG_STATE_HOME") or str(Path.home() / ".local" / "state")
    return Path(base) / PROGRAM


@dataclass(frozen=True, slots=True)
class LogFile:
    """A file in the log folder, as cleanup sees it.

    Attributes:
        name: File name.
        size: Bytes.
        mtime: Modified time, seconds since the epoch.
        live: True for the file being written now (never deleted).
    """

    name: str
    size: int
    mtime: float
    live: bool


def plan_cleanup(files: tuple[LogFile, ...], now: float) -> tuple[str, ...]:
    """Return the backups to delete: too old, then too many, then oldest while over the cap.

    Args:
        files: Every log file of this program in the folder.
        now: The time, seconds since the epoch.
    """
    backups = sorted((f for f in files if not f.live), key=lambda f: f.name)
    doomed = [f for f in backups if now - f.mtime > MAX_AGE_S]
    kept = [f for f in backups if f not in doomed]
    while len(kept) > MAX_BACKUPS:
        doomed.append(kept.pop(0))
    total = sum(f.size for f in files) - sum(f.size for f in doomed)
    while kept and total > MAX_FOLDER:
        oldest = kept.pop(0)
        doomed.append(oldest)
        total -= oldest.size
    return tuple(f.name for f in doomed)


def cleanup(folder: Path) -> Result[int]:
    """Delete log backups past the limits.

    Args:
        folder: The log folder.

    Returns:
        How many files were deleted, or an Err of kind ``cleanup_failed``.
    """
    live = f"{PROGRAM}.log"
    try:
        files = tuple(
            LogFile(p.name, p.stat().st_size, p.stat().st_mtime, p.name == live)
            for p in folder.iterdir()
            if p.name.endswith(live)
        )
        doomed = plan_cleanup(files, time.time())
        for name in doomed:
            (folder / name).unlink()
    except OSError as exc:
        return Err("cleanup_failed", f"Could not clean up logs in {folder}: {exc.strerror}.")
    return len(doomed)


class JsonFormatter(logging.Formatter):
    """Format records as one JSON object per line."""

    def format(self, record: logging.LogRecord) -> str:
        """Return the line for a record.

        Args:
            record: The record; ``ev`` and any extra fields come from ``extra=``.
        """
        stamp = datetime.fromtimestamp(record.created).astimezone()
        line: dict[str, object] = {
            "t": stamp.isoformat(timespec="milliseconds"),
            "lvl": {"WARNING": "warn"}.get(record.levelname, record.levelname.lower()),
            "src": "app",
            "ev": getattr(record, "ev", "app.log"),
            "msg": record.getMessage()[:500],
        }
        for key in ("reason", "err", "port", "path", "bytes"):
            if hasattr(record, key):
                line[key] = str(getattr(record, key))[:300]
        return json.dumps(line, ensure_ascii=False)


class RotatingJsonHandler(logging.Handler):
    """Append to the live log; rotate to a timestamp-first name past 5 MB."""

    def __init__(self, folder: Path) -> None:
        """Open the live file, creating the folder with private permissions.

        Args:
            folder: The log folder.
        """
        super().__init__()
        self.folder = folder
        self.failures = 0
        folder.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.setFormatter(JsonFormatter())

    @property
    def live(self) -> Path:
        """The path of the live file."""
        return self.folder / f"{PROGRAM}.log"

    def emit(self, record: logging.LogRecord) -> None:
        """Write one line; a failed write never stops the program.

        Args:
            record: What to write.
        """
        try:
            line = self.format(record) + "\n"
            if self.live.exists() and self.live.stat().st_size + len(line) > MAX_FILE:
                taken = frozenset(p.name for p in self.folder.iterdir())
                self.live.rename(self.folder / stamped_name(datetime.now(), self.live.name, taken))
                cleanup(self.folder)
            fd = os.open(self.live, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
            with os.fdopen(fd, "a", encoding="utf-8") as handle:
                handle.write(line)
            self.failures = 0
        except OSError:
            # Logging must never break the app; three failures in a row trigger a cleanup.
            self.failures += 1
            if self.failures >= 3:
                cleanup(self.folder)


def setup(folder: Path) -> logging.Logger:
    """Return the app's logger writing JSON lines into folder.

    Args:
        folder: The log folder.
    """
    logger = logging.getLogger(PROGRAM)
    logger.setLevel(logging.INFO)
    if not logger.handlers:
        logger.addHandler(RotatingJsonHandler(folder))
    return logger
