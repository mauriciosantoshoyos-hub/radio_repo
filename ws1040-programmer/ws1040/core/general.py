"""General Configuration: the settings at the start of the image (see spec: Settings).

Offsets come from OpenPSR's published memory map (docs/radios/psr500/memory-map.md),
which covers the whole PSR-500 family, the WS1040 included. Bytes not listed
here are never touched.
"""

from __future__ import annotations

from ws1040.core import tables as t
from ws1040.core.fields import Field, Kind
from ws1040.core.image import le, put, u24
from ws1040.core.result import Err, Result

Section = tuple[str, tuple[Field, ...]]


def _flag(key: str, label: str, offset: int, mask: int, help: str = "", inv: bool = False) -> Field:
    """Return a FLAG Field (shorthand for the tables below).

    Args:
        key: Field.key.
        label: Field.label.
        offset: Byte offset.
        mask: Bit mask in that byte.
        help: Tooltip sentence.
        inv: True when a clear bit means on.
    """
    return Field(key, label, offset, Kind.FLAG, mask=mask, inverted=inv, help=help)


def _num(
    key: str,
    label: str,
    offset: int,
    lo: int = 0,
    hi: int = 0,
    unit: str = "",
    scale: float = 1.0,
    wide: bool = False,
    help: str = "",
) -> Field:
    """Return a U8 (or U16 when wide) Field.

    Args:
        key: Field.key.
        label: Field.label.
        offset: Byte offset.
        lo: Smallest value.
        hi: Largest value; 0 means the width's maximum.
        unit: Unit shown after the number.
        scale: Display multiplier for the raw number.
        wide: True for a little-endian 16-bit value.
        help: Tooltip sentence.
    """
    kind = Kind.U16 if wide else Kind.U8
    return Field(key, label, offset, kind, lo=lo, hi=hi, unit=unit, scale=scale, help=help)


def _pick(key: str, label: str, offset: int, choices: tuple[str, ...], mask: int = 0xFF) -> Field:
    """Return a dropdown Field: BITS under mask, or a whole byte.

    Args:
        key: Field.key.
        label: Field.label.
        offset: Byte offset.
        choices: Label of each stored value, in order.
        mask: Bits that hold the value (0xFF for the whole byte).
    """
    kind = Kind.U8 if mask == 0xFF else Kind.BITS
    return Field(key, label, offset, kind, mask=mask, choices=choices)


WELCOME: tuple[Field, ...] = tuple(
    Field(f"welcome{n}", f"Line {n + 1}", 0x000A + 16 * n, Kind.TEXT, length=16) for n in range(4)
)

DISPLAY: tuple[Field, ...] = (
    _num("contrast", "Contrast", 0x0009, 1, 31, help="Screen contrast, 1 (light) to 31 (dark)."),
    _pick("backlight_mode", "Backlight", 0x0006, t.BACKLIGHT_MODES),
    _pick("backlight_area", "Light up", 0x0007, t.BACKLIGHT_AREAS, mask=0x03),
    _num("backlight_timeout", "Backlight time", 0x0008, 1, 99, "s"),
    _num("lcd_blink_on", "Screen blink on", 0x06D7, 1, 250, "s", 0.01),
    _num("lcd_blink_off", "Screen blink off", 0x06D8, 1, 250, "s", 0.01),
    _num("led_blink_on", "LED blink on", 0x06D9, 1, 250, "s", 0.01),
    _num("led_blink_off", "LED blink off", 0x06DA, 1, 250, "s", 0.01),
    _pick("tune_line3", "Tune screen line 3", 0x06D6, t.TUNE_LINE3),
    _flag("radio_id_display", "Show radio IDs", 0x0007, 0x20),
    _flag("radio_id_alerts", "Use radio ID alert settings", 0x0007, 0x80),
    _flag("led_rssi", "LED shows signal strength", 0x06F0, 0x08),
)

DESKTOP: tuple[Field, ...] = (
    _pick("backlight_level", "Backlight level (WS1065)", 0x0007, t.BACKLIGHT_LEVELS, mask=0x0C),
    _flag("dim_led", "Dim LED (WS1065)", 0x0007, 0x10),
)

SOUND: tuple[Field, ...] = (
    _pick("sound_alerts", "Alerts", 0x004B, t.SOUND_ALERTS),
    _flag("stealth", "Silent mode", 0x004C, 0x01, "Stealth: no beeps or alert sounds."),
    _flag("key_beeps", "Key beeps", 0x004C, 0x04),
    _flag("key_repeat", "Key repeat", 0x0002, 0x04),
)

BATTERY: tuple[Field, ...] = (
    _pick("battery_type", "Battery type", 0x0057, t.BATTERY_TYPES),
    _num("low_battery", "Low battery alert", 0x06F6, 0, 60, "s", help="0 turns it off."),
    _num("charge_time", "Charge time", 0x06EF, 0, 99, "h", help="0 means don't charge (alkaline)."),
)

SCANNING: tuple[Field, ...] = (
    _pick("default_scan_list", "Default scan list", 0x029A, t.DEFAULT_SCAN_LIST),
    _flag("digital_agc", "Digital AGC", 0x0002, 0x02),
    _flag("supertrack", "SuperTrack", 0x0002, 0x20),
    _flag("priority_on", "Priority on while scanning", 0x06F0, 0x01),
    _num("priority_channels", "Priority channels per check", 0x06F1, 0, 250, help="0 = all."),
    _num("priority_interval", "Priority check every", 0x06F2, 2, 100, "s", 0.1),
    _flag("priority_interrupts_tg", "Priority interrupts talkgroups", 0x06F0, 0x02),
    _flag("ignore_tones", "Ignore tone settings", 0x06F0, 0x04),
    _flag("temp_lo_func", "Temporary lockout needs FUNC", 0x06F0, 0x10),
    _flag("dupe_check_tone", "Duplicate check includes tone", 0x06F0, 0x20),
    _flag("show_cc", "Show control channel info", 0x06F0, 0x40),
    _flag("wildcard_ignores", "Wildcard ignores stored talkgroups", 0x06F0, 0x80),
    _flag("hit_counts", "Count hits", 0x06D5, 0x02, inv=True),
    _flag("canadian", "Canadian band plan", 0x0007, 0x40),
    _flag("show_trunk_channel", "Show trunking channel", 0x06D5, 0x20),
    _flag("flexstep", "FlexStep", 0x06D5, 0x80),
    _flag("cc_dump", "Control channel dump (serial)", 0x06D5, 0x04),
    _flag("dsp_dump", "DSP dump (serial)", 0x06D5, 0x40),
)

SIGNAL_BARS: tuple[Field, ...] = tuple(
    _num(f"bar{n}", f"Signal bar {n}", 0x004D + 2 * (n - 1), 0, 750, wide=True) for n in range(1, 6)
)

WEATHER: tuple[Field, ...] = (
    _pick("wx_priority", "Weather priority", 0x059F, t.WX_PRIORITY),
    _num("wx_interval", "Weather check every", 0x05A0, 0, 255, "s", 0.1),
    _num("alarm_length", "Alarm length", 0x05A1, unit="s", wide=True),
    _num("alarm_listen", "Listen after alarm", 0x06F7, unit="s", wide=True),
    _num("tone_timeout", "1050 Hz detect timeout", 0x05A3, 0, 255, "s", 0.01),
    _num("tone_threshold", "1050 Hz detect threshold", 0x05A4, 0, 255, "s", 0.01),
) + tuple(
    _flag(f"wx_att{n}", f"Attenuate WX{n + 1} ({f})", 0x059E, 1 << n)
    for n, f in enumerate(t.WX_CHANNELS)
)

ADVANCED: tuple[Field, ...] = (
    _num("sq_timeout_same", "Squelch timeout, same band", 0x06C7, help="Default 10."),
    _num("sq_timeout_diff", "Squelch timeout, other band", 0x06C8, help="Default 15."),
    _num("max_search_tunes", "Search tunes per scan cycle", 0x06C9, wide=True, help="Default 20."),
    _num("rf_fade", "RF fade time", 0x06CB, help="Default 10."),
    _num("sq_delay_scan", "Squelch delay, scan", 0x06CC, help="Default 5."),
    _num("sq_delay_search1", "Squelch delay 1, search", 0x06CE, help="Default 10."),
    _num("sq_delay_search2", "Squelch delay 2, search", 0x06CD, help="Default 5."),
    _num("unmute_am", "Unmute delay, AM", 0x06CF, help="Default 150."),
    _num("unmute_fm", "Unmute delay, FM", 0x06D0, help="Default 50."),
    _num("max_lockouts_range", "Lockouts per search range", 0x06D1, help="Default 5."),
    _num("resume_delay", "Resume delay", 0x06D4, help="Default 20."),
    _num("digital_detect", "Digital detect time", 0x06E5, help="Default 60."),
    _num("noise_threshold", "Noise threshold", 0x06F5, help="Default 20."),
    _num("hd5_fade", "HD5 fade delay", 0x06DB, wide=True, help="Default 2000."),
    _num("hd2_mute", "HD2 mute time", 0x06DD, wide=True, help="Default 500."),
    _num("hd2_qual_analog", "HD2 qualify time, analog", 0x06DF, wide=True, help="Default 75."),
    _num("hd2_qual_digital", "HD2 qualify time, digital", 0x06F3, wide=True, help="Default 100."),
    _num("hd5_search", "HD5 search delay", 0x06E1, wide=True, help="Default 500."),
    _num("hd5_query", "HD5 query interval", 0x06E3, wide=True, help="Default 100."),
    _num("mot_subaudible", "Motorola sub-audible delay", 0x06E6, wide=True, help="Default 150."),
    _num("mot_end_tone", "Motorola end tone threshold", 0x06E8, help="Default 80."),
    Field("mot_pattern", "Motorola end tone pattern", 0x06F9, Kind.HEX16, help="Default 2B2B."),
    _num("edacs_end_tone", "EDACS end tone threshold", 0x06E9, help="Default 10."),
    _num("edacs_gcg", "EDACS GCG unmute delay", 0x06EA, help="Default 18."),
    _num("edacs_holdoff", "EDACS end tone holdoff", 0x06EB, help="Default 35."),
    _num("p25_cc_hd2", "P25 control channel HD2 timeout", 0x06EC, help="Default 30."),
    _num("p25_vc_sq", "P25 voice channel squelch timeout", 0x06ED, help="Default 50."),
    _num("p25_vc_vf", "P25 voice channel VF timeout", 0x06EE, help="Default 100."),
    _num("zm_delay", "ZeroMatic check delay", 0x0599, unit="ms", help="Default 5."),
) + tuple(
    _num(f"zm{n}", label, 0x0589 + 2 * n, 0, 1023, wide=True)
    for n, label in enumerate(
        (
            "ZeroMatic 5 kHz in low",
            "ZeroMatic 5 kHz in high",
            "ZeroMatic 5 kHz out low",
            "ZeroMatic 5 kHz out high",
            "ZeroMatic other in low",
            "ZeroMatic other in high",
            "ZeroMatic other out low",
            "ZeroMatic other out high",
        )
    )
)

QUICK_TEXT: tuple[Field, ...] = tuple(
    Field(f"qtext{n}", f"Quick text {(n + 1) % 10}", 0x0070 + 17 * n, Kind.TEXT, length=16)
    for n in range(10)
)

SCAN_LIST_NAMES: tuple[Field, ...] = tuple(
    Field(f"list{n}", f"List {n}", 0x0132 + 18 * (n - 1), Kind.TEXT, length=16)
    for n in range(1, 21)
)
SCAN_LIST_ENABLED: tuple[Field, ...] = tuple(
    _flag(f"list{n}_on", f"List {n} on", 0x0132 + 18 * (n - 1) + 17, 0x01) for n in range(1, 21)
)

SAME_AT = 0x05A5
SAME_STRIDE = 29
SAME_COUNT = 10


def same_fields(entry: int) -> tuple[Field, ...]:
    """Return the Fields of one weather SAME entry.

    Args:
        entry: 0..9.
    """
    base = SAME_AT + SAME_STRIDE * entry
    return (
        _flag(f"same{entry}_on", "On", base + 0x1C, 0x10),
        Field(f"same{entry}_name", "Name", base, Kind.TEXT, length=16),
        Field(f"same{entry}_loc", "Location code", base + 0x11, Kind.TEXT, length=6),
        Field(f"same{entry}_event", "Event", base + 0x18, Kind.TEXT, length=3),
        _pick(f"same{entry}_alert", "Alert", base + 0x1C, t.SAME_ALERTS, mask=0x0E),
        _flag(f"same{entry}_lockout", "Locked out", base + 0x1C, 0x01),
    )


def check_same_location(code: str) -> Result[str]:
    """Check a SAME location code: six digits, with * for "any".

    Args:
        code: What the person typed.
    """
    if len(code) != 6 or any(c not in "0123456789*" for c in code):
        return Err("bad_code", "A SAME location is 6 digits; use * for any digit (****** = all).")
    return code


SECTIONS: tuple[Section, ...] = (
    ("Display", DISPLAY),
    ("Sound", SOUND),
    ("Battery", BATTERY),
    ("Scanning and priority", SCANNING),
    ("Signal bars", SIGNAL_BARS),
    ("Desktop model (WS1065) only", DESKTOP),
)

LED_PRESETS_AT = 0x011A


def led_presets(image: bytes) -> tuple[tuple[int, int, int], ...]:
    """Return the eight LED color presets as (red, green, blue), 0-255 each.

    Args:
        image: A whole image.
    """
    return tuple(
        (image[LED_PRESETS_AT + 3 * n], image[LED_PRESETS_AT + 3 * n + 1], image[LED_PRESETS_AT + 3 * n + 2])
        for n in range(8)
    )


def set_led_preset(image: bytes, preset: int, rgb: tuple[int, int, int]) -> bytes:
    """Return a copy of the image with one LED color preset changed.

    Args:
        image: A whole image.
        preset: 0..7, the number objects choose as their LED color.
        rgb: The new red, green and blue, 0-255 each.
    """
    return put(image, LED_PRESETS_AT + 3 * preset, bytes(rgb))


LOCKOUTS_AT = 0x029B
LOCKOUT_CAPACITY = 250


def lockouts(image: bytes) -> tuple[int, ...]:
    """Return the search lockout frequencies, in 625 Hz steps, ascending.

    Args:
        image: A whole image. The list ends at the first zero entry.
    """
    found: list[int] = []
    for n in range(LOCKOUT_CAPACITY):
        value = u24(image, LOCKOUTS_AT + 3 * n)
        if value == 0:
            break
        found.append(value)
    return tuple(found)


def set_lockouts(image: bytes, freqs: tuple[int, ...]) -> Result[bytes]:
    """Return a copy of the image holding exactly these lockouts, sorted, zero-filled.

    Args:
        image: A whole image.
        freqs: Frequencies in 625 Hz steps; duplicates are dropped.

    Returns:
        The new image, or an Err of kind ``too_many`` past 250 entries.
    """
    unique = tuple(sorted(set(f for f in freqs if f > 0)))
    if len(unique) > LOCKOUT_CAPACITY:
        return Err("too_many", f"The scanner holds at most {LOCKOUT_CAPACITY} search lockouts.")
    packed = b"".join(le(f, 3) for f in unique).ljust(3 * LOCKOUT_CAPACITY, b"\x00")
    return put(image, LOCKOUTS_AT, packed)
