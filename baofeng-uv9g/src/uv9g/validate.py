"""Checks: advice about channels that the radio would accept but may not suit.

Hard limits (what can't be stored at all) are enforced when editing, in
`uv9g.channel.check_channel`. These Checks are softer and never block a
Write. See spec: Checks.
"""

from __future__ import annotations

import enum
from dataclasses import dataclass
from typing import Sequence

from . import bandplan
from .channel import BadSlot, Channel, Power, Slot, format_mhz
from .result import Err
from .settings import SPEC_BY_KEY, read_setting
from .tones import Ctcss, is_standard_ctcss


class Severity(enum.Enum):
    """How much a Check matters."""

    ERROR = "error"
    WARNING = "warning"
    NOTE = "note"


@dataclass(frozen=True, slots=True)
class Issue:
    """One finding from the Checks.

    Attributes:
        slot: The channel slot, 0 to 127.
        severity: How much it matters.
        text: One plain sentence.
    """

    slot: int
    severity: Severity
    text: str


@dataclass(frozen=True, slots=True)
class BandLimits:
    """The radio's own band edges from its settings, in hertz.

    Attributes:
        vhf: (low, high) VHF edge.
        uhf: (low, high) UHF edge.
    """

    vhf: tuple[int, int]
    uhf: tuple[int, int]


def band_limits(memory: bytes) -> BandLimits:
    """Read the band edges stored in the radio's memory.

    Args:
        memory: The 0x2000-byte memory.

    Returns:
        The limits; unreadable edges fall back to 136–174 and 400–520 MHz.
    """
    def mhz(key: str, default: int) -> int:
        value = read_setting(memory, SPEC_BY_KEY[key])
        return value * 1_000_000 if isinstance(value, int) and not isinstance(value, Err) else default

    return BandLimits(
        vhf=(mhz("vhf_low", 136_000_000), mhz("vhf_high", 174_000_000) + 999_999),
        uhf=(mhz("uhf_low", 400_000_000), mhz("uhf_high", 520_000_000) + 999_999),
    )


def _inside(hz: int, limits: BandLimits) -> bool:
    return any(lo <= hz <= hi for lo, hi in (limits.vhf, limits.uhf))


def check_channel_advice(index: int, ch: Channel, limits: BandLimits) -> tuple[Issue, ...]:
    """Return the Checks for one channel.

    Args:
        index: Slot number.
        ch: The channel.
        limits: The radio's band edges.
    """
    found: list[Issue] = []
    if not _inside(ch.rx_hz, limits):
        found.append(Issue(index, Severity.WARNING,
                           f"RX {format_mhz(ch.rx_hz, 4)} MHz is outside this radio's band limits."))
    if ch.tx_hz is not None:
        if not _inside(ch.tx_hz, limits):
            found.append(Issue(index, Severity.WARNING,
                               f"TX {format_mhz(ch.tx_hz, 4)} MHz is outside this radio's band limits."))
        if ch.tx_hz in bandplan.GMRS_467_INTERSTITIAL and (ch.wide or ch.power is not Power.LOW):
            found.append(Issue(index, Severity.WARNING,
                               "GMRS 8–14 must be narrow FM at 0.5 W (Low)."))
        if ch.tx_hz not in bandplan.GMRS_TX:
            found.append(Issue(index, Severity.WARNING,
                               "Transmits outside GMRS: a GMRS license doesn't allow that "
                               "(47 CFR 95.1761, 95.1763). Set TX off unless you hold another license."))
    for label, tone in (("TX", ch.tx_tone), ("RX", ch.rx_tone)):
        if isinstance(tone, Ctcss) and not is_standard_ctcss(tone):
            found.append(Issue(index, Severity.WARNING,
                               f"{label} tone {tone.tenths / 10:.1f} Hz isn't a standard CTCSS tone."))
    return tuple(found)


def check_all(slots: Sequence[Slot], memory: bytes) -> tuple[Issue, ...]:
    """Return the Checks for every slot.

    Args:
        slots: The 128 slots.
        memory: The memory they came from (for the band limits).
    """
    limits = band_limits(memory)
    found: list[Issue] = []
    for index, slot in enumerate(slots):
        if isinstance(slot, BadSlot):
            found.append(Issue(index, Severity.ERROR,
                               f"This slot can't be read ({slot.reason}). It is kept as it is."))
        elif isinstance(slot, Channel):
            found.extend(check_channel_advice(index, slot, limits))
    return tuple(found)
