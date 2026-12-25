"""Remote control: the scanner's status and screen replies, and its key codes.

From GRE's published RCIP commands (PSR-500 manual, Appendix A) as recorded in
OpenPSR's protocol notes (see spec: Remote control).
"""

from __future__ import annotations

from dataclasses import dataclass

from ws1040.core.wire import Reply, find_reply, frame

STATUS_LEN = 16
SCREEN_LEN = 66

MODES = ("Tune", "Scan", "Manual", "Program", "Search", "Weather")

# Characters the screen uses beyond ASCII.
SCREEN_CHARS = {0xF6: "▶", 0xF7: "◀", 0xCD: "□"}


def status_request() -> bytes:
    """Return the Get Status command (02 41 03 44)."""
    return frame(ord("A"))


def screen_request() -> bytes:
    """Return the Get LCD command (02 4C 03 4F)."""
    return frame(ord("L"))


def key_command(code: int) -> bytes:
    """Return the Send Key command for one key.

    Args:
        code: A key code from KEYS.
    """
    return frame(ord("K"), bytes((code,)))


@dataclass(frozen=True, slots=True)
class Status:
    """What the scanner reports about itself.

    Attributes:
        mode: Index into MODES, or -1 when unknown.
        squelch_open: Audio is unmuted.
        signal: RF squelch is open (a signal is there).
        digital: Digital voice is detected.
        tone: A CTCSS, DCS or NAC was detected.
        battery: Raw battery reading (units unknown).
        external_power: The scanner runs on external power.
        rssi: Raw signal strength (about 150-195 idle, about 370 on a signal).
        led: The LED's color right now, red, green, blue 0-255.
        freq_hz: The frequency on the screen, in Hz.
    """

    mode: int
    squelch_open: bool
    signal: bool
    digital: bool
    tone: bool
    battery: int
    external_power: bool
    rssi: int
    led: tuple[int, int, int]
    freq_hz: int


def parse_status(data: bytes) -> Status:
    """Decode the 16 data bytes of a status reply.

    Args:
        data: The reply's data (from find_reply).
    """
    sq = data[1]
    batt = data[2] | (data[3] << 8)
    return Status(
        mode=data[0] if data[0] < len(MODES) else -1,
        squelch_open=bool(sq & 0x02),
        signal=bool(sq & 0x01),
        digital=bool(sq & 0x04),
        tone=bool(sq & 0x10),
        battery=batt & 0x7FFF,
        external_power=bool(batt & 0x8000),
        rssi=data[4] | (data[5] << 8),
        # Blue arrives divided by 16; times 17 keeps dark and full exact.
        led=(data[8], data[9], min(255, data[10] * 17)),
        freq_hz=int.from_bytes(data[11:15], "little"),
    )


@dataclass(frozen=True, slots=True)
class Screen:
    """The scanner's screen.

    Attributes:
        lines: Four rows of 16 characters.
        bars: Signal bars, 0-5.
        icons: Which icons are lit, by name (F, T, G, A, S, battery, up, down, light).
        battery_blink: The battery icon is blinking (low battery).
    """

    lines: tuple[str, str, str, str]
    bars: int
    icons: frozenset[str]
    battery_blink: bool


def screen_text(raw: bytes) -> str:
    """Return screen bytes as text, mapping the scanner's own symbols.

    Args:
        raw: Screen bytes.
    """
    return "".join(SCREEN_CHARS.get(b, chr(b) if 32 <= b < 127 else " ") for b in raw)


def parse_screen(data: bytes) -> Screen:
    """Decode the 66 data bytes of a screen reply.

    Args:
        data: The reply's data (from find_reply).
    """
    text = screen_text(data[:64])
    first, second = data[64], data[65]
    named = (
        ("S", first & 0x08),
        ("battery", first & 0x10),
        ("F", second & 0x01),
        ("G", second & 0x02),
        ("A", second & 0x04),
        ("T", second & 0x08),
        ("up", second & 0x10),
        ("down", second & 0x20),
        ("light", second & 0x40),
    )
    return Screen(
        lines=(text[0:16], text[16:32], text[32:48], text[48:64]),
        bars=min(first & 0x07, 5),
        icons=frozenset(n for n, on in named if on),
        battery_blink=bool(first & 0x20),
    )


def find_status(buffer: bytes) -> Status | None:
    """Return the freshest status reply in a buffer, or None.

    Args:
        buffer: Bytes received.
    """
    reply: Reply | None = find_reply(buffer, ord("A"), STATUS_LEN)
    return parse_status(reply.data) if reply else None


def find_screen(buffer: bytes) -> Screen | None:
    """Return the freshest screen reply in a buffer, or None.

    Args:
        buffer: Bytes received.
    """
    reply = find_reply(buffer, ord("L"), SCREEN_LEN)
    return parse_screen(reply.data) if reply else None


# Key codes from the published table. The handheld uses the same codes for the
# keys it has; LIGHT is the desktop's DIM code.
KEYS: dict[str, int] = {
    "0": 30, "1": 33, "2": 27, "3": 21, "4": 34, "5": 28, "6": 22, "7": 35, "8": 29, "9": 23,
    "UP": 7, "DOWN": 9, "LEFT": 14, "RIGHT": 2, "SEL": 8,
    "F1": 31, "F2": 25, "F3": 19,
    "SCAN": 15, "MAN": 3, "SRCH": 10, "PGM": 12, "TUNE": 16, "WX": 17,
    "FUNC": 1, "PRI": 11, "FAV": 4, "ATT": 26, "L/O": 5,
    "ENT": 18, ".": 24, "PSE": 6, "CLR": 36, "LIGHT": 32,
}
