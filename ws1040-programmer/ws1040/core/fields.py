"""One generic codec for every setting: a Field says where a value lives and how.

The same Field type describes General Configuration settings (offsets into the
image) and object settings (offsets into one object's record stream), so the
window can build any form from a tuple of Fields (see spec: Editing model).
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Union

from ws1040.core.image import le, put, u16, u24
from ws1040.core.result import Err, Result

FieldValue = Union[int, bool, str]


class Kind(Enum):
    """How a Field's bytes are read."""

    U8 = "u8"
    U16 = "u16"
    U24 = "u24"
    FLAG = "flag"  # one bit (or a group read as all-or-nothing) inside a byte
    BITS = "bits"  # a small number packed inside a byte under a mask
    TEXT = "text"  # fixed-width, space-padded ASCII
    FREQ = "freq"  # LE24 in 625 Hz steps, shown in MHz
    HEX16 = "hex16"  # LE16 entered and shown as four hex digits


@dataclass(frozen=True, slots=True)
class Field:
    """Where one setting lives and what it may hold.

    Attributes:
        key: Stable identifier used by the window and the tests.
        label: What the window shows.
        offset: Byte offset into the buffer the Field is read from.
        kind: How the bytes are read.
        mask: For FLAG and BITS, which bits of the byte hold the value.
        lo: Smallest allowed number (for numeric kinds and BITS).
        hi: Largest allowed number; 0 means "derive from the width or mask".
        length: For TEXT, how many characters.
        choices: For BITS or U8 shown as a dropdown, the label of each value.
        inverted: For FLAG, True when a clear bit means "on".
        scale: The window shows the raw number times this (0.1 for tenths).
        unit: Text shown after the number, such as "s" or "ms".
        help: One sentence for a tooltip.
    """

    key: str
    label: str
    offset: int
    kind: Kind
    mask: int = 0xFF
    lo: int = 0
    hi: int = 0
    length: int = 0
    choices: tuple[str, ...] = ()
    inverted: bool = False
    scale: float = 1.0
    unit: str = ""
    help: str = ""


def shift_of(mask: int) -> int:
    """Return how far a mask's lowest set bit is from bit 0.

    Args:
        mask: A non-zero bit mask.
    """
    return (mask & -mask).bit_length() - 1


def max_of(field: Field) -> int:
    """Return the largest number a Field may hold.

    Args:
        field: The Field to measure.
    """
    if field.hi:
        return field.hi
    if field.choices:
        return len(field.choices) - 1
    widths = {Kind.U8: 0xFF, Kind.U16: 0xFFFF, Kind.U24: 0xFFFFFF, Kind.HEX16: 0xFFFF}
    if field.kind is Kind.BITS:
        return field.mask >> shift_of(field.mask)
    return widths.get(field.kind, 0xFFFFFF)


def decode_text(raw: bytes) -> str:
    """Return the text of a space-padded field, cut at the first NUL.

    Args:
        raw: The field's bytes.
    """
    cut = raw.split(b"\x00", 1)[0]
    return "".join(chr(b) if 32 <= b < 127 else "?" for b in cut).rstrip()


def encode_text(text: str, length: int) -> Result[bytes]:
    """Return text padded with spaces to length, or an Err.

    Args:
        text: What the person typed.
        length: The field width in characters.

    Returns:
        The bytes, or an Err of kind ``too_long`` or ``bad_char``.
    """
    if len(text) > length:
        return Err("too_long", f"At most {length} characters fit here.")
    if any(not 32 <= ord(c) < 127 for c in text):
        return Err("bad_char", "Only plain letters, digits and punctuation fit on the screen.")
    return text.ljust(length).encode("ascii")


def read_field(buf: bytes, field: Field) -> FieldValue:
    """Return a Field's current value.

    Args:
        buf: The image or record stream the Field's offset points into.
        field: Which setting to read.

    Returns:
        A bool for FLAG, a str for TEXT, otherwise an int (FREQ in 625 Hz steps).
    """
    kind = field.kind
    if kind is Kind.FLAG:
        return bool(buf[field.offset] & field.mask) != field.inverted
    if kind is Kind.BITS:
        return (buf[field.offset] & field.mask) >> shift_of(field.mask)
    if kind is Kind.TEXT:
        return decode_text(buf[field.offset : field.offset + field.length])
    if kind in (Kind.U16, Kind.HEX16):
        return u16(buf, field.offset)
    if kind in (Kind.U24, Kind.FREQ):
        return u24(buf, field.offset)
    return buf[field.offset]


def write_field(buf: bytes, field: Field, value: FieldValue) -> Result[bytes]:
    """Return a copy of buf with a Field set to value.

    Args:
        buf: The image or record stream to change.
        field: Which setting to write.
        value: The new value, of the type read_field returns for this Field.

    Returns:
        The changed copy, or an Err of kind ``out_of_range``, ``too_long``,
        ``bad_char`` or ``bad_type``. Bits outside the Field's mask are kept.
    """
    kind = field.kind
    if kind is Kind.FLAG:
        if not isinstance(value, bool):
            return Err("bad_type", f"{field.label} is on or off.")
        on = value != field.inverted
        byte = (buf[field.offset] | field.mask) if on else (buf[field.offset] & ~field.mask)
        return put(buf, field.offset, bytes((byte & 0xFF,)))
    if kind is Kind.TEXT:
        if not isinstance(value, str):
            return Err("bad_type", f"{field.label} is text.")
        raw = encode_text(value, field.length)
        return raw if isinstance(raw, Err) else put(buf, field.offset, raw)
    if isinstance(value, bool) or not isinstance(value, int):
        return Err("bad_type", f"{field.label} is a number.")
    if not field.lo <= value <= max_of(field):
        return Err("out_of_range", f"{field.label} must be {field.lo} to {max_of(field)}.")
    if kind is Kind.BITS:
        shift = shift_of(field.mask)
        byte = (buf[field.offset] & ~field.mask & 0xFF) | ((value << shift) & field.mask)
        return put(buf, field.offset, bytes((byte,)))
    widths = {Kind.U8: 1, Kind.U16: 2, Kind.HEX16: 2, Kind.U24: 3, Kind.FREQ: 3}
    return put(buf, field.offset, le(value, widths[kind]))


def read_all(buf: bytes, fields: tuple[Field, ...]) -> dict[str, FieldValue]:
    """Return every Field's value, keyed by Field.key.

    Args:
        buf: The buffer the Fields point into.
        fields: The Fields to read.
    """
    return {f.key: read_field(buf, f) for f in fields}


def by_key(fields: tuple[Field, ...], key: str) -> Field:
    """Return the Field with a given key.

    Args:
        fields: Where to look.
        key: The Field.key wanted; a missing key is a bug.
    """
    return next(f for f in fields if f.key == key)
