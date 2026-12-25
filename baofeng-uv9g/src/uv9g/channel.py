"""Channels: the 128 memory slots, read from and written to an Image.

Each slot is a 16-byte record at ``0x0000 + 16 * n`` and a 16-byte name
record at ``0x1000 + 16 * n``. Bits this app doesn't understand are kept
as they were when a used channel is changed. See spec: Memory Map, channel.
"""

from __future__ import annotations

import enum
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Optional, Union

from . import layout
from .codec import get_bits, lbcd_decode, lbcd_encode, replace_bytes, set_bits
from .result import Err, Result
from .tones import NoTone, Tone, decode_tone, encode_tone


class Power(enum.Enum):
    """Transmit power. The value is what the radio stores."""

    HIGH = 0
    MID = 1
    LOW = 2


POWER_LABELS: dict[Power, str] = {
    Power.HIGH: "High (5 W)",
    Power.MID: "Mid (1 W)",
    Power.LOW: "Low (0.5 W)",
}
POWER_SHORT: dict[Power, str] = {Power.HIGH: "High", Power.MID: "Mid", Power.LOW: "Low"}


class PttId(enum.Enum):
    """When the channel sends its PTT ID. The value is what the radio stores."""

    OFF = 0
    BOT = 1
    EOT = 2
    BOTH = 3


PTT_ID_LABELS: dict[PttId, str] = {
    PttId.OFF: "Off",
    PttId.BOT: "Start (BOT)",
    PttId.EOT: "End (EOT)",
    PttId.BOTH: "Both",
}


class Duplex(enum.Enum):
    """How a channel's TX frequency relates to its RX frequency."""

    SIMPLEX = "simplex"
    PLUS = "+"
    MINUS = "-"
    SPLIT = "split"
    OFF = "off"


DUPLEX_LABELS: dict[Duplex, str] = {
    Duplex.SIMPLEX: "Simplex",
    Duplex.PLUS: "+ Offset",
    Duplex.MINUS: "− Offset",
    Duplex.SPLIT: "Split",
    Duplex.OFF: "TX off",
}


@dataclass(frozen=True, slots=True)
class Channel:
    """One programmed channel.

    Attributes:
        rx_hz: Receive frequency in hertz.
        tx_hz: Transmit frequency in hertz, or None when transmit is off.
        name: Up to 7 characters shown on the display.
        tx_tone: Tone sent when transmitting.
        rx_tone: Tone needed to open the squelch.
        power: Transmit power.
        wide: True for wide (25 kHz) FM, False for narrow (12.5 kHz).
        scan: True when the channel is in the scan list.
        bcl: Busy Channel Lockout: refuse to transmit while the channel is busy.
        ptt_id: When to send the PTT ID code.
        scode: Which of the 15 DTMF Signal Codes to send, 0 to 14 (shown 1 to 15).
    """

    rx_hz: int
    tx_hz: Optional[int]
    name: str = ""
    tx_tone: Tone = NoTone()
    rx_tone: Tone = NoTone()
    power: Power = Power.HIGH
    wide: bool = True
    scan: bool = True
    bcl: bool = False
    ptt_id: PttId = PttId.OFF
    scode: int = 0


@dataclass(frozen=True, slots=True)
class BadSlot:
    """A used slot whose bytes this app can't read.

    Attributes:
        reason: Why it couldn't be read.
    """

    reason: str


#: What a slot holds: a Channel, None for empty, or a BadSlot.
Slot = Union[Channel, None, BadSlot]


def _record(image: bytes, index: int) -> bytes:
    start = layout.CHANNEL_BASE + index * layout.CHANNEL_SIZE
    return image[start:start + layout.CHANNEL_SIZE]


def _name_record(image: bytes, index: int) -> bytes:
    start = layout.NAME_BASE + index * layout.NAME_SIZE
    return image[start:start + layout.NAME_SIZE]


def decode_name(raw: bytes) -> str:
    """Return the channel name from its 7 stored bytes.

    Args:
        raw: The name bytes; 0xFF pads unused places.
    """
    chars = []
    for byte in raw[:layout.NAME_LENGTH]:
        # The maker's software can leave 0xFF in the middle of a name.
        chars.append(" " if byte == 0xFF or not 0x20 <= byte < 0x7F else chr(byte))
    return "".join(chars).rstrip()


def _decode_tx(raw: bytes) -> Result[Optional[int]]:
    if raw in (b"\xff" * 4, b"\x00" * 4):
        return None
    value = lbcd_decode(raw)
    return value if isinstance(value, Err) else value * 10


def decode_slot(image: bytes, index: int) -> Slot:
    """Read one memory slot.

    Args:
        image: The 0x2000-byte radio memory.
        index: Slot number, 0 to 127.

    Returns:
        The Channel, None when the slot is empty, or a BadSlot.
    """
    rec = _record(image, index)
    if rec[0] == 0xFF:
        return None
    rx = lbcd_decode(rec[0:4])
    tx = _decode_tx(rec[4:8])
    tx_tone = decode_tone(int.from_bytes(rec[10:12], "little"))
    rx_tone = decode_tone(int.from_bytes(rec[8:10], "little"))
    for part in (rx, tx, tx_tone, rx_tone):
        if isinstance(part, Err):
            return BadSlot(part.detail)
    assert not isinstance(rx, Err) and not isinstance(tx, Err)
    assert not isinstance(tx_tone, Err) and not isinstance(rx_tone, Err)
    power_raw = get_bits(rec[14], 0, 2)
    return Channel(
        rx_hz=rx * 10,
        tx_hz=tx,
        name=decode_name(_name_record(image, index)),
        tx_tone=tx_tone,
        rx_tone=rx_tone,
        # Raw value 3 has no meaning; CHIRP treats it as High.
        power=Power(power_raw) if power_raw < 3 else Power.HIGH,
        wide=bool(get_bits(rec[15], 6, 1)),
        scan=bool(get_bits(rec[15], 2, 1)),
        bcl=bool(get_bits(rec[15], 3, 1)),
        ptt_id=PttId(get_bits(rec[15], 0, 2)),
        scode=min(get_bits(rec[12], 0, 4), 14),
    )


def decode_channels(image: bytes) -> tuple[Slot, ...]:
    """Read all 128 slots.

    Args:
        image: The 0x2000-byte radio memory.
    """
    return tuple(decode_slot(image, i) for i in range(layout.CHANNEL_COUNT))


def _encode_record(base: bytes, ch: Channel) -> Result[bytes]:
    tx_tone = encode_tone(ch.tx_tone)
    if isinstance(tx_tone, Err):
        return tx_tone
    rx_tone = encode_tone(ch.rx_tone)
    if isinstance(rx_tone, Err):
        return rx_tone
    rx = lbcd_encode(ch.rx_hz // 10, 4)
    tx = b"\xff" * 4 if ch.tx_hz is None else lbcd_encode(ch.tx_hz // 10, 4)
    b12 = set_bits(base[12], 0, 4, ch.scode)
    b14 = set_bits(base[14], 0, 2, ch.power.value)
    b15 = base[15]
    b15 = set_bits(b15, 6, 1, int(ch.wide))
    b15 = set_bits(b15, 3, 1, int(ch.bcl))
    b15 = set_bits(b15, 2, 1, int(ch.scan))
    b15 = set_bits(b15, 0, 2, ch.ptt_id.value)
    return (rx + tx + rx_tone.to_bytes(2, "little") + tx_tone.to_bytes(2, "little")
            + bytes([b12, base[13], b14, b15]))


def _encode_name(base: bytes, name: str) -> bytes:
    text = name[:layout.NAME_LENGTH]
    raw = bytes(ord(c) for c in text) + b"\xff" * (layout.NAME_LENGTH - len(text))
    return raw + base[layout.NAME_LENGTH:]


def check_channel(ch: Channel) -> Result[Channel]:
    """Check that a Channel can be stored at all.

    This covers only hard limits (what the bytes can hold). Softer
    advice lives in `uv9g.validate`.

    Args:
        ch: The channel to check.

    Returns:
        The same channel, or an Err naming the first problem.
    """
    if not in_bands(ch.rx_hz):
        return Err("out_of_band", f"RX {format_mhz(ch.rx_hz)} MHz is outside 130–180 and 400–521 MHz.")
    if ch.tx_hz is not None and not in_bands(ch.tx_hz):
        return Err("out_of_band", f"TX {format_mhz(ch.tx_hz)} MHz is outside 130–180 and 400–521 MHz.")
    if ch.rx_hz % 10 or (ch.tx_hz is not None and ch.tx_hz % 10):
        return Err("bad_frequency", "Frequencies are stored in 10 Hz steps.")
    bad = [c for c in ch.name if c not in layout.NAME_CHARS]
    if bad:
        return Err("bad_name", f"Names can't use '{bad[0]}'.")
    if len(ch.name) > layout.NAME_LENGTH:
        return Err("bad_name", "Names are at most 7 characters.")
    if not 0 <= ch.scode <= 14:
        return Err("bad_scode", "S-Code must be 1 to 15.")
    for tone in (ch.tx_tone, ch.rx_tone):
        encoded = encode_tone(tone)
        if isinstance(encoded, Err):
            return encoded
    return ch


def encode_slot(image: bytes, index: int, slot: Union[Channel, None]) -> Result[bytes]:
    """Return a new Image with one slot replaced.

    Args:
        image: The 0x2000-byte radio memory to copy.
        index: Slot number, 0 to 127.
        slot: The Channel to store, or None to empty the slot.

    Returns:
        The new Image, or an Err when the Channel can't be stored.
    """
    rec_at = layout.CHANNEL_BASE + index * layout.CHANNEL_SIZE
    name_at = layout.NAME_BASE + index * layout.NAME_SIZE
    if slot is None:
        cleared = replace_bytes(image, rec_at, b"\xff" * layout.CHANNEL_SIZE)
        return replace_bytes(cleared, name_at, b"\xff" * layout.NAME_SIZE)
    checked = check_channel(slot)
    if isinstance(checked, Err):
        return checked
    old = _record(image, index)
    # An empty slot starts from zeros, as CHIRP does; a used one keeps unknown bits.
    base = b"\x00" * layout.CHANNEL_SIZE if old[0] == 0xFF else old
    rec = _encode_record(base, slot)
    if isinstance(rec, Err):
        return rec
    with_rec = replace_bytes(image, rec_at, rec)
    return replace_bytes(with_rec, name_at, _encode_name(_name_record(image, index), slot.name))


def in_bands(hz: int) -> bool:
    """Return True when the radio can tune a frequency.

    Args:
        hz: Frequency in hertz.
    """
    return any(lo <= hz < hi for lo, hi in layout.BANDS)


def same_band(a_hz: int, b_hz: int) -> bool:
    """Return True when two frequencies are in the same radio band.

    Args:
        a_hz: First frequency in hertz.
        b_hz: Second frequency in hertz.
    """
    return any(lo <= a_hz < hi and lo <= b_hz < hi for lo, hi in layout.BANDS)


def duplex_of(ch: Channel) -> Duplex:
    """Return how a channel's TX relates to its RX, as CHIRP shows it.

    Args:
        ch: The channel.
    """
    if ch.tx_hz is None:
        return Duplex.OFF
    if ch.tx_hz == ch.rx_hz:
        return Duplex.SIMPLEX
    if not same_band(ch.rx_hz, ch.tx_hz):
        return Duplex.SPLIT
    return Duplex.PLUS if ch.tx_hz > ch.rx_hz else Duplex.MINUS


def offset_of(ch: Channel) -> int:
    """Return the offset in hertz for + and − channels, else 0.

    Args:
        ch: The channel.
    """
    if duplex_of(ch) in (Duplex.PLUS, Duplex.MINUS) and ch.tx_hz is not None:
        return abs(ch.tx_hz - ch.rx_hz)
    return 0


def tx_from(rx_hz: int, duplex: Duplex, amount_hz: int) -> Optional[int]:
    """Return the TX frequency for a duplex choice.

    Args:
        rx_hz: Receive frequency in hertz.
        duplex: The chosen Duplex.
        amount_hz: The offset for + and −, or the TX frequency for Split.

    Returns:
        TX frequency in hertz, or None for TX off.
    """
    if duplex is Duplex.OFF:
        return None
    if duplex is Duplex.SIMPLEX:
        return rx_hz
    if duplex is Duplex.PLUS:
        return rx_hz + amount_hz
    if duplex is Duplex.MINUS:
        return rx_hz - amount_hz
    return amount_hz


def format_mhz(hz: int, places: int = 5) -> str:
    """Return a frequency in MHz as text, such as ``462.56250``.

    Args:
        hz: Frequency in hertz.
        places: Digits after the decimal point.
    """
    return f"{Decimal(hz) / Decimal(1_000_000):.{places}f}"


def parse_mhz(text: str) -> Result[int]:
    """Parse a frequency typed in MHz into hertz.

    Args:
        text: Text such as ``462.5625``. Up to 5 decimals (10 Hz) are kept.

    Returns:
        Hertz, or ``Err("bad_frequency")``.
    """
    cleaned = text.strip().replace(",", ".")
    try:
        value = Decimal(cleaned)
    except InvalidOperation:
        return Err("bad_frequency", f"'{text}' is not a frequency in MHz.")
    if not value.is_finite() or value < 0:
        return Err("bad_frequency", f"'{text}' is not a frequency in MHz.")
    hz = value * 1_000_000
    if hz != hz.to_integral_value() or int(hz) % 10:
        return Err("bad_frequency", "Use at most 5 decimal places (10 Hz steps).")
    return int(hz)
