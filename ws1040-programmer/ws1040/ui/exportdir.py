"""Where save and export dialogs start: the app's exports folder (see spec: Settings and saved files).

Shell: reads the environment and the file system, and remembers the folder the
user last saved to under the `export_dir` setting (separate from Open's `last_dir`).
"""

from __future__ import annotations

import os
from pathlib import Path

from PySide6.QtCore import QSettings

from ws1040.core.files import EXPORT_ENV, export_folder


def app_settings() -> QSettings:
    """Return the app's remembered choices (the same store app.py opens)."""
    return QSettings(QSettings.Format.IniFormat, QSettings.Scope.UserScope,
                     "ws1040-programmer", "ws1040-programmer")


def checkout_app_dir() -> Path | None:
    """Return the ws1040-programmer folder when the code runs from a git checkout, else None."""
    app_dir = Path(__file__).resolve().parents[2]
    in_checkout = (app_dir / "pyproject.toml").exists() and (app_dir.parent / ".git").exists()
    return app_dir if in_checkout else None


def default_export_dir() -> Path:
    """Return the app's exports folder, creating it on first use."""
    data_home = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    folder = export_folder(os.environ.get(EXPORT_ENV, ""), checkout_app_dir(), data_home)
    try:
        folder.mkdir(parents=True, exist_ok=True)
    except OSError:
        return Path.home()  # read-only place: let the dialog start somewhere usable
    return folder


def save_path(settings: QSettings, name: str) -> str:
    """Return the path a save dialog should suggest: the export folder plus a name.

    Args:
        settings: Remembered choices; `export_dir` is the folder last saved to.
        name: The file name to suggest.
    """
    remembered = str(settings.value("export_dir", ""))
    folder = Path(remembered) if remembered and Path(remembered).is_dir() else default_export_dir()
    return str(folder / name)


def remember(settings: QSettings, path: str) -> None:
    """Remember the folder of a file the user just saved, for the next save dialog.

    Args:
        settings: Remembered choices.
        path: The saved file's path.
    """
    settings.setValue("export_dir", str(Path(path).parent))
