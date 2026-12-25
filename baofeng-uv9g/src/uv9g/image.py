"""Images and Image Files.

An Image is the radio's 0x2000 bytes of memory plus the 8-byte ident the
radio sent. Image Files use CHIRP's ``.img`` layout, so CHIRP can open
what this app saves and this app can open what CHIRP saves:

    memory (0x2000) + ident (8) + b"\\x00\\xffchirp\\xeeimg\\x00\\x01" + base64(JSON)

See spec: Image Files.
"""

from __future__ import annotations

import base64
import json
from dataclasses import dataclass

from . import layout
from .result import Err, Result

MODEL = "UV-9G"
VENDOR = "Baofeng"
APP_VERSION = "1.0.0"
_CHIRP_MAGIC = b"\x00\xffchirp\xeeimg\x00\x01"
#: The ident a fresh Image gets before any radio was read.
DEFAULT_IDENT = b"\xaa\x44\x46\x04\x00\x04\x70\xdd"


@dataclass(frozen=True, slots=True)
class Image:
    """A full copy of the radio's memory.

    Attributes:
        memory: Exactly 0x2000 bytes, in radio address order.
        ident: The 8-byte reply the radio sent on entering Clone Mode.
    """

    memory: bytes
    ident: bytes = DEFAULT_IDENT


def parse_image_file(data: bytes) -> Result[Image]:
    """Read the bytes of an Image File.

    Accepts CHIRP ``.img`` files (with or without CHIRP's metadata) and
    plain 0x2000-byte memory dumps.

    Args:
        data: The whole file.

    Returns:
        The Image, or an Err saying why the file isn't a UV-9G image.
    """
    if len(data) < layout.MEMORY_SIZE:
        return Err("too_short", "The file is smaller than a UV-9G memory image.")
    meta_at = data.find(_CHIRP_MAGIC, layout.MEMORY_SIZE)
    body = data if meta_at < 0 else data[:meta_at]
    if meta_at >= 0:
        meta = _parse_meta(data[meta_at + len(_CHIRP_MAGIC):])
        if isinstance(meta, Err):
            return meta
        model = str(meta.get("model", ""))
        if model and model != MODEL:
            return Err("wrong_model", f"This image is for a {meta.get('vendor', '')} {model}, not a UV-9G.".replace("  ", " "))
    if len(body) not in (layout.MEMORY_SIZE, layout.MEMORY_SIZE + layout.IDENT_SIZE):
        return Err("wrong_size", f"A UV-9G image is 8192 or 8200 bytes, this one is {len(body)}.")
    memory = body[:layout.MEMORY_SIZE]
    ident = body[layout.MEMORY_SIZE:] or DEFAULT_IDENT
    return Image(memory, ident)


def _parse_meta(blob: bytes) -> Result[dict[str, object]]:
    try:
        decoded = json.loads(base64.b64decode(blob, validate=False))
    except (ValueError, json.JSONDecodeError):
        return Err("bad_metadata", "The CHIRP information at the end of the file is damaged.")
    if not isinstance(decoded, dict):
        return Err("bad_metadata", "The CHIRP information at the end of the file is damaged.")
    return {str(k): v for k, v in decoded.items()}


def image_file_bytes(image: Image) -> bytes:
    """Return the bytes of a CHIRP-compatible Image File.

    Args:
        image: The Image to save.
    """
    meta = {
        "vendor": VENDOR,
        "model": MODEL,
        "chirp_version": f"uv9g-programmer-{APP_VERSION}",
        "rclass": "UV9G",
        "variant": "",
    }
    blob = base64.b64encode(json.dumps(meta).encode("utf-8"))
    return image.memory + image.ident + _CHIRP_MAGIC + blob


def blank_image() -> Image:
    """Return an Image with no channels and the sample radio's settings.

    New documents start from this, so a fresh file has sensible settings
    even before a radio was read. Channels are all empty.
    """
    return Image(_BLANK_MEMORY)


def _blank_memory() -> bytes:
    memory = bytearray(b"\xff" * layout.MEMORY_SIZE)
    # Settings block (0x0E20..0x0E4D) from a factory UV-9G as recorded by CHIRP,
    # so a new file doesn't write garbage settings to a radio.
    memory[0x0E20:0x0E4E] = bytes.fromhex(
        "01010000000 10a0101030000000001 00"
        "00000000000101000000010000030102"
        "00000001050000010100 9f00010 0".replace(" ", "")
    )
    memory[0x0E76:0x0E78] = b"\x01\x01"
    memory[0x0F00:0x0F40] = bytes(0x40)
    memory[0x0F08:0x0F10] = bytes([1, 4, 6, 5, 2, 0, 0, 0])
    memory[0x0F28:0x0F30] = bytes([4, 6, 2, 5, 6, 2, 5, 0])
    memory[0x0F3A] = 0x01
    memory[0x0F4E:0x0F50] = (1000).to_bytes(2, "big")
    memory[0x1EE0:0x1EEE] = b"BAOFENG UV-9G "
    memory[0x1FC0:0x1FCA] = bytes.fromhex("01013601740104000520")
    return bytes(memory)


_BLANK_MEMORY = _blank_memory()
