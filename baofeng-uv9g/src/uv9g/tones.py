"""CTCSS and DCS tones: the values and how the radio stores them.

A channel has a TX Tone and an RX Tone. Each is either No Tone, a CTCSS
tone in tenths of a hertz, or a DCS code with a polarity.
See spec: Memory Map, tone field.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Union

from .result import Err, Result

#: The 50 standard CTCSS tones in hertz.
CTCSS_TONES: tuple[float, ...] = (
    67.0, 69.3, 71.9, 74.4, 77.0, 79.7, 82.5, 85.4, 88.5, 91.5,
    94.8, 97.4, 100.0, 103.5, 107.2, 110.9, 114.8, 118.8, 123.0, 127.3,
    131.8, 136.5, 141.3, 146.2, 151.4, 156.7, 159.8, 162.2, 165.5, 167.9,
    171.3, 173.8, 177.3, 179.9, 183.5, 186.2, 189.9, 192.8, 196.6, 199.5,
    203.5, 206.5, 210.7, 218.1, 225.7, 229.1, 233.6, 241.8, 250.3, 254.1,
)

#: The DCS codes the radio knows, in the order its tone field counts them.
#: The 104 standard codes plus 645, sorted (same list as CHIRP's driver).
DCS_CODES: tuple[int, ...] = tuple(sorted((
    23, 25, 26, 31, 32, 36, 43, 47, 51, 53, 54, 65, 71, 72, 73, 74,
    114, 115, 116, 122, 125, 131, 132, 134, 143, 145, 152, 155, 156, 162,
    165, 172, 174, 205, 212, 223, 225, 226, 243, 244, 245, 246, 251, 252,
    255, 261, 263, 265, 266, 271, 274, 306, 311, 315, 325, 331, 332, 343,
    346, 351, 356, 364, 365, 371, 411, 412, 413, 423, 431, 432, 445, 446,
    452, 454, 455, 462, 464, 465, 466, 503, 506, 516, 523, 526, 532, 546,
    565, 606, 612, 624, 627, 631, 632, 654, 662, 664, 703, 712, 723, 731,
    732, 734, 743, 754, 645,
)))

# Raw values below this are DCS; at or above it they are CTCSS tenths.
_CTCSS_MIN_RAW = 0x0258
# Inverted DCS codes are stored as index + this value.
_DCS_INVERTED_BASE = 0x6A


@dataclass(frozen=True, slots=True)
class NoTone:
    """No tone is sent or required."""


@dataclass(frozen=True, slots=True)
class Ctcss:
    """A CTCSS tone.

    Attributes:
        tenths: The tone in tenths of a hertz, for example 885 for 88.5 Hz.
    """

    tenths: int


@dataclass(frozen=True, slots=True)
class Dcs:
    """A DCS code.

    Attributes:
        code: The octal-looking code as a decimal number, for example 23.
        inverted: True for the inverted (I) polarity, False for normal (N).
    """

    code: int
    inverted: bool = False


Tone = Union[NoTone, Ctcss, Dcs]


def decode_tone(raw: int) -> Result[Tone]:
    """Turn the 16-bit tone field into a Tone.

    Args:
        raw: The little-endian 16-bit value read from the Image.

    Returns:
        The Tone, or ``Err("bad_tone")`` for a DCS index the radio does not have.
    """
    if raw in (0, 0xFFFF):
        return NoTone()
    if raw >= _CTCSS_MIN_RAW:
        return Ctcss(raw)
    inverted = raw >= _DCS_INVERTED_BASE
    index = raw - _DCS_INVERTED_BASE if inverted else raw - 1
    if not 0 <= index < len(DCS_CODES):
        return Err("bad_tone", f"Tone value {raw:04X} is not a known DCS code.")
    return Dcs(DCS_CODES[index], inverted)


def encode_tone(tone: Tone) -> Result[int]:
    """Turn a Tone into the 16-bit tone field value.

    Args:
        tone: The Tone to store.

    Returns:
        The raw value, or an Err when the CTCSS value or DCS code can't be stored.
    """
    if isinstance(tone, NoTone):
        return 0
    if isinstance(tone, Ctcss):
        if not _CTCSS_MIN_RAW <= tone.tenths <= 3000:
            return Err("bad_tone", "CTCSS tones must be from 60.0 to 300.0 Hz.")
        return tone.tenths
    if tone.code not in DCS_CODES:
        return Err("bad_tone", f"DCS code {tone.code:03d} is not one this radio has.")
    index = DCS_CODES.index(tone.code)
    return index + (_DCS_INVERTED_BASE if tone.inverted else 1)


def tone_label(tone: Tone) -> str:
    """Return a short label for a Tone, such as ``88.5`` or ``D023N``.

    Args:
        tone: The Tone to show.
    """
    if isinstance(tone, NoTone):
        return ""
    if isinstance(tone, Ctcss):
        return f"{tone.tenths / 10:.1f}"
    return f"D{tone.code:03d}{'I' if tone.inverted else 'N'}"


def parse_tone_label(text: str) -> Result[Tone]:
    """Parse a label made by `tone_label`, or a plain number like ``100``.

    Args:
        text: What the user typed or what a file held. Empty means No Tone.

    Returns:
        The Tone, or ``Err("bad_tone")``.
    """
    cleaned = text.strip().upper()
    if cleaned in ("", "OFF", "NONE"):
        return NoTone()
    if cleaned.startswith("D"):
        body = cleaned[1:]
        inverted = body.endswith(("I", "R"))
        digits = body.rstrip("NIR")
        if not digits.isdigit():
            return Err("bad_tone", f"'{text}' is not a DCS code like D023N.")
        code = int(digits)
        if code not in DCS_CODES:
            return Err("bad_tone", f"DCS code {code:03d} is not one this radio has.")
        return Dcs(code, inverted)
    try:
        hertz = float(cleaned)
    except ValueError:
        return Err("bad_tone", f"'{text}' is not a tone like 88.5 or D023N.")
    tenths = round(hertz * 10)
    if not 600 <= tenths <= 3000:
        return Err("bad_tone", "CTCSS tones must be from 60.0 to 300.0 Hz.")
    return Ctcss(tenths)


def is_standard_ctcss(tone: Ctcss) -> bool:
    """Return True when a CTCSS tone is one of the 50 standard tones.

    Args:
        tone: The tone to check.
    """
    return any(round(t * 10) == tone.tenths for t in CTCSS_TONES)
