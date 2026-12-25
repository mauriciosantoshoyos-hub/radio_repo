"""The live control panel's actions as data: each is a short key sequence (see spec: Live panel).

The scanner's remote protocol has only Get Status, Get Screen, Send Key and
Tune. So every one-click action is a sequence of the scanner's own keys,
sent with the gaps the scanner needs.
"""

from __future__ import annotations

from dataclasses import dataclass

from ws1040.core import objects as o
from ws1040.core.freq import STEP_HZ, parse_mhz
from ws1040.core.remote import KEYS
from ws1040.core.result import Err, Result

FUNC_GAP = 0.3  # seconds after FUNC, so the F icon is up before the next key
KEY_GAP = 0.2  # the shortest gap the scanner takes between keys


@dataclass(frozen=True, slots=True)
class Action:
    """One button on the live panel.

    Attributes:
        key: Stable id.
        label: Button text.
        group: Which box the button sits in.
        keys: The scanner keys it presses, in order.
        help: Tooltip: what happens on the scanner.
    """

    key: str
    label: str
    group: str
    keys: tuple[str, ...]
    help: str


ACTIONS: tuple[Action, ...] = (
    Action("scan", "Scan", "Listen", ("SCAN",), "Scan the scan lists that are on."),
    Action("hold", "Hold / resume", "Listen", ("PSE",), "Stay on what is playing; press again to carry on."),
    Action("manual", "Manual", "Listen", ("MAN",), "Manual mode: stay on one channel."),
    Action("last", "Back to last hit", "Listen", ("FUNC", "TUNE"), "Go to the frequency scanning last stopped on."),
    Action("fav", "Scan Favorites", "Listen", ("FAV",), "Scan only the Favorites list."),
    Action("weather", "Weather", "Listen", ("WX",), "Scan the NOAA weather channels."),
    Action("skywarn", "Skywarn", "Listen", ("FUNC", "WX"), "Scan the storm spotter channels."),
    Action("search", "Search", "Find", ("SRCH",), "Search mode; again to step through your searches."),
    Action("sweeper", "Spectrum Sweeper", "Find", ("FUNC", "SCAN"), "Jump to strong signals nearby."),
    Action("lockout", "Lock out (temporary)", "This channel", ("L/O",), "Skip what is playing until power off."),
    Action("lockout_perm", "Lock out (permanent)", "This channel", ("FUNC", "L/O"), "Skip what is playing for good."),
    Action("priority", "Make priority", "This channel", ("PRI",), "Check what is playing every few seconds."),
    Action("add_fav", "Add to Favorites", "This channel", ("FUNC", "FAV"), "Put what is playing in Favorites."),
    Action("att", "Attenuator", "This channel", ("ATT",), "20 dB attenuator on or off for what is playing."),
    Action("pri_scan", "Priority checking on/off", "Scanner", ("FUNC", "PRI"), "Priority checking for the whole scanner."),
    Action("global_att", "Global attenuator", "Scanner", ("FUNC", "ATT"), "Attenuator on or off for everything."),
    Action("light", "Backlight", "Scanner", ("LIGHT",), "Turn the backlight on."),
    Action("keylock", "Key lock", "Scanner", ("FUNC", "LIGHT"), "Lock or unlock the scanner's keypad."),
)

NOT_REMOTE = (
    "Volume and squelch: they are knobs, so only your hand can turn them.",
    "Jumping straight to a talkgroup: the scanner has no command for it; use Manual and scroll, or Hold when it plays.",
    "Changing a search range or any setting: do it on its page in the app, then Write to scanner.",
    "Holding a key down: the cable only sends single presses.",
)


def action(key: str) -> Action:
    """Return the action with a key.

    Args:
        key: Action.key; a missing key is a bug.
    """
    return next(a for a in ACTIONS if a.key == key)


def list_keys(n: int) -> Result[tuple[str, ...]]:
    """Return the keys that switch scan list n on or off while scanning.

    Args:
        n: 1-20. Lists 1-9 are their digit, 10 is 0, 11-20 are FUNC then the last digit.
    """
    if not 1 <= n <= 20:
        return Err("bad_list", "Scan lists are numbered 1 to 20.")
    digit = str(n % 10)
    return (digit,) if n <= 10 else ("FUNC", digit)


def tune_keys(text: str) -> Result[tuple[str, ...]]:
    """Return the keys that tune the scanner straight to a frequency (Tune mode).

    Args:
        text: MHz, such as "154.430". It is checked like any frequency the app stores.

    Returns:
        TUNE, the digits with the decimal point, ENT; or an Err from parse_mhz.
    """
    units = parse_mhz(text)
    if isinstance(units, Err):
        return units
    hz = units * STEP_HZ
    whole, frac = divmod(hz, 1_000_000)
    digits = f"{whole}.{frac:06d}".rstrip("0").rstrip(".")
    return ("TUNE",) + tuple(digits) + ("ENT",)


def gap_after(key: str) -> float:
    """Return how long to wait after pressing a key.

    Args:
        key: A name from remote.KEYS.
    """
    return FUNC_GAP if key == "FUNC" else KEY_GAP


def valid(keys: tuple[str, ...]) -> bool:
    """Return True when every key in a sequence is a real scanner key.

    Args:
        keys: Key names.
    """
    return all(k in KEYS for k in keys)


def channel_at(image: bytes, hz: int) -> o.Thing | None:
    """Return the programmed channel on a frequency, if any (for "now playing").

    Args:
        image: The memory open in the app.
        hz: The frequency the scanner reports, in Hz.
    """
    if hz <= 0 or hz % STEP_HZ:
        return None
    units = hz // STEP_HZ
    return next(
        (x for x in o.of_kind(o.things(image), o.ObjKind.CHANNEL) if x.stream[0x1A:0x1D] == units.to_bytes(3, "little")),
        None,
    )


def signal_percent(rssi: int) -> int:
    """Return a signal reading as 0-100 for a meter.

    The scanner's raw reading sat around 145-195 with nothing received and near
    370 on a signal (OpenPSR notes); the scale between is a guess.

    Args:
        rssi: The raw reading from the status reply.
    """
    return max(0, min(100, round((rssi - 180) * 100 / (420 - 180))))
