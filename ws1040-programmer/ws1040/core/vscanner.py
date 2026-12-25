"""V-Scanner folders: 21 saved copies of the scanner's memory (see spec: V-Scanner).

A folder holds a 26-byte header and three parts of the image, leaving out the
unused gaps. Layout from USB captures recorded in OpenPSR's protocol notes.
"""

from __future__ import annotations

from dataclasses import dataclass

from ws1040.core.fields import decode_text, encode_text
from ws1040.core.image import IMAGE_SIZE, SIGNATURE, le, u16
from ws1040.core.result import Err, Result
from ws1040.core.wire import frame

FOLDER_COUNT = 21
HEADER_LEN = 26
PARTS = ((0x0002, 0x06FD), (0x0980, 0x17F8), (0x1800, IMAGE_SIZE))
FOLDER_LEN = HEADER_LEN + sum(b - a for a, b in PARTS)  # 64,781
WRITER_CODE = 0x11  # what the vendor editor writes; the scanner itself writes 0x28


def folder_letter(n: int) -> int:
    """Return the byte that names folder n in commands ('0' + n).

    Args:
        n: 0..20.
    """
    return 0x30 + n


def build_header(name: str) -> Result[bytes]:
    """Return a folder header for a name.

    Args:
        name: Up to 16 characters.
    """
    raw = encode_text(name, 16)
    if isinstance(raw, Err):
        return raw
    # The three part lengths as the scanner records them (the first stops before the checksum).
    lengths = le(0x06FB, 2) + le(0x0E78, 2) + le(0xE780, 2)
    body = bytes((WRITER_CODE, 0xFF)) + raw + lengths
    return body + le(sum(body) & 0xFFFF, 2)


@dataclass(frozen=True, slots=True)
class FolderInfo:
    """What a folder's header says.

    Attributes:
        number: 0..20.
        empty: True when the folder holds nothing (all FF).
        name: The folder's name.
        valid: True when the header's check word matches.
    """

    number: int
    empty: bool
    name: str
    valid: bool


def parse_header(number: int, header: bytes) -> FolderInfo:
    """Decode a folder header.

    Args:
        number: Which folder it came from.
        header: The 26 header bytes.
    """
    if header == b"\xff" * HEADER_LEN:
        return FolderInfo(number, True, "", True)
    valid = u16(header, 24) == sum(header[:24]) & 0xFFFF
    return FolderInfo(number, False, decode_text(header[2:18]), valid)


def image_to_folder(image: bytes, name: str) -> Result[bytes]:
    """Return the 64,781 bytes to write into a folder.

    Args:
        image: A whole image.
        name: The folder's name.
    """
    header = build_header(name)
    if isinstance(header, Err):
        return header
    return header + b"".join(image[a:b] for a, b in PARTS)


def folder_to_image(folder: bytes) -> Result[bytes]:
    """Rebuild an image from a folder's bytes, zero-filling the gaps as the vendor editor does.

    Args:
        folder: The 64,781 bytes read from a folder.
    """
    if len(folder) < FOLDER_LEN:
        return Err("short_folder", "The folder read was cut short.")
    image = bytearray(IMAGE_SIZE)  # local scratch, returned as bytes
    image[0:2] = SIGNATURE
    pos = HEADER_LEN
    for a, b in PARTS:
        image[a:b] = folder[pos : pos + (b - a)]
        pos += b - a
    return bytes(image)


def enter_commands() -> tuple[bytes, bytes, bytes]:
    """Return the sends that open V-Scanner mode: C 00, Z 01, then ENQ (answered ACK)."""
    return frame(ord("C"), b"\x00"), frame(ord("Z"), b"\x01"), b"\x05"


def leave_command() -> bytes:
    """Return the Z 00 command that leaves V-Scanner mode."""
    return frame(ord("Z"), b"\x00")


def read_command(n: int, address: int, length: int) -> bytes:
    """Return a folder read command.

    Args:
        n: Folder 0..20.
        address: Where in the folder to start.
        length: How many bytes.
    """
    return frame(ord("R"), bytes((folder_letter(n),)) + address.to_bytes(2, "big") + length.to_bytes(2, "big"))


def write_command(n: int, length: int) -> bytes:
    """Return a folder write command (the data frame follows after an ACK).

    Args:
        n: Folder 0..20.
        length: How many bytes will follow.
    """
    return frame(ord("W"), bytes((folder_letter(n),)) + length.to_bytes(2, "big"))


def erase_command(n: int) -> bytes:
    """Return a folder erase command.

    Args:
        n: Folder 0..20.
    """
    return frame(ord("E"), bytes((folder_letter(n),)))
