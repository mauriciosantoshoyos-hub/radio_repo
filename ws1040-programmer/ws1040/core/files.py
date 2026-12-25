"""Memory files: plain images (.img) and PSREdit500 block streams (.bin) (see spec: Files)."""

from __future__ import annotations

import re
from datetime import datetime
from enum import Enum
from pathlib import Path

from ws1040.core.image import IMAGE_SIZE, validate_image
from ws1040.core.result import Err, Result
from ws1040.core.vscanner import FOLDER_LEN, folder_to_image
from ws1040.core.wire import STREAM_SIZE, image_to_stream, stream_to_image


class FileFormat(Enum):
    """How an image is laid out in a file."""

    IMAGE = "img"  # the 65,408 bytes as they are
    STREAM = "bin"  # 511 framed blocks, as PSREdit500 saves


def decode_file(raw: bytes) -> Result[tuple[bytes, FileFormat]]:
    """Return the image held in a file's bytes and the format it was in.

    Args:
        raw: The whole file. Its size decides the format: 65,408 bytes is a plain
            image, 67,452 a block stream, 64,781 a saved V-Scanner folder.
    """
    if len(raw) == IMAGE_SIZE:
        image = validate_image(raw)
        return image if isinstance(image, Err) else (image, FileFormat.IMAGE)
    if len(raw) == STREAM_SIZE:
        image = stream_to_image(raw)
        return image if isinstance(image, Err) else (image, FileFormat.STREAM)
    if len(raw) == FOLDER_LEN:
        image = folder_to_image(raw)
        return image if isinstance(image, Err) else (image, FileFormat.IMAGE)
    return Err(
        "unknown_file",
        f"This file is {len(raw):,} bytes. Expected a {IMAGE_SIZE:,}-byte image "
        f"or a {STREAM_SIZE:,}-byte PSREdit500 .bin file.",
    )


def encode_file(image: bytes, fmt: FileFormat) -> bytes:
    """Return the bytes to save for an image.

    Args:
        image: A whole image.
        fmt: The layout wanted.
    """
    return image_to_stream(image) if fmt is FileFormat.STREAM else image


def format_for_name(name: str) -> FileFormat:
    """Return the format a file name asks for (.bin means a block stream).

    Args:
        name: A file name or path.
    """
    return FileFormat.STREAM if name.lower().endswith(".bin") else FileFormat.IMAGE


def stamped_name(now: datetime, name: str, taken: frozenset[str] = frozenset()) -> str:
    """Return a file name that leads with an ISO 8601 basic local timestamp.

    Args:
        now: The local time to stamp.
        name: What follows the stamp, such as "ws1040-backup.img".
        taken: Names already in the folder; a clash adds -2, -3 after the stamp.

    Returns:
        A name like "2026-12-25T093000-ws1040-backup.img".
    """
    stamp = now.strftime("%Y-%m-%dT%H%M%S")
    candidate = f"{stamp}-{name}"
    n = 2
    while candidate in taken:
        candidate = f"{stamp}-{n}-{name}"
        n += 1
    return candidate


# A timestamp-first prefix as stamped_name writes it, with or without a clash number.
_STAMP = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{6}(?:-\d+)?-")


def restamped_name(now: datetime, name: str) -> str:
    """Return a name with a fresh timestamp in front, replacing an old one if present.

    Used to suggest a name in save dialogs, so a second export or Save as of
    "2026-12-24T080000-channels.csv" becomes "<now>-channels.csv", not a double stamp.

    Args:
        now: The local time to stamp.
        name: The plain or already-stamped name, such as "channels.csv".
    """
    return stamped_name(now, _STAMP.sub("", name, count=1))


def safe_name_part(text: str, fallback: str) -> str:
    """Return text made safe to use inside a file name: letters, digits and dashes.

    Args:
        text: Free text such as a trunking system's name.
        fallback: What to use when nothing usable is left.
    """
    part = re.sub(r"[^A-Za-z0-9]+", "-", text).strip("-").lower()
    return part or fallback


#: Environment variable start.scm sets to the checkout's ws1040-programmer/exports folder.
EXPORT_ENV = "WS1040_EXPORT_DIR"


def export_folder(env_value: str, app_dir: Path | None, data_home: Path) -> Path:
    """Return the folder exports and saves go to unless the user picks another.

    Kept inside the app's folder of the git checkout (ignored by git) when the app
    knows where that is, so exports stay tidy and out of the repo history.

    Args:
        env_value: The value of `EXPORT_ENV` ("" when unset); set by start.scm.
        app_dir: The ws1040-programmer folder of a git checkout the code runs from,
            or None when running from an installed build.
        data_home: The XDG data folder, used when neither of the above is known.
    """
    if env_value:
        return Path(env_value)
    if app_dir is not None:
        return app_dir / "exports"
    return data_home / "ws1040-programmer" / "exports"
