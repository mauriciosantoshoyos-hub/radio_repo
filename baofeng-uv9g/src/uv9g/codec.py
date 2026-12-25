"""Low-level byte codecs used by the UV-9G Memory Map.

All functions are pure. Byte strings go in, plain values come out, and
"changing" an Image means building a new ``bytes`` value.
See spec: Memory Map.
"""

from __future__ import annotations

from .result import Err, Result


def lbcd_decode(raw: bytes) -> Result[int]:
    """Decode little-endian packed BCD (lowest digits in the first byte).

    Args:
        raw: The packed bytes, for example the four bytes of an RX frequency.

    Returns:
        The decimal number, or ``Err("bad_bcd")`` when a nibble is above 9.
    """
    value = 0
    for byte in reversed(raw):
        hi, lo = byte >> 4, byte & 0x0F
        if hi > 9 or lo > 9:
            return Err("bad_bcd", f"Byte {byte:02X} is not a decimal pair.")
        value = value * 100 + hi * 10 + lo
    return value


def lbcd_encode(value: int, length: int) -> bytes:
    """Encode a number as little-endian packed BCD.

    Args:
        value: A non-negative number that fits in ``2 * length`` digits.
        length: How many bytes to produce.

    Returns:
        The packed bytes, lowest digits first.
    """
    out = bytearray()
    rest = value
    for _ in range(length):
        pair = rest % 100
        out.append(((pair // 10) << 4) | (pair % 10))
        rest //= 100
    return bytes(out)


def bbcd_decode(raw: bytes) -> Result[int]:
    """Decode big-endian packed BCD (highest digits in the first byte).

    Args:
        raw: The packed bytes, for example a two-byte band limit.

    Returns:
        The decimal number, or ``Err("bad_bcd")``.
    """
    return lbcd_decode(bytes(reversed(raw)))


def bbcd_encode(value: int, length: int) -> bytes:
    """Encode a number as big-endian packed BCD.

    Args:
        value: A non-negative number that fits in ``2 * length`` digits.
        length: How many bytes to produce.
    """
    return bytes(reversed(lbcd_encode(value, length)))


def digits_decode(raw: bytes) -> Result[int]:
    """Decode one-digit-per-byte numbers, as the VFO frequency uses.

    Args:
        raw: Bytes holding 0 to 9 each, most significant first.

    Returns:
        The number, or ``Err("bad_digit")``.
    """
    value = 0
    for byte in raw:
        if byte > 9:
            return Err("bad_digit", f"Byte {byte:02X} is not a digit.")
        value = value * 10 + byte
    return value


def digits_encode(value: int, length: int) -> bytes:
    """Encode a number as one digit per byte, most significant first.

    Args:
        value: A non-negative number with at most ``length`` digits.
        length: How many bytes (digits) to produce.
    """
    text = str(value).rjust(length, "0")[-length:]
    return bytes(int(ch) for ch in text)


def replace_bytes(image: bytes, offset: int, new: bytes) -> bytes:
    """Return a copy of ``image`` with ``new`` written at ``offset``.

    Args:
        image: The bytes to copy.
        offset: Where the new bytes start.
        new: The bytes to put there; the length of ``image`` never changes.
    """
    return image[:offset] + new + image[offset + len(new):]


def get_bits(byte: int, shift: int, width: int) -> int:
    """Return ``width`` bits of ``byte`` starting ``shift`` bits from the right.

    Args:
        byte: The byte value.
        shift: Position of the lowest bit of the field (0 is the rightmost bit).
        width: Number of bits in the field.
    """
    return (byte >> shift) & ((1 << width) - 1)


def set_bits(byte: int, shift: int, width: int, value: int) -> int:
    """Return ``byte`` with one bit field replaced.

    Args:
        byte: The original byte value.
        shift: Position of the lowest bit of the field.
        width: Number of bits in the field.
        value: New field value; extra high bits are dropped.
    """
    mask = ((1 << width) - 1) << shift
    return (byte & ~mask & 0xFF) | ((value << shift) & mask)


def replace_bits(image: bytes, offset: int, shift: int, width: int,
                 value: int) -> bytes:
    """Return a copy of ``image`` with one bit field changed.

    Args:
        image: The bytes to copy.
        offset: Address of the byte that holds the field.
        shift: Position of the lowest bit of the field.
        width: Number of bits in the field.
        value: New field value.
    """
    return replace_bytes(image, offset,
                         bytes([set_bits(image[offset], shift, width, value)]))
