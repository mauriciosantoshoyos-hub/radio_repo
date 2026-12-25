"""Radio Settings: a table that says where each setting lives and how.

Every setting is a frozen spec. `read_setting` and `write_setting` are
pure functions over an Image. The UI draws its forms from this table, so
adding a setting is one new row here. Offsets come from CHIRP's
``baofeng_wp970i.py``. See spec: Settings.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Union

from . import layout
from .codec import (bbcd_decode, bbcd_encode, digits_decode, digits_encode,
                    get_bits, replace_bits, replace_bytes)
from .result import Err, Result

#: A setting's value: a choice index or number (int), a switch (bool), or text.
Value = Union[int, bool, str]


@dataclass(frozen=True, slots=True)
class Choice:
    """A setting picked from a list. The stored number is the list index.

    Attributes:
        key: Stable name used in code and files.
        label: Words shown in the UI.
        group: The Settings Group it is shown in.
        offset: Address of the byte that holds it.
        choices: The labels, in stored order.
        shift: Lowest bit of the field inside the byte.
        width: Bits in the field.
        fallback: Index shown when the stored number is out of range.
        hint: One short line of help, or empty.
    """

    key: str
    label: str
    group: str
    offset: int
    choices: tuple[str, ...]
    shift: int = 0
    width: int = 8
    fallback: int = 0
    hint: str = ""


@dataclass(frozen=True, slots=True)
class Switch:
    """An on/off setting stored in one bit or one whole byte.

    Attributes:
        key: Stable name.
        label: Words shown in the UI.
        group: The Settings Group.
        offset: Address of the byte.
        shift: Bit position of the switch.
        width: 1 for one bit, 8 for a whole byte where nonzero means on.
        hint: One short line of help.
    """

    key: str
    label: str
    group: str
    offset: int
    shift: int = 0
    width: int = 8
    hint: str = ""


@dataclass(frozen=True, slots=True)
class Number:
    """A whole number in a range, stored as one byte or a bit field.

    Attributes:
        key: Stable name.
        label: Words shown in the UI.
        group: The Settings Group.
        offset: Address of the byte.
        low: Smallest allowed value.
        high: Largest allowed value.
        fallback: Value shown when the stored one is out of range.
        shift: Lowest bit of the field.
        width: Bits in the field.
        display_offset: Added for display only, so channel 0 can show as 0.
        hint: One short line of help.
    """

    key: str
    label: str
    group: str
    offset: int
    low: int
    high: int
    fallback: int = 0
    shift: int = 0
    width: int = 8
    display_offset: int = 0
    hint: str = ""


@dataclass(frozen=True, slots=True)
class Text:
    """Fixed-length text, padded with spaces.

    Attributes:
        key: Stable name.
        label: Words shown in the UI.
        group: The Settings Group.
        offset: Address of the first character.
        length: Number of characters stored.
        charset: Characters allowed.
        read_only: True for text the radio owns, such as the firmware line.
        pad: Byte used to fill unused places.
        hint: One short line of help.
    """

    key: str
    label: str
    group: str
    offset: int
    length: int
    charset: str
    read_only: bool = False
    pad: int = 0x20
    hint: str = ""


@dataclass(frozen=True, slots=True)
class Digits:
    """A frequency stored one decimal digit per byte (VFO frequency and shift).

    Attributes:
        key: Stable name.
        label: Words shown in the UI.
        group: The Settings Group.
        offset: Address of the first digit.
        length: Number of digits.
        unit_hz: Hertz per count of the stored number.
        bands: Allowed ranges in hertz, inclusive; empty allows any value.
        hint: One short line of help.
    """

    key: str
    label: str
    group: str
    offset: int
    length: int
    unit_hz: int
    bands: tuple[tuple[int, int], ...] = ()
    hint: str = ""


@dataclass(frozen=True, slots=True)
class BandLimit:
    """A band edge in whole MHz, stored as two big-endian BCD bytes.

    Attributes:
        key: Stable name.
        label: Words shown in the UI.
        group: The Settings Group.
        offset: Address of the first byte.
        low: Smallest allowed MHz.
        high: Largest allowed MHz.
        hint: One short line of help.
    """

    key: str
    label: str
    group: str
    offset: int
    low: int
    high: int
    hint: str = ""


@dataclass(frozen=True, slots=True)
class DtmfCode:
    """A DTMF code of up to 5 characters.

    Attributes:
        key: Stable name.
        label: Words shown in the UI.
        group: The Settings Group.
        offset: Address of the first character.
        hint: One short line of help.
    """

    key: str
    label: str
    group: str
    offset: int
    hint: str = ""


@dataclass(frozen=True, slots=True)
class FmPreset:
    """The broadcast FM radio frequency, in tenths of MHz (650 to 1080).

    Radios store it three different ways (CHIRP found all three); the way
    already in the Image is kept when writing.

    Attributes:
        key: Stable name.
        label: Words shown in the UI.
        group: The Settings Group.
        offset: Address of the two bytes.
        hint: One short line of help.
    """

    key: str
    label: str
    group: str
    offset: int
    hint: str = ""


Spec = Union[Choice, Switch, Number, Text, Digits, BandLimit, DtmfCode, FmPreset]

S = layout.SETTINGS_BASE
_OFF1_9 = ("Off",) + tuple(str(n) for n in range(1, 10))
_OFF1_10 = _OFF1_9 + ("10",)
_LED = ("Off", "Blue", "Orange", "Purple")
_PTTID = ("Off", "Start (BOT)", "End (EOT)", "Both")
_DISPLAY = ("Channel number", "Name", "Frequency")
_SCODE = tuple(str(n) for n in range(1, 16))
_STEPS = ("2.5 kHz", "5 kHz", "6.25 kHz", "10 kHz", "12.5 kHz", "20 kHz", "25 kHz", "50 kHz")
_DTMF_SPEED = tuple(f"{ms} ms" for ms in range(50, 2010, 10))
_VFO_BANDS = ((130_000_000, 179_997_500), (400_000_000, 520_997_500))

GROUPS: tuple[str, ...] = (
    "Audio and squelch", "Display and lights", "Scanning and dual watch",
    "Power and timers", "Keys and menus", "Alarm", "Repeater tail",
    "VFO A", "VFO B", "Memory mode", "FM radio", "DTMF", "Messages", "Band limits",
)


def _vfo(prefix: str, label: str, base: int) -> tuple[Spec, ...]:
    group = f"VFO {label}"
    return (
        Digits(f"{prefix}.freq", "Frequency (MHz)", group, base + 8, 8, 10, _VFO_BANDS,
               "Frequency used in VFO mode."),
        Choice(f"{prefix}.shift_dir", "Shift direction", group, base + 28, ("Off", "+", "−"),
               shift=4, width=2),
        Digits(f"{prefix}.shift", "Shift (MHz)", group, base + 16, 6, 1000, (),
               "Repeater offset in VFO mode."),
        Choice(f"{prefix}.power", "Power", group, base + 31, ("High", "Mid", "Low"),
               shift=0, width=2, fallback=2),
        Choice(f"{prefix}.bandwidth", "Bandwidth", group, base + 31, ("Wide", "Narrow"),
               shift=6, width=1),
        Choice(f"{prefix}.step", "Tuning step", group, base + 30, _STEPS, shift=4, width=3),
        Choice(f"{prefix}.scode", "S-Code", group, base + 28, _SCODE, shift=0, width=4),
    )


SPECS: tuple[Spec, ...] = (
    Choice("squelch", "Squelch level", "Audio and squelch", S + 0x00, _OFF1_9,
           hint="Higher needs a stronger signal to open."),
    Choice("vox", "VOX level", "Audio and squelch", S + 0x04, _OFF1_10,
           hint="Voice-operated transmit sensitivity."),
    Switch("beep", "Key beep", "Audio and squelch", S + 0x08),
    Choice("voice", "Voice prompts", "Audio and squelch", S + 0x0E,
           ("Off", "English", "Chinese"), fallback=1),
    Switch("roger", "Roger beep", "Audio and squelch", S + 0x27,
           hint="Short tone when you let go of PTT."),
    Switch("ste", "Squelch tail elimination", "Audio and squelch", S + 0x23,
           hint="Removes the noise burst between two radios."),
    Choice("display_a", "Display mode A", "Display and lights", S + 0x15, _DISPLAY),
    Choice("display_b", "Display mode B", "Display and lights", S + 0x16, _DISPLAY),
    Choice("backlight", "Backlight timeout", "Display and lights", S + 0x06, _OFF1_10,
           hint="Seconds the backlight stays on."),
    Choice("led_standby", "Standby color", "Display and lights", S + 0x1D, _LED),
    Choice("led_rx", "Receive color", "Display and lights", S + 0x1E, _LED),
    Choice("led_tx", "Transmit color", "Display and lights", S + 0x1F, _LED),
    Choice("power_on_display", "Power-on display", "Display and lights", S + 0x26,
           ("Full screen", "Message")),
    Choice("scan_resume", "Scan resume", "Scanning and dual watch", S + 0x12,
           ("Time (TO)", "Carrier (CO)", "Search (SE)"), shift=0, width=2, fallback=1),
    Switch("dual_watch", "Dual watch", "Scanning and dual watch", S + 0x07),
    Choice("dual_watch_tx", "Dual watch TX priority", "Scanning and dual watch", S + 0x22,
           ("Off", "A", "B")),
    Choice("battery_save", "Battery saver", "Power and timers", S + 0x03,
           ("Off", "1:1", "1:2", "1:3", "1:4")),
    Choice("tot", "Transmit timeout", "Power and timers", S + 0x09,
           tuple(f"{s} s" for s in range(15, 615, 15)), fallback=3,
           hint="Stops a stuck transmission."),
    Switch("auto_lock", "Automatic key lock", "Keys and menus", S + 0x18),
    Switch("key_lock", "Keypad locked", "Keys and menus", S + 0x2D),
    Switch("menu_all", "All menus available", "Keys and menus", S + 0x2A, shift=0, width=1),
    Switch("menu_reset", "RESET menu available", "Keys and menus", S + 0x2A, shift=1, width=1),
    Switch("fm_menu", "Broadcast FM radio", "Keys and menus", S + 0x2A, shift=4, width=1),
    Choice("alarm_mode", "Alarm mode", "Alarm", S + 0x20, ("Site", "Tone", "Code")),
    Switch("alarm_sound", "Alarm sound", "Alarm", S + 0x2A, shift=3, width=1),
    Choice("repeater_ste", "Repeater tail elimination", "Repeater tail", S + 0x24,
           ("Off",) + tuple(str(n) for n in range(1, 11))),
    Choice("repeater_ste_delay", "Repeater tail delay", "Repeater tail", S + 0x25,
           ("Off",) + tuple(f"{ms} ms" for ms in range(100, 1100, 100))),
    *_vfo("vfo_a", "A", layout.VFO_A),
    *_vfo("vfo_b", "B", layout.VFO_B),
    Choice("work_mode", "Work mode", "Memory mode", S + 0x2C, ("Frequency (VFO)", "Channel")),
    Choice("display_ab", "Active side", "Memory mode", S + 0x2A, ("A", "B"), shift=7, width=1),
    Number("mr_a", "Channel on side A", "Memory mode", layout.MR_CHANNEL_A, 0, 127,
           shift=0, width=7),
    Number("mr_b", "Channel on side B", "Memory mode", layout.MR_CHANNEL_B, 0, 127,
           shift=0, width=7),
    FmPreset("fm_preset", "FM radio station (MHz)", "FM radio", layout.FM_PRESET,
             "65.0 to 108.0 MHz."),
    Choice("dtmf_sidetone", "DTMF sidetone", "DTMF", S + 0x10,
           ("Off", "DTMF codes", "ANI code", "Both")),
    Choice("ptt_id_when", "When to send PTT ID", "DTMF", S + 0x13, _PTTID),
    Number("ptt_id_delay", "PTT ID delay", "DTMF", S + 0x14, 0, 50, fallback=5,
           hint="Delay before the code is sent, in radio steps."),
    DtmfCode("ani_code", "ANI code", "DTMF", layout.ANI_CODE),
    Choice("ani_when", "When to send ANI", "DTMF", layout.ANI_ID, _PTTID, shift=0, width=2),
    Choice("dtmf_on", "DTMF tone length", "DTMF", layout.DTMF_ON, _DTMF_SPEED, fallback=3),
    Choice("dtmf_off", "DTMF gap length", "DTMF", layout.DTMF_OFF, _DTMF_SPEED, fallback=3),
    *(DtmfCode(f"signal_code_{n + 1}", f"Signal code {n + 1}", "DTMF",
               layout.PTT_ID_BASE + n * layout.PTT_ID_SIZE)
      for n in range(layout.PTT_ID_COUNT)),
    Text("power_on_1", "Power-on message line 1", "Messages", layout.POWER_ON_MSG, 7,
         layout.NAME_CHARS),
    Text("power_on_2", "Power-on message line 2", "Messages", layout.POWER_ON_MSG + 7, 7,
         layout.NAME_CHARS),
    Text("six_power_on_1", "Factory message line 1", "Messages", layout.SIX_POWER_ON_MSG, 7,
         layout.NAME_CHARS, read_only=True),
    Text("six_power_on_2", "Factory message line 2", "Messages", layout.SIX_POWER_ON_MSG + 7, 7,
         layout.NAME_CHARS, read_only=True),
    Text("firmware_1", "Firmware line 1", "Messages", layout.FIRMWARE_MSG, 7,
         layout.NAME_CHARS, read_only=True),
    Text("firmware_2", "Firmware line 2", "Messages", layout.FIRMWARE_MSG + 7, 7,
         layout.NAME_CHARS, read_only=True),
    BandLimit("vhf_low", "VHF lower edge (MHz)", "Band limits", layout.LIMIT_VHF + 1, 130, 179),
    BandLimit("vhf_high", "VHF upper edge (MHz)", "Band limits", layout.LIMIT_VHF + 3, 130, 179),
    BandLimit("uhf_low", "UHF lower edge (MHz)", "Band limits", layout.LIMIT_UHF + 1, 400, 520),
    BandLimit("uhf_high", "UHF upper edge (MHz)", "Band limits", layout.LIMIT_UHF + 3, 400, 520),
)

SPEC_BY_KEY: dict[str, Spec] = {spec.key: spec for spec in SPECS}


def specs_in_group(group: str) -> tuple[Spec, ...]:
    """Return the specs shown in one Settings Group, in table order.

    Args:
        group: The group name, one of `GROUPS`.
    """
    return tuple(spec for spec in SPECS if spec.group == group)


def _fm_method(raw: int) -> int:
    swapped = ((raw & 0xFF) << 8) | (raw >> 8)
    if 650 <= swapped <= 1080:
        return 3
    if 650 <= raw <= 1080:
        return 2
    if raw <= 1080 - 650:
        return 1
    return 0


def read_setting(image: bytes, spec: Spec) -> Result[Value]:
    """Read one setting from an Image.

    Args:
        image: The 0x2000-byte radio memory.
        spec: Which setting.

    Returns:
        The value: an index for Choice, bool for Switch, int for Number,
        Digits (hertz), BandLimit (MHz) and FmPreset (tenths of MHz), and
        str for Text and DtmfCode. Err when the stored bytes make no sense.
    """
    if isinstance(spec, Choice):
        index = get_bits(image[spec.offset], spec.shift, spec.width)
        return index if index < len(spec.choices) else spec.fallback
    if isinstance(spec, Switch):
        return bool(get_bits(image[spec.offset], spec.shift, spec.width))
    if isinstance(spec, Number):
        value = get_bits(image[spec.offset], spec.shift, spec.width)
        return value if spec.low <= value <= spec.high else spec.fallback
    if isinstance(spec, Text):
        raw = image[spec.offset:spec.offset + spec.length]
        return "".join(chr(b) if 0x20 <= b < 0x7F else " " for b in raw).rstrip()
    if isinstance(spec, Digits):
        number = digits_decode(image[spec.offset:spec.offset + spec.length])
        return number if isinstance(number, Err) else number * spec.unit_hz
    if isinstance(spec, BandLimit):
        return bbcd_decode(image[spec.offset:spec.offset + 2])
    if isinstance(spec, DtmfCode):
        raw = image[spec.offset:spec.offset + layout.DTMF_CODE_LENGTH]
        # CHIRP stops at the first byte outside the table (0xFF means unused).
        return "".join(layout.DTMF_TABLE[b] for b in raw if b < len(layout.DTMF_TABLE)).strip()
    stored = int.from_bytes(image[spec.offset:spec.offset + 2], "big")
    method = _fm_method(stored)
    if method == 0:
        return Err("unknown_format", "This radio stores the FM station in a way not known yet.")
    if method == 3:
        return ((stored & 0xFF) << 8) | (stored >> 8)
    return stored if method == 2 else stored + 650


def check_value(spec: Spec, value: Value) -> Result[Value]:
    """Check a value against a spec before writing it.

    Args:
        spec: Which setting.
        value: The value the user chose, in the same form `read_setting` returns.

    Returns:
        The value, or an Err that says what is allowed.
    """
    if isinstance(spec, Choice):
        ok = isinstance(value, int) and not isinstance(value, bool) and 0 <= value < len(spec.choices)
        return value if ok else Err("bad_value", f"{spec.label}: pick one of the listed values.")
    if isinstance(spec, Switch):
        return value if isinstance(value, bool) else Err("bad_value", f"{spec.label}: on or off.")
    if isinstance(spec, Number):
        ok = isinstance(value, int) and not isinstance(value, bool) and spec.low <= value <= spec.high
        return value if ok else Err("bad_value", f"{spec.label}: {spec.low} to {spec.high}.")
    if isinstance(spec, Text):
        if spec.read_only:
            return Err("read_only", f"{spec.label} is set by the radio.")
        if not isinstance(value, str) or len(value) > spec.length:
            return Err("bad_value", f"{spec.label}: at most {spec.length} characters.")
        bad = [c for c in value if c not in spec.charset]
        return Err("bad_value", f"{spec.label} can't use '{bad[0]}'.") if bad else value
    if isinstance(spec, Digits):
        if not isinstance(value, int) or isinstance(value, bool) or value < 0 or value % spec.unit_hz:
            return Err("bad_value", f"{spec.label}: not a frequency this field can hold.")
        if value >= spec.unit_hz * 10 ** spec.length:
            return Err("bad_value", f"{spec.label} is too large.")
        if spec.bands and not any(lo <= value <= hi for lo, hi in spec.bands):
            return Err("bad_value", f"{spec.label}: use 130–179.9975 or 400–520.9975 MHz.")
        return value
    if isinstance(spec, BandLimit):
        ok = isinstance(value, int) and not isinstance(value, bool) and spec.low <= value <= spec.high
        return value if ok else Err("bad_value", f"{spec.label}: {spec.low} to {spec.high} MHz.")
    if isinstance(spec, DtmfCode):
        if not isinstance(value, str) or len(value) > layout.DTMF_CODE_LENGTH:
            return Err("bad_value", f"{spec.label}: at most 5 characters.")
        bad = [c for c in value.upper() if c not in layout.DTMF_CHARS]
        return Err("bad_value", f"{spec.label}: use 0-9, A-D, * and #.") if bad else value.upper()
    ok = isinstance(value, int) and not isinstance(value, bool) and 650 <= value <= 1080
    return value if ok else Err("bad_value", f"{spec.label}: 65.0 to 108.0 MHz.")


def write_setting(image: bytes, spec: Spec, value: Value) -> Result[bytes]:
    """Return a new Image with one setting changed.

    Args:
        image: The 0x2000-byte radio memory to copy.
        spec: Which setting.
        value: The new value, in the same form `read_setting` returns.

    Returns:
        The new Image, or an Err from `check_value`.
    """
    checked = check_value(spec, value)
    if isinstance(checked, Err):
        return checked
    if isinstance(spec, (Choice, Number)) and isinstance(checked, int):
        return replace_bits(image, spec.offset, spec.shift, spec.width, checked)
    if isinstance(spec, Switch):
        return replace_bits(image, spec.offset, spec.shift, spec.width, int(bool(checked)))
    if isinstance(spec, Text) and isinstance(checked, str):
        raw = checked.encode("ascii").ljust(spec.length, bytes([spec.pad]))
        return replace_bytes(image, spec.offset, raw)
    if isinstance(spec, Digits) and isinstance(checked, int):
        return replace_bytes(image, spec.offset, digits_encode(checked // spec.unit_hz, spec.length))
    if isinstance(spec, BandLimit) and isinstance(checked, int):
        return replace_bytes(image, spec.offset, bbcd_encode(checked, 2))
    if isinstance(spec, DtmfCode) and isinstance(checked, str):
        codes = bytes(layout.DTMF_TABLE.index(c) for c in checked)
        return replace_bytes(image, spec.offset, codes.ljust(layout.DTMF_CODE_LENGTH, b"\xff"))
    if isinstance(spec, FmPreset) and isinstance(checked, int):
        old = int.from_bytes(image[spec.offset:spec.offset + 2], "big")
        method = _fm_method(old) or 2
        stored = checked - 650 if method == 1 else checked
        if method == 3:
            stored = ((stored & 0xFF) << 8) | (stored >> 8)
        return replace_bytes(image, spec.offset, stored.to_bytes(2, "big"))
    raise AssertionError(f"unhandled setting kind for {spec.key}")
