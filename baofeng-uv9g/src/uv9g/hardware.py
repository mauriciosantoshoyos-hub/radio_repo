"""The UV-9G's physical parts, keys, display icons and menu, for the Learn tab.

Facts come from the Baofeng UV-9G user manual (manualslib.com manual
3458615): the numbered radio overview, the key table, the display icon
list and the menu list. Positions in the drawing are a guide, not a
measured layout, and which side the accessory jack is on is not stated in
the manual (drawn on the right). See spec: Learn, Hardware.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Part:
    """One part of the radio, as drawn and explained in the Learn tab.

    Attributes:
        number: The number the manual's overview gives it.
        name: The manual's name.
        view: Where it is drawn: ``top``, ``front``, ``left`` (PTT side) or ``right``.
        box: (x, y, width, height) in the drawing, each 0 to 1 of the view.
        what: What it does, in plain words.
    """

    number: int
    name: str
    view: str
    box: tuple[float, float, float, float]
    what: str


@dataclass(frozen=True, slots=True)
class Key:
    """A key or knob, with what a short and a long press do.

    Attributes:
        name: As printed on the radio, such as ``MENU``.
        short: What a short press does.
        long: What holding it does, or empty.
    """

    name: str
    short: str
    long: str = ""


PARTS: tuple[Part, ...] = (
    Part(1, "Antenna", "top", (0.10, 0.00, 0.08, 1.00),
         "Screws onto the top. Always have it on before you press PTT; "
         "transmitting without it can damage the radio."),
    Part(2, "LED", "top", (0.32, 0.50, 0.10, 0.40),
         "Lights red while you transmit and green while you receive."),
    Part(3, "Flashlight", "top", (0.46, 0.50, 0.12, 0.40),
         "A small torch. Turn it on with the SK2 side key."),
    Part(4, "SOS", "top", (0.62, 0.45, 0.12, 0.45),
         "Hold about 5 seconds for the alarm (loud tone); press again to stop. "
         "Held together with PTT it sends a 1750 Hz tone that some repeaters need."),
    Part(5, "Power / volume knob", "top", (0.78, 0.25, 0.16, 0.65),
         "Turn clockwise until it clicks to switch on (two beeps), keep turning for "
         "more volume. Turn fully back to switch off."),
    Part(6, "Speaker", "front", (0.12, 0.30, 0.76, 0.12),
         "Where you hear the radio."),
    Part(7, "Microphone", "front", (0.45, 0.93, 0.10, 0.04),
         "Speak here, a few centimetres away, while holding PTT."),
    Part(8, "LCD display", "front", (0.12, 0.08, 0.76, 0.20),
         "Shows the channel, frequency or name, and the status icons."),
    Part(9, "EXIT", "front", (0.73, 0.47, 0.17, 0.07),
         "Leaves a menu. In normal use it switches between the top (A) and bottom (B) line."),
    Part(10, "# (lock)", "front", (0.66, 0.84, 0.20, 0.07),
         "Press to step power High, Mid, Low. Hold 2 seconds to lock or unlock the keys."),
    Part(11, "PTT", "left", (0.10, 0.22, 0.80, 0.22),
         "Push To Talk: hold to transmit, let go to listen."),
    Part(12, "SK1", "left", (0.10, 0.50, 0.80, 0.09),
         "Side key 1: turns the broadcast FM radio on or off."),
    Part(13, "SK2", "left", (0.10, 0.62, 0.80, 0.09),
         "Side key 2: flashlight, then strobe, then off. Hold it to monitor "
         "(hear a weak signal with the squelch open)."),
    Part(14, "▲ / ▼", "front", (0.30, 0.47, 0.40, 0.07),
         "Step the channel or frequency up or down. Hold for fast steps. In a menu, "
         "pick the item or value."),
    Part(15, "MENU", "front", (0.10, 0.47, 0.17, 0.07),
         "Opens the menu and confirms a choice. Hold it while switching on to change "
         "between channel mode and frequency mode."),
    Part(16, "*SCAN", "front", (0.14, 0.84, 0.20, 0.07),
         "Press for reverse (listen on a repeater's input). Hold 2 seconds to scan."),
    Part(17, "MIC/SP jack", "right", (0.10, 0.30, 0.80, 0.16),
         "Screw-on accessory jack under a cover. The programming cable and a speaker-mic "
         "plug in here. Keep the cover on when nothing is plugged in."),
    Part(18, "Battery pack", "right", (0.10, 0.70, 0.80, 0.22),
         "1800 mAh lithium-ion. Charge it in the supplied desktop charger."),
    Part(19, "Battery latch", "right", (0.10, 0.94, 0.80, 0.05),
         "On the back, at the bottom: slide it to take the battery off."),
)

KEYS: tuple[Key, ...] = (
    Key("Power / volume knob", "Switch on and set the volume.", "Turn fully back to switch off."),
    Key("PTT", "Hold to talk, let go to listen."),
    Key("SK1", "Broadcast FM radio on or off."),
    Key("SK2", "Flashlight, strobe, off.", "Monitor: open the squelch."),
    Key("SOS", "", "About 5 s: alarm on (press again to stop)."),
    Key("MENU", "Open the menu; confirm.", "While switching on: channel or frequency mode."),
    Key("▲ / ▼", "One step up or down.", "Fast steps."),
    Key("EXIT", "Leave the menu; switch A and B lines.", ""),
    Key("*SCAN", "Reverse (listen on the input).", "About 2 s: start scanning."),
    Key("#", "Power High / Mid / Low.", "About 2 s: lock or unlock the keys."),
    Key("0", "Digit 0.", "About 2 s: show battery voltage."),
    Key("1–9", "Type digits; while talking, send DTMF tones."),
    Key("PTT + SOS", "Send the 1750 Hz repeater tone."),
)

#: Display icons in the manual's order.
ICONS: tuple[tuple[str, str], ...] = (
    ("CT / DCS", "A CTCSS or DCS tone is set."),
    ("Bars", "How strong the received signal is."),
    ("L", "Low power is chosen."),
    ("D", "Dual watch is on (listens to both lines)."),
    ("VOX", "Voice-operated transmit is on."),
    ("+", "Positive offset (repeater channel)."),
    ("−", "Negative offset."),
    ("R", "Reverse is on."),
    ("N", "Narrow bandwidth (no icon means wide)."),
    ("Key", "The keys are locked."),
    ("Battery", "Battery level; blinks when nearly empty, and then transmit is blocked."),
    ("Small digits", "The channel number."),
    ("Big digits", "Frequency, channel name or the menu setting."),
)

#: Menu numbers and names from the manual (MENU, number, MENU jumps straight there).
MENU: tuple[tuple[int, str, str], ...] = (
    (0, "SQL", "Squelch level"), (1, "STEP", "Tuning step"), (2, "TXP", "Transmit power"),
    (3, "SAVE", "Battery saver"), (4, "VOX", "Voice transmit"), (5, "WN", "Wide or narrow"),
    (6, "ABR", "Backlight time"), (7, "TDR", "Dual watch"), (8, "BEEP", "Key beep"),
    (9, "TOT", "Transmit time limit"), (10, "R-DCS", "Receive DCS"),
    (11, "R-CTCS", "Receive CTCSS"), (12, "T-DCS", "Transmit DCS"),
    (13, "T-CTCS", "Transmit CTCSS"), (14, "VOICE", "Voice prompts"), (15, "ANI-ID", "ANI code"),
    (16, "DTMFST", "DTMF sidetone"), (17, "S-CODE", "Signal code"),
    (18, "SC-REV", "Scan resume"), (19, "PTT-ID", "When to send PTT ID"),
    (20, "PTT-LT", "PTT ID delay"), (21, "MDF-A", "Line A shows"), (22, "MDF-B", "Line B shows"),
    (23, "BCL", "Busy lockout"), (24, "AUTOLK", "Automatic key lock"),
    (25, "SFT-D", "Offset direction"), (26, "OFFSET", "Offset amount"),
    (27, "MEM-CH", "Store a channel"), (28, "DEL-CH", "Delete a channel"),
    (29, "WT-LED", "Standby color"), (30, "RX-LED", "Receive color"), (31, "TX-LED", "Transmit color"),
    (32, "AL-MOD", "Alarm mode"), (33, "BAND", "Band"), (34, "TDR-AB", "Dual watch TX side"),
    (35, "STE", "Squelch tail"), (36, "RP-STE", "Repeater squelch tail"),
    (37, "RPT-RL", "Repeater tail delay"), (38, "PONMSG", "Power-on message"),
    (39, "ROGER", "Roger beep"), (40, "RESET", "Restore defaults"), (41, "R-TONE", "Repeater tone"),
)


def part_at(view: str, x: float, y: float) -> int:
    """Return the number of the part drawn at a point, or 0 for none.

    Args:
        view: ``top``, ``front``, ``left`` or ``right``.
        x: Point across the view, 0 to 1.
        y: Point down the view, 0 to 1.
    """
    for part in PARTS:
        px, py, pw, ph = part.box
        if part.view == view and px <= x <= px + pw and py <= y <= py + ph:
            return part.number
    return 0


def part_by_number(number: int) -> Part:
    """Return the part with a manual number.

    Args:
        number: 1 to 19.

    Raises:
        KeyError: When no part has that number (a bug in the caller).
    """
    for part in PARTS:
        if part.number == number:
            return part
    raise KeyError(number)
