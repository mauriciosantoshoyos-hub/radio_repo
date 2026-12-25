"""Logging: JSON lines, size-based rotation, folder caps and the halted state.

Follows the logging skill. Pure helpers pick which backups to delete; the
handler class is the shell. See spec: Logging.
"""

from __future__ import annotations

import json
import logging
import os
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Callable, Optional, Sequence

from .storage import stamped_name

PROGRAM = "uv9g-programmer"
LOG_NAME = f"{PROGRAM}.log"
MAX_FILE_BYTES = 5 * 1024 * 1024
KEEP_DAYS = 10
MAX_BACKUPS = 20
MAX_FOLDER_BYTES = 50 * 1024 * 1024
MAX_LINE_CHARS = 1000
_FAILS_BEFORE_CLEANUP = 3


@dataclass(frozen=True, slots=True)
class LogFile:
    """A file in the log folder.

    Attributes:
        name: File name.
        size: Bytes.
        mtime: Last change, local time.
    """

    name: str
    size: int
    mtime: datetime


def is_backup(name: str) -> bool:
    """Return True for a rotated log of this program (``<timestamp>-uv9g-programmer.log``).

    Args:
        name: A file name in the log folder.
    """
    return name.endswith(f"-{LOG_NAME}") and name[:4].isdigit()


def pick_deletions(files: Sequence[LogFile], now: datetime) -> tuple[str, ...]:
    """Return backup names to delete so every limit holds.

    Order: too old first, then over the count, then oldest while the
    folder is over its cap. The live file is never picked.

    Args:
        files: Everything this program owns in the log folder.
        now: Local time.
    """
    backups = sorted((f for f in files if is_backup(f.name)), key=lambda f: f.name)
    cutoff = now - timedelta(days=KEEP_DAYS)
    gone = [f.name for f in backups if f.mtime < cutoff]
    left = [f for f in backups if f.name not in gone]
    while len(left) > MAX_BACKUPS:
        gone.append(left.pop(0).name)
    live = sum(f.size for f in files if f.name == LOG_NAME)
    while left and live + sum(f.size for f in left) > MAX_FOLDER_BYTES:
        gone.append(left.pop(0).name)
    return tuple(gone)


def format_line(record: logging.LogRecord, now: datetime) -> str:
    """Return one JSON log line for a record.

    Args:
        record: The record; ``ev`` and extra fields come from ``extra=``.
        now: Local time with zone, for ``t``.
    """
    fields: dict[str, object] = {
        "t": now.isoformat(timespec="milliseconds"),
        "lvl": {"WARNING": "warn"}.get(record.levelname, record.levelname.lower()),
        "src": PROGRAM,
        "ev": getattr(record, "ev", "app.message"),
        "msg": record.getMessage()[:300],
    }
    for key, value in getattr(record, "fields", {}).items():
        fields[key] = str(value)[:300] if not isinstance(value, (int, float, bool)) else value
    line = json.dumps(fields, ensure_ascii=False)
    return line[:MAX_LINE_CHARS]


class JsonFileHandler(logging.Handler):
    """Shell: writes JSON lines to the live file, rotates and cleans the folder."""

    def __init__(self, folder: Path, clock: Callable[[], datetime],
                 on_halt: Callable[[bool], None]) -> None:
        """Open the log folder.

        Args:
            folder: The log folder (created 0700).
            clock: Returns local time with zone.
            on_halt: Called with True when logs are full and with False on recovery.
        """
        super().__init__()
        self.folder = folder
        self._clock = clock
        self._on_halt = on_halt
        self._fails = 0
        self.halted = False
        self._last_cleanup: Optional[datetime] = None

    @property
    def live_path(self) -> Path:
        """The live log file."""
        return self.folder / LOG_NAME

    def emit(self, record: logging.LogRecord) -> None:
        """Write one record; failures are counted, never raised."""
        now = self._clock()
        try:
            self.folder.mkdir(parents=True, exist_ok=True, mode=0o700)
            line = format_line(record, now) + "\n"
            fd = os.open(self.live_path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
            with os.fdopen(fd, "a", encoding="utf-8") as handle:
                handle.write(line)
            self._fails = 0
            if self.live_path.stat().st_size >= MAX_FILE_BYTES:
                self.rotate(now)
            elif self._last_cleanup is None or now - self._last_cleanup > timedelta(hours=1):
                self.cleanup(now)
        except OSError:
            self._fails += 1
            if self._fails >= _FAILS_BEFORE_CLEANUP and not self.cleanup(now):
                self._set_halt(True)

    def rotate(self, now: datetime) -> None:
        """Rename the live file to a timestamped backup and clean up."""
        try:
            name = stamped_name(now, LOG_NAME, os.listdir(self.folder))
            os.replace(self.live_path, self.folder / name)
        except OSError:
            self._fails += 1
        self.cleanup(now)

    def cleanup(self, now: datetime) -> bool:
        """Delete old backups so the limits hold.

        Returns:
            True when the folder ends up within its cap.
        """
        self._last_cleanup = now
        try:
            files = [LogFile(e.name, e.stat().st_size, datetime.fromtimestamp(e.stat().st_mtime))
                     for e in os.scandir(self.folder)
                     if e.is_file() and (e.name == LOG_NAME or is_backup(e.name))]
            for name in pick_deletions(files, now.replace(tzinfo=None)):
                os.unlink(self.folder / name)
            total = sum(e.stat().st_size for e in os.scandir(self.folder)
                        if e.is_file() and (e.name == LOG_NAME or is_backup(e.name)))
        except OSError:
            return False
        ok = total <= MAX_FOLDER_BYTES
        self._set_halt(not ok)
        return ok

    def retry(self) -> bool:
        """Run cleanup again after a halt; returns True when work can go on."""
        return self.cleanup(self._clock())

    def _set_halt(self, halted: bool) -> None:
        if halted != self.halted:
            self.halted = halted
            self._on_halt(halted)


def setup_logging(folder: Path, debug: bool, on_halt: Callable[[bool], None]) -> tuple[logging.Logger, JsonFileHandler]:
    """Shell: create the app logger.

    Args:
        folder: The log folder.
        debug: Start at debug level instead of info.
        on_halt: Called when the logs fill up or recover.
    """
    logger = logging.getLogger(PROGRAM)
    logger.handlers.clear()
    logger.propagate = False
    handler = JsonFileHandler(folder, lambda: datetime.now().astimezone(), on_halt)
    logger.addHandler(handler)
    logger.setLevel(logging.DEBUG if debug else logging.INFO)
    handler.cleanup(datetime.now().astimezone())
    return logger, handler


def log_event(logger: logging.Logger, level: int, ev: str, msg: str, **fields: object) -> None:
    """Shell: log one event from the spec's event table.

    Args:
        logger: The app logger.
        level: A `logging` level.
        ev: The dotted event name.
        msg: A short sentence.
        fields: Extra flat fields, such as ``reason``.
    """
    if logger.isEnabledFor(level):
        logger.log(level, msg, extra={"ev": ev, "fields": fields})
