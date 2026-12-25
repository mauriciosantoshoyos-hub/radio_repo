"""Where files live, how saved files are named, and Preferences.

Pure helpers decide paths, names and Preference values; the few
functions that touch the disk are marked "Shell". See spec: Settings and
Saved Files.
"""

from __future__ import annotations

import json
import os
import tempfile
from dataclasses import asdict, dataclass, fields, replace
from datetime import datetime
from pathlib import Path
from typing import Mapping, Optional, Sequence

from .result import Err, Result

APP_ID = "uv9g-programmer"
THEMES = ("light", "dark")
DEFAULT_FONT_PT = 11
MIN_FONT_PT = 7
MAX_FONT_PT = 28


@dataclass(frozen=True, slots=True)
class Paths:
    """Folders the app uses.

    Attributes:
        config: Holds prefs.json.
        data: Holds backups/.
        state: Holds the logs.
        exports: Where saves and exports go unless the user picks another folder.
    """

    config: Path
    data: Path
    state: Path
    exports: Path

    @property
    def prefs_file(self) -> Path:
        """The Preferences file."""
        return self.config / "prefs.json"

    @property
    def backups(self) -> Path:
        """The Backups folder."""
        return self.data / "backups"


#: Environment variable start.scm sets to the checkout's baofeng-uv9g/exports folder.
EXPORT_ENV = "UV9G_EXPORT_DIR"


def app_paths(env: Mapping[str, str], home: Path, app_dir: Optional[Path] = None) -> Paths:
    """Return the app's folders from XDG variables.

    Exports go to `EXPORT_ENV` when set (start.scm points it at the checkout's
    ignored exports folder), else to ``exports`` in the app folder of the checkout
    the code runs from, else to ``exports`` in the data folder.

    Args:
        env: Environment variables.
        home: The user's home folder, for the XDG defaults.
        app_dir: The baofeng-uv9g folder of the git checkout the code runs from, or
            None for an installed build.
    """
    def base(var: str, default: str) -> Path:
        value = env.get(var, "")
        return Path(value) if value and os.path.isabs(value) else home / default

    data = base("XDG_DATA_HOME", ".local/share") / APP_ID
    chosen = env.get(EXPORT_ENV, "")
    if chosen and os.path.isabs(chosen):
        exports = Path(chosen)
    else:
        exports = app_dir / "exports" if app_dir is not None else data / "exports"
    return Paths(
        config=base("XDG_CONFIG_HOME", ".config") / APP_ID,
        data=data,
        state=base("XDG_STATE_HOME", ".local/state") / APP_ID,
        exports=exports,
    )


def checkout_app_dir() -> Optional[Path]:
    """Return the baofeng-uv9g folder when the code runs from a git checkout, else None."""
    app_dir = Path(__file__).resolve().parents[2]
    in_checkout = (app_dir / "pyproject.toml").exists() and (app_dir.parent / ".git").exists()
    return app_dir if in_checkout else None


def stamp(now: datetime) -> str:
    """Return the file-name timestamp ``YYYY-MM-DDTHHMMSS`` (no colons).

    Args:
        now: Local time.
    """
    return now.strftime("%Y-%m-%dT%H%M%S")


def stamped_name(now: datetime, name: str, taken: Sequence[str]) -> str:
    """Return ``<timestamp>-<name>``, adding ``-2``, ``-3`` if that is taken.

    Args:
        now: Local time.
        name: The part after the timestamp, such as ``uv9g-read.img``.
        taken: File names already in the folder.
    """
    first = f"{stamp(now)}-{name}"
    if first not in taken:
        return first
    n = 2
    while f"{stamp(now)}-{n}-{name}" in taken:
        n += 1
    return f"{stamp(now)}-{n}-{name}"


@dataclass(frozen=True, slots=True)
class Prefs:
    """Preferences remembered between launches.

    Attributes:
        theme: ``light`` or ``dark``.
        font_pt: Base font size in points.
        port: Last serial device used, or empty.
        verify_after_write: Read back what was written.
        show_connect_steps: Show the cable steps before Read and Write.
        show_empty: Show empty slots in the channel table.
        last_dir: Folder of the last opened or saved file.
        export_dir: Folder the user last saved or exported to; empty means the exports folder.
        geometry: Window size and place, as Tk gives it.
        tutorial_offered: The first-launch offer to open the tutorial was shown.
    """

    theme: str = "dark"
    font_pt: int = DEFAULT_FONT_PT
    port: str = ""
    verify_after_write: bool = True
    show_connect_steps: bool = True
    show_empty: bool = True
    last_dir: str = ""
    export_dir: str = ""
    geometry: str = ""
    tutorial_offered: bool = False


def parse_prefs(text: str) -> Result[Prefs]:
    """Read Preferences from JSON text, keeping good fields and defaulting bad ones.

    Args:
        text: The file's contents.

    Returns:
        The Preferences, or ``Err("bad_prefs")`` when it isn't a JSON object.
    """
    try:
        raw = json.loads(text)
    except json.JSONDecodeError:
        return Err("bad_prefs", "The preferences file isn't valid JSON.")
    if not isinstance(raw, dict):
        return Err("bad_prefs", "The preferences file isn't a JSON object.")
    defaults = Prefs()
    values: dict[str, object] = {}
    for f in fields(Prefs):
        value = raw.get(f.name, getattr(defaults, f.name))
        default = getattr(defaults, f.name)
        values[f.name] = value if type(value) is type(default) else default
    prefs = Prefs(**values)  # type: ignore[arg-type]  # each value checked against its default's type above
    return clean_prefs(prefs)


def clean_prefs(prefs: Prefs) -> Prefs:
    """Return Preferences with out-of-range values put back in range.

    Args:
        prefs: Preferences that may hold odd values.
    """
    theme = prefs.theme if prefs.theme in THEMES else "dark"
    font = min(MAX_FONT_PT, max(MIN_FONT_PT, prefs.font_pt))
    return replace(prefs, theme=theme, font_pt=font)


def prefs_json(prefs: Prefs) -> str:
    """Return Preferences as pretty JSON.

    Args:
        prefs: The Preferences.
    """
    return json.dumps(asdict(prefs), indent=2, sort_keys=True) + "\n"


def change_font(prefs: Prefs, step: int) -> Prefs:
    """Return Preferences with the font one point bigger or smaller, or reset.

    Args:
        prefs: Current Preferences.
        step: +1, -1, or 0 to reset to the default size.
    """
    size = DEFAULT_FONT_PT if step == 0 else prefs.font_pt + step
    return clean_prefs(replace(prefs, font_pt=size))


# --- Shell: disk access ----------------------------------------------------


def write_atomic(path: Path, data: bytes) -> Result[str]:
    """Shell: write a file so a crash leaves the old or the new file, never half.

    Args:
        path: Where to write.
        data: The bytes.

    Returns:
        The path as text, or ``Err("write_failed")`` (for example a full disk).
    """
    try:
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".tmp-")
        try:
            with os.fdopen(fd, "wb") as handle:
                handle.write(data)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(tmp, path)
        except BaseException:
            os.unlink(tmp)
            raise
    except OSError as exc:
        return Err("write_failed", f"Couldn't save {path.name}: {exc.strerror or exc}.")
    return str(path)


def load_prefs(paths: Paths, now: datetime) -> tuple[Prefs, Optional[str]]:
    """Shell: load Preferences; a broken file is kept aside as a timestamped backup.

    Args:
        paths: The app's folders.
        now: Local time, for the backup's name.

    Returns:
        The Preferences and, when the file was broken, a note for the log.
    """
    try:
        text = paths.prefs_file.read_text(encoding="utf-8")
    except FileNotFoundError:
        return Prefs(), None
    except OSError as exc:
        return Prefs(), f"Couldn't read preferences: {exc.strerror}."
    parsed = parse_prefs(text)
    if not isinstance(parsed, Err):
        return parsed, None
    aside = paths.config / stamped_name(now, "prefs.json.bak", os.listdir(paths.config))
    try:
        os.replace(paths.prefs_file, aside)
    except OSError:
        pass  # The note below still tells the log; defaults are used either way.
    return Prefs(), f"{parsed.detail} Kept it as {aside.name} and used defaults."


def save_prefs(paths: Paths, prefs: Prefs) -> Result[str]:
    """Shell: save Preferences.

    Args:
        paths: The app's folders.
        prefs: What to save.
    """
    return write_atomic(paths.prefs_file, prefs_json(prefs).encode("utf-8"))


@dataclass(frozen=True, slots=True)
class BackupInfo:
    """A Backup file.

    Attributes:
        path: Full path.
        name: File name.
        size: Bytes.
    """

    path: str
    name: str
    size: int


def list_backups(paths: Paths) -> tuple[BackupInfo, ...]:
    """Shell: return Backups, newest first.

    Args:
        paths: The app's folders.
    """
    try:
        entries = [e for e in os.scandir(paths.backups) if e.is_file() and e.name.endswith(".img")]
    except OSError:
        return ()
    infos = [BackupInfo(e.path, e.name, e.stat().st_size) for e in entries]
    return tuple(sorted(infos, key=lambda b: b.name, reverse=True))


def save_backup(paths: Paths, now: datetime, kind: str, data: bytes) -> Result[str]:
    """Shell: save a Backup named ``<timestamp>-uv9g-<kind>.img``.

    Args:
        paths: The app's folders.
        now: Local time.
        kind: ``read`` or ``before-write``.
        data: The Image File bytes.

    Returns:
        The full path, or an Err.
    """
    try:
        taken = os.listdir(paths.backups)
    except FileNotFoundError:
        taken = []
    except OSError as exc:
        return Err("write_failed", f"Couldn't open the backups folder: {exc.strerror}.")
    name = stamped_name(now, f"uv9g-{kind}.img", taken)
    return write_atomic(paths.backups / name, data)
