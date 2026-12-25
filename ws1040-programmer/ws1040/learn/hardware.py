"""The WS1040's controls: what each does, and where the drawing puts it.

Facts come from the WS1040 owner's manual. The drawing is a simplified layout
(see spec: Learn, Hardware drawing); positions are approximate, names are the
manual's. Coordinates are fractions of the drawing's width and height.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class Shape(Enum):
    """How a part is drawn."""

    KEY = "key"
    KNOB = "knob"
    JACK = "jack"
    SCREEN = "screen"
    LIGHT = "light"
    PAD = "pad"


@dataclass(frozen=True, slots=True)
class Part:
    """One control, jack or display element.

    Attributes:
        key: Stable id; for keypad keys the remote-control key name.
        label: What is printed on the scanner (or a short name for the part).
        shape: How the drawing shows it.
        x: Left edge, 0-1 of the drawing width.
        y: Top edge, 0-1 of the drawing height.
        w: Width, 0-1.
        h: Height, 0-1.
        press: What it does on its own, in plain words.
        func: What it does after FUNC, or "" when nothing.
    """

    key: str
    label: str
    shape: Shape
    x: float
    y: float
    w: float
    h: float
    press: str
    func: str = ""


_K = 0.155  # key width
_H = 0.052  # key height
_COLS = (0.13, 0.31, 0.49, 0.67)


def _key(key: str, label: str, col: int, y: float, press: str, func: str = "") -> Part:
    """Return a keypad key in one of the four columns.

    Args:
        key: Part.key.
        label: Printed label.
        col: Column 0-3.
        y: Top edge.
        press: What it does.
        func: What FUNC then this key does.
    """
    return Part(key, label, Shape.KEY, _COLS[col], y, _K, _H, press, func)


PARTS: tuple[Part, ...] = (
    Part("antenna", "Antenna (BNC)", Shape.JACK, 0.16, 0.0, 0.12, 0.05,
         "Screw-on BNC connector for the rubber antenna, or an outside 50-ohm antenna on coax. "
         "Always connect an antenna before turning the scanner on."),
    Part("squelch", "SQUELCH", Shape.KNOB, 0.40, 0.0, 0.13, 0.05,
         "Sets how strong a signal must be before you hear it. Turn left until you hear hiss, "
         "then right just past where the hiss stops."),
    Part("volume", "VOLUME", Shape.KNOB, 0.60, 0.0, 0.13, 0.05,
         "Turning it from off switches the scanner on, then sets loudness. The manual does not "
         "describe turning off; on knobs like this you turn it fully left until it clicks."),
    Part("phones", "Headphone jack", Shape.JACK, 0.80, 0.0, 0.09, 0.05,
         "3.5 mm jack for headphones or an amplified speaker. Plugging in turns off the built-in speaker."),
    Part("led", "Alert LED", Shape.LIGHT, 0.45, 0.075, 0.10, 0.025,
         "Lights or flashes when a channel set to light it is active, in the color you chose. "
         "Weather alerts use red for warnings, yellow for watches and blue for tests."),
    Part("lcd", "Display", Shape.SCREEN, 0.10, 0.11, 0.80, 0.20,
         "Four lines of 16 characters with icons. The bottom line names what F1, F2 and F3 do right now."),
    Part("F1", "F1", Shape.KEY, 0.13, 0.335, _K, 0.04, "Soft key: does what the display shows above it."),
    Part("F2", "F2", Shape.KEY, 0.4225, 0.335, _K, 0.04, "Soft key: does what the display shows above it."),
    Part("F3", "F3", Shape.KEY, 0.715, 0.335, _K, 0.04, "Soft key: does what the display shows above it."),
    Part("pad", "Four-way pad and SEL", Shape.PAD, 0.36, 0.39, 0.28, 0.12,
         "Up and down scroll through channels and menu items; left and right change a setting. "
         "SEL in the middle picks the highlighted item."),
    _key("FUNC", "FUNC", 0, 0.40, "Shift key: press and let go, then press a second key for its other job. "
         "The F icon shows while it is waiting."),
    _key("LIGHT", "Light", 3, 0.40, "Turns the backlight on (how long is set in the global settings). "
         "The manual's key list leaves this key's printed label out.", "Locks the keypad so nothing changes by accident."),
    _key("PGM", "PGM", 0, 0.46, "Program mode: change settings and channels on the scanner itself.",
         "Opens V-Scanner: store or load one of the 21 saved copies of the memory."),
    _key("L/O", "L/OUT", 3, 0.46, "Temporarily locks out what is playing now (skipped until you turn the scanner off). "
         "Press again on it to undo.", "Locks it out permanently (stays skipped). Do it again to undo."),
    _key("SCAN", "SCAN", 0, 0.535, "Starts scanning the scan lists that are switched on.", "Starts the Spectrum Sweeper."),
    _key("MAN", "MAN", 1, 0.535, "Manual mode: stay on one channel or talkgroup. Scroll with the pad, pick with SEL."),
    _key("SRCH", "SRCH", 2, 0.535, "Search mode; press again to step through the searches you programmed."),
    _key("PSE", "PSE", 3, 0.535, "Pause: stop on what is playing now. PSE or SCAN carries on."),
    _key("TUNE", "TUNE", 0, 0.595, "Type a frequency to listen to directly; pick AM, FM or NFM with the MODE soft key, finish with ENT.",
         "Goes to the frequency it last stopped on while scanning."),
    _key("WX", "WX", 1, 0.595, "Weather mode: scans the seven NOAA weather channels.", "Starts SKYWARN (storm spotter channels)."),
    _key("PRI", "PRI", 2, 0.595, "Makes what is playing a priority channel, checked every few seconds.",
         "Turns priority checking on or off for the whole scanner."),
    _key("FAV", "FAV", 3, 0.595, "Scans only your Favorites list.", "Adds what is playing to Favorites."),
    _key("ATT", "ATT", 0, 0.655, "Attenuator (20 dB) on or off for what is playing: cuts strong nearby signals that sound garbled.",
         "Global attenuator on or off for everything (G icon)."),
    _key("1", "1", 1, 0.655, "Digit 1. While scanning: switches scan list 1 on or off.", "While scanning: list 11."),
    _key("2", "2", 2, 0.655, "Digit 2. While scanning: scan list 2.", "While scanning: list 12."),
    _key("3", "3", 3, 0.655, "Digit 3. While scanning: scan list 3.", "While scanning: list 13."),
    _key("4", "4", 1, 0.715, "Digit 4. While scanning: scan list 4.", "While scanning: list 14."),
    _key("5", "5", 2, 0.715, "Digit 5. While scanning: scan list 5.", "While scanning: list 15."),
    _key("6", "6", 3, 0.715, "Digit 6. While scanning: scan list 6.", "While scanning: list 16."),
    _key("7", "7", 1, 0.775, "Digit 7. While scanning: scan list 7.", "While scanning: list 17."),
    _key("8", "8", 2, 0.775, "Digit 8. While scanning: scan list 8.", "While scanning: list 18."),
    _key("9", "9", 3, 0.775, "Digit 9. While scanning: scan list 9.", "While scanning: list 19."),
    _key("CLR", "CL", 1, 0.835, "Backspace while typing.", "Clears the whole field; in Program mode, deletes the object."),
    _key("0", "0", 2, 0.835, "Digit 0. While scanning: scan list 10.", "While scanning: list 20."),
    _key("ENT", "ENT", 3, 0.835, "Enter: confirms a typed frequency in Tune mode."),
    Part("pcif", "PC/IF port", Shape.JACK, 0.13, 0.92, 0.22, 0.05,
         "Where the USB programming cable plugs in (this app talks through it). Also used for scanner-to-scanner "
         "cloning, but never use the Clone menu with a computer."),
    Part("dc", "PWR DC 9V", Shape.JACK, 0.40, 0.92, 0.22, 0.05,
         "9 V DC, 400 mA adapter, positive center. Powers the scanner and charges rechargeable batteries "
         "(only in the yellow holder)."),
    Part("battery", "Batteries (back)", Shape.JACK, 0.67, 0.92, 0.22, 0.05,
         "Four AA cells. Black holder: alkaline. Yellow holder: rechargeable NiMH or NiCd. Tell the scanner "
         "which in PGM, GLOB, Battery (or on this app's Settings page)."),
)

ICONS: tuple[tuple[str, str], ...] = (
    ("F", "FUNC was pressed; the next key does its second job."),
    ("T", "Receiving a trunked system's control channel."),
    ("G", "Global attenuator is on."),
    ("A", "Attenuator is on for this channel."),
    ("S", "Squelch is open: something is being received."),
    ("Signal bars", "Signal strength."),
    ("Battery", "Flashes while charging, steady when low, flashes fast when about to die."),
    ("Arrows", "Which way scanning or searching is going."),
    ("l (small, flashing)", "This channel is temporarily locked out."),
    ("L (capital)", "This channel is permanently locked out."),
)


def part(key: str) -> Part | None:
    """Return the part with a given key, or None.

    Args:
        key: Part.key.
    """
    return next((p for p in PARTS if p.key == key), None)


def part_at(x: float, y: float) -> Part | None:
    """Return the part under a point of the drawing, or None.

    Args:
        x: 0-1 across the drawing.
        y: 0-1 down the drawing.
    """
    return next((p for p in PARTS if p.x <= x <= p.x + p.w and p.y <= y <= p.y + p.h), None)
