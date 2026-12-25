"""The 65,408-byte memory image and its checksum (see spec: Memory image).

An image is plain immutable ``bytes``. Every change makes a new copy.
"""

from __future__ import annotations

from ws1040.core.result import Err, Result

IMAGE_SIZE = 65_408
SIGNATURE = b"\x01\x05"

# The General Configuration checksum covers 0x0000..0x06FA and lives at
# 0x06FB (LE16). The byte sum of the covered area plus the checksum is 5.
CHECKSUM_AT = 0x06FB
CHECKSUM_TARGET = 5

TABLE_AT = 0x0980
RECORDS_AT = 0x1800
RECORD_SIZE = 32
OBJECT_COUNT = 1852  # objects 0..1851; the last one ends exactly at 0xFF80


def compute_checksum(data: bytes) -> int:
    """Return the checksum the General Configuration area needs.

    Args:
        data: A whole image.
    """
    return (CHECKSUM_TARGET - sum(data[:CHECKSUM_AT])) & 0xFFFF


def stored_checksum(data: bytes) -> int:
    """Return the checksum stored in the image.

    Args:
        data: A whole image.
    """
    return data[CHECKSUM_AT] | (data[CHECKSUM_AT + 1] << 8)


def checksum_ok(data: bytes) -> bool:
    """Return True when the stored checksum matches the covered bytes.

    Args:
        data: A whole image.
    """
    return compute_checksum(data) == stored_checksum(data)


def with_checksum(data: bytes) -> bytes:
    """Return a copy of the image with its checksum refreshed.

    Args:
        data: A whole image, possibly edited in the checksummed area.
    """
    value = compute_checksum(data)
    return data[:CHECKSUM_AT] + bytes((value & 0xFF, value >> 8)) + data[CHECKSUM_AT + 2 :]


def validate_image(raw: bytes) -> Result[bytes]:
    """Check that raw bytes look like a memory image from this scanner family.

    Args:
        raw: Bytes read from a file or the scanner.

    Returns:
        The same bytes, or an Err of kind ``bad_size`` or ``bad_signature``.
    """
    if len(raw) != IMAGE_SIZE:
        return Err("bad_size", f"A memory image is {IMAGE_SIZE:,} bytes; this is {len(raw):,}.")
    if raw[:2] != SIGNATURE:
        return Err("bad_signature", "This does not start like a WS1040 memory image (01 05).")
    return bytes(raw)


def put(data: bytes, offset: int, value: bytes) -> bytes:
    """Return a copy of data with value written at offset.

    Args:
        data: Any byte buffer (an image or a record stream).
        offset: Where the new bytes start.
        value: The bytes to write; the buffer keeps its length.
    """
    if offset < 0 or offset + len(value) > len(data):
        raise IndexError("write outside the buffer")  # a bug: callers use fixed offsets
    return data[:offset] + value + data[offset + len(value) :]


def u16(data: bytes, offset: int) -> int:
    """Return the little-endian 16-bit value at offset.

    Args:
        data: Any byte buffer.
        offset: Where the value starts.
    """
    return data[offset] | (data[offset + 1] << 8)


def u24(data: bytes, offset: int) -> int:
    """Return the little-endian 24-bit value at offset.

    Args:
        data: Any byte buffer.
        offset: Where the value starts.
    """
    return data[offset] | (data[offset + 1] << 8) | (data[offset + 2] << 16)


def le(value: int, width: int) -> bytes:
    """Return value as little-endian bytes.

    Args:
        value: A non-negative integer that fits the width.
        width: How many bytes to produce.
    """
    return value.to_bytes(width, "little")


def diff_offsets(a: bytes, b: bytes) -> tuple[int, ...]:
    """Return the offsets where two equal-length buffers differ.

    Args:
        a: The first buffer, such as the image that was written.
        b: The second buffer, such as the image read back.
    """
    return tuple(i for i, (x, y) in enumerate(zip(a, b)) if x != y)
