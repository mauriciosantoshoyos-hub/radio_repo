"""Build the bytes to write: the user's edits on top of the radio's own memory.

The app only owns the bits it knows (channels, names and the Settings
table). Every other bit, such as squelch calibration and unknown bytes,
is taken from what the radio holds right now. So writing a new file, or a
file from another radio, can't overwrite this radio's calibration.
See spec: Write, Merged Write.
"""

from __future__ import annotations

from . import layout
from .settings import (SPECS, BandLimit, Choice, Digits, DtmfCode, FmPreset,
                       Number, Spec, Switch, Text)


def _spec_mask(spec: Spec) -> tuple[tuple[int, int], ...]:
    """Return (address, bit mask) pairs a setting owns."""
    if isinstance(spec, (Choice, Number, Switch)):
        return ((spec.offset, ((1 << spec.width) - 1) << spec.shift & 0xFF),)
    if isinstance(spec, Text):
        return () if spec.read_only else tuple((spec.offset + i, 0xFF) for i in range(spec.length))
    if isinstance(spec, Digits):
        return tuple((spec.offset + i, 0xFF) for i in range(spec.length))
    if isinstance(spec, BandLimit):
        return ((spec.offset, 0xFF), (spec.offset + 1, 0xFF))
    if isinstance(spec, DtmfCode):
        return tuple((spec.offset + i, 0xFF) for i in range(layout.DTMF_CODE_LENGTH))
    assert isinstance(spec, FmPreset)
    return ((spec.offset, 0xFF), (spec.offset + 1, 0xFF))


def owned_mask() -> bytes:
    """Return a 0x2000-byte mask: 1 bits are the ones this app edits.

    Channel records and name records are owned whole, because CHIRP also
    rewrites them whole.
    """
    mask = bytearray(layout.MEMORY_SIZE)
    for i in range(layout.CHANNEL_COUNT * layout.CHANNEL_SIZE):
        mask[layout.CHANNEL_BASE + i] = 0xFF
    for i in range(layout.CHANNEL_COUNT * layout.NAME_SIZE):
        mask[layout.NAME_BASE + i] = 0xFF
    for spec in SPECS:
        for address, bits in _spec_mask(spec):
            mask[address] |= bits
    return bytes(mask)


def merge_for_write(edited: bytes, radio: bytes, mask: bytes) -> bytes:
    """Return the memory to write: owned bits from ``edited``, the rest from ``radio``.

    Args:
        edited: The user's Image memory.
        radio: What the radio holds now, read just before writing.
        mask: Which bits the app owns, from `owned_mask`.
    """
    return bytes((e & m) | (r & ~m & 0xFF) for e, r, m in zip(edited, radio, mask))
