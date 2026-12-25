"""The Learn tab's lessons and glossary, as plain data.

Written for someone new to radio. Rules are quoted from the FCC's GMRS
rules (47 CFR Part 95 Subpart E) with the section named; nothing here
gives a number the rules don't. Radio facts come from the UV-9G manual
(see `uv9g.hardware`). See spec: Learn.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Union


@dataclass(frozen=True, slots=True)
class Para:
    """A paragraph.

    Attributes:
        text: The words.
    """

    text: str


@dataclass(frozen=True, slots=True)
class Head:
    """A small heading inside a lesson.

    Attributes:
        text: The words.
    """

    text: str


@dataclass(frozen=True, slots=True)
class Bullets:
    """A list without numbers.

    Attributes:
        items: One line each.
    """

    items: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Steps:
    """A numbered list of things to do, in order.

    Attributes:
        items: One step each.
    """

    items: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Tip:
    """A highlighted hint or warning.

    Attributes:
        text: The words.
    """

    text: str


@dataclass(frozen=True, slots=True)
class Rule:
    """A rule and where it comes from.

    Attributes:
        text: The rule in plain words.
        source: Where it is written, such as ``47 CFR 95.1751``.
    """

    text: str
    source: str


@dataclass(frozen=True, slots=True)
class Show:
    """A drawn or generated part: ``diagram``, ``keys``, ``icons``, ``menu``, ``glossary`` or ``repeater``.

    Attributes:
        what: Which one.
    """

    what: str


@dataclass(frozen=True, slots=True)
class Try:
    """A button that takes the user to the matching place in the app.

    Attributes:
        action: One of `ACTIONS`.
        label: The button's words.
    """

    action: str
    label: str


@dataclass(frozen=True, slots=True)
class Link:
    """A web link that opens in the browser.

    Attributes:
        label: What it is, such as ``47 CFR Part 95 Subpart E``.
        url: The address.
        note: One line on what is there.
    """

    label: str
    url: str
    note: str = ""


Block = Union[Para, Head, Bullets, Steps, Tip, Rule, Show, Try, Link]

#: What a Try button can do (the Learn tab maps each to an app command).
ACTIONS: frozenset[str] = frozenset(
    {"channels", "settings", "backups", "template", "demo", "read", "rules"})
SHOWS: frozenset[str] = frozenset({"diagram", "keys", "icons", "menu", "glossary", "repeater"})


@dataclass(frozen=True, slots=True)
class Lesson:
    """One page of the tutorial.

    Attributes:
        key: Stable id.
        section: The group it is listed under.
        title: Its title.
        blocks: What it says, in order.
    """

    key: str
    section: str
    title: str
    blocks: tuple[Block, ...]


SECTIONS: tuple[str, ...] = (
    "Start here", "Your UV-9G", "Radio basics", "GMRS", "Using this app", "Look it up",
)

LESSONS: tuple[Lesson, ...] = (
    Lesson("welcome", "Start here", "Welcome", (
        Para("This tutorial explains the radio words this app uses, how to use the UV-9G "
             "with its own buttons, and how to set it up for GMRS. Each lesson is short. "
             "Use Next and Back at the bottom, or pick a lesson on the left."),
        Para("You can practise everything with the Demo radio: pick \"Demo radio (no cable)\" "
             "in the Port list at the top. It behaves like a radio but nothing real is changed."),
        Try("demo", "Choose the Demo radio"),
        Tip("Words with a meaning of their own are explained in the Glossary at the end."),
    )),
    Lesson("overview", "Start here", "How channels work (overview)", (
        Para("The whole picture on one page: channels, the GMRS channel groups, repeaters, "
             "tones, scanning and the two display lines. Later lessons go into each part."),
        Head("Frequency and channel"),
        Para("A frequency is the \"station\" you hear and talk on, such as 462.5750 MHz. Two "
             "radios hear each other only on the same frequency."),
        Para("A channel is one of the radio's 128 saved slots. It remembers a frequency and its "
             "settings, so you pick a name instead of typing numbers. Each setting is a column "
             "in the Channels tab:"),
        Bullets((
            "Name: what the radio shows, such as GMRS20 or PSL RPT.",
            "RX MHz: the frequency you listen on.",
            "Duplex and Offset / TX: whether you transmit on the same frequency (Simplex) or "
            "5 MHz higher (+ Offset, for a repeater).",
            "TX tone and RX tone: the tone you send, and the tone you require to hear a signal.",
            "Power: High (5 W), Mid (1 W) or Low (0.5 W).",
            "Width: Wide or Narrow.",
            "Scan: whether scanning stops on this channel.",
        )),
        Head("The GMRS channels"),
        Bullets((
            "Channels 1–7 (462.5625–462.7125 MHz): shared with FRS walkie-talkies. "
            "Up to 5 W ERP, wide.",
            "Channels 8–14 (467.5625–467.7125 MHz): shared with FRS. Handhelds only, up to "
            "0.5 W ERP, narrow. Talk direct only: no repeaters here. On the UV-9G use Low.",
            "Channels 15–22 (462.5500–462.7250 MHz): the main channels. Up to 50 W, wide. "
            "They are also the 8 repeater outputs.",
            "Repeater inputs (467.5500–467.7250 MHz): 5 MHz above channels 15–22. Your radio "
            "transmits here only to reach a repeater (or for a brief test).",
        )),
        Rule("Mobile, base and repeater stations may use up to 50 W on the main channels; "
             "channels 1–7 allow 5 W ERP; on channels 8–14 a handheld may use 0.5 W ERP.",
             "47 CFR 95.1767"),
        Rule("Main channels and channels 1–7 may be 20 kHz wide (Wide); channels 8–14 at most "
             "12.5 kHz (Narrow).", "47 CFR 95.1773"),
        Rule("Only handhelds may transmit on channels 8–14, and repeaters may not use channels "
             "1–14. Radios use the 467 main channels only through a repeater or for brief tests.",
             "47 CFR 95.1763"),
        Head("Weather channels"),
        Para("NOAA weather radio broadcasts forecasts and warnings on seven US frequencies, "
             "162.400 to 162.550 MHz (WX1 to WX7). They are receive only: set them to TX off."),
        Head("Simplex and repeaters"),
        Para("Simplex means radio to radio on one frequency. A repeater is a station on a tall "
             "tower that hears you and sends you out again, much farther."),
        Show("repeater"),
        Para("GMRS has 8 repeater pairs. The repeater listens on 467 MHz (its input) and repeats "
             "on the matching 462 MHz (its output). Your radio does the switch for you: a "
             "repeater channel has Duplex + Offset 5 MHz, so it listens on 462 and transmits on 467."),
        Head("Tones: the repeater's password"),
        Para("A tone (CTCSS) is a low hum under 250 Hz that your radio sends along with your "
             "voice. Receivers filter it out so you don't hear it, but they can detect it. A "
             "repeater opens only for its own tone, like a password. Some repeaters use a DCS "
             "digital code instead; it works the same way."),
        Bullets((
            "TX tone: what you send. You need the repeater's tone only to talk through it.",
            "RX tone: only a filter. With it set, your radio stays quiet unless the signal "
            "carries that tone. To just listen, leave it at None.",
            "A tone is not privacy: anyone with no RX tone set hears you.",
        )),
        Head("Many repeaters share the same 8 pairs"),
        Para("Repeaters in different towns reuse the same 8 pairs and are told apart by their "
             "tones. Nearby ones on the same pair can clash, so owners coordinate. Pick the one "
             "that comes in strongest at your house."),
        Para("Give each repeater you want its own slot, named for it, with its tone, even if two "
             "share a frequency. Find them on myGMRS.com (a free account shows tones, or ask the "
             "owner) or RepeaterBook's GMRS list."),
        Head("Hearing every repeater at once"),
        Para("The 8 repeater outputs are the same frequencies as channels 15–22. Scan channels "
             "15–22 with no RX tone and you hear every repeater in range, plus people talking direct."),
        Para("On channels 15–22 you transmit on the 462 side, so a repeater never repeats you "
             "there, tone or not: you talk radio to radio. Listen first before you talk, since "
             "these are also repeater outputs."),
        Head("Scanning"),
        Steps((
            "Be in channel mode.",
            "Hold *SCAN for about 2 seconds.",
            "The radio steps through the channels and stops on one with a signal.",
            "Press any key to stop scanning.",
        )),
        Para("Channels with Scan off (the Scan column) are skipped. Menu 18 (SC-REV) sets when "
             "scanning carries on after it stops on a signal."),
        Head("The two display lines and dual watch"),
        Para("The screen shows two lines, A (top) and B (bottom). The active line is the one you "
             "transmit on, and EXIT switches between A and B. Dual watch (menu 7, TDR; the screen "
             "shows D) listens to both lines; turn it off to hear only one channel."),
        Try("template", "Add GMRS and weather channels"),
        Try("rules", "Open the GMRS Rules tab"),
    )),
    Lesson("parts", "Your UV-9G", "The radio at a glance", (
        Para("The drawing shows the parts the manual numbers 1 to 19. Click a part to read "
             "what it does. The drawing is a guide: exact positions on your radio may differ a little."),
        Show("diagram"),
    )),
    Lesson("keys", "Your UV-9G", "Keys and knobs", (
        Para("Most keys do one thing when you press them and another when you hold them for "
             "about two seconds."),
        Show("keys"),
    )),
    Lesson("display", "Your UV-9G", "The display", (
        Para("The screen has two lines, A (top) and B (bottom). EXIT switches which one you "
             "talk on. Small icons tell you what is turned on:"),
        Show("icons"),
    )),
    Lesson("by-hand", "Your UV-9G", "Everyday use", (
        Head("Turn it on"),
        Para("Screw the antenna on first. Turn the top knob clockwise until it clicks; two beeps "
             "mean it is on. Keep turning for more volume."),
        Head("Talk and listen"),
        Para("Hold PTT, wait a moment, then speak a few centimetres from the microphone. Let go "
             "to listen. The LED is red while you transmit and green when a signal comes in."),
        Head("Channel mode and frequency mode"),
        Para("In channel mode the radio shows your saved channels; in frequency mode (VFO) you can "
             "tune any frequency. To switch, turn the radio off, then hold MENU while turning it on. "
             "Channel mode is the one for everyday use."),
        Head("Handy keys"),
        Bullets((
            "▲ / ▼: next or previous channel.",
            "#: power High, Mid, Low. Hold #: lock or unlock the keys.",
            "Hold *SCAN: scan the channels in the scan list. Press any key to stop.",
            "SK2: flashlight. Hold SK2: monitor (hear very weak signals).",
            "SK1: broadcast FM radio.",
        )),
        Tip("Hold SOS only in an emergency: it starts a loud alarm. Press it again to stop."),
    )),
    Lesson("menu", "Your UV-9G", "Changing a setting by hand", (
        Para("Everything this app does can also be set on the radio, one setting at a time, "
             "through its numbered menu."),
        Steps((
            "Press MENU.",
            "Use ▲ / ▼ to find the item, or type its number.",
            "Press MENU to open it.",
            "Use ▲ / ▼ to pick the new value (or type it).",
            "Press MENU to save it, then EXIT to leave.",
        )),
        Para("Example from the manual: MENU, 1, 1, MENU, then 123.0, MENU, EXIT sets the receive "
             "CTCSS tone to 123.0 Hz."),
        Tip("In channel mode some items (tones, bandwidth, busy lockout) can't be changed; switch "
            "to frequency mode, or simply change them in this app."),
        Show("menu"),
    )),
    Lesson("care", "Your UV-9G", "Charging and care", (
        Bullets((
            "Use only the Baofeng charger that came with it (the manual warns other chargers can be dangerous).",
            "Charge when the radio says the battery is low; it blocks transmitting when it is nearly empty.",
            "Don't charge a battery that is wet, swollen, leaking or hot.",
            "Never transmit without the antenna on.",
            "Keep the accessory-jack cover on when no cable is plugged in.",
        )),
    )),
    Lesson("frequencies", "Radio basics", "Frequencies and channels", (
        Para("A frequency is the exact spot on the dial where radios meet, written in megahertz "
             "(MHz), for example 462.5625. Two radios hear each other only on the same frequency."),
        Para("A channel is a saved slot that remembers a frequency and its other settings, so you "
             "can just pick \"GMRS1\" instead of typing numbers. The UV-9G has 128 slots, numbered 0 to 127."),
        Para("The UV-9G can receive from 136 to 174 MHz (VHF) and 400 to 520 MHz (UHF). Where you may "
             "transmit depends on your license: with a GMRS license, only on GMRS channels."),
        Try("channels", "Look at the channels"),
    )),
    Lesson("repeaters", "Radio basics", "Simplex and repeaters", (
        Para("Simplex means you talk and listen on the same frequency, radio to radio. Range with a "
             "handheld is often a mile or two, more from a hilltop."),
        Para("A repeater is a radio station on a tall tower that listens on one frequency and "
             "instantly re-sends what it hears on another, much farther. To use it your radio must "
             "listen on its output and transmit on its input."),
        Para("The gap between the two is the offset. On GMRS the input is always 5 MHz above the "
             "output. In this app that is Duplex \"+ Offset\" with an offset of 5.0000 MHz."),
        Bullets((
            "Duplex Simplex: transmit and receive on the same frequency.",
            "Duplex + Offset or − Offset: transmit above or below the receive frequency.",
            "Duplex Split: transmit on a frequency you type.",
            "Duplex TX off: receive only.",
        )),
    )),
    Lesson("tones", "Radio basics", "Tones: CTCSS and DCS", (
        Para("Many radios share each channel. A tone is a quiet signal sent under your voice. "
             "CTCSS tones are numbers like 100.0 or 141.3 (hertz); DCS codes look like D023N."),
        Bullets((
            "TX tone: sent when you talk. Repeaters usually only open for their own tone.",
            "RX tone: your radio stays silent unless the incoming signal carries it, so you don't hear other groups.",
        )),
        Tip("A tone is not privacy. Anyone without a tone set still hears you."),
        Para("To use a repeater, set the TX tone to the one its owner gives you. Setting the same RX "
             "tone is optional; \"Copy TX tone to RX\" in the channel editor does it in one click."),
    )),
    Lesson("power-bw", "Radio basics", "Power and bandwidth", (
        Para("Power is how strongly you transmit: High (5 W), Mid (1 W) or Low (0.5 W) on the UV-9G. "
             "Use the lowest that works; it saves battery."),
        Para("Bandwidth is how wide your signal is: Wide or Narrow. Use what the channel or repeater "
             "uses; a mismatch sounds too loud or too quiet. GMRS channels 8 to 14 must be narrow."),
    )),
    Lesson("gmrs-license", "GMRS", "GMRS and your license", (
        Para("GMRS (General Mobile Radio Service) is a US radio service for personal and family "
             "talk on 462 and 467 MHz. You need an FCC GMRS license; there is no exam. You apply on "
             "the FCC's website and get a call sign. Check fcc.gov for the current fee and terms."),
        Rule("Say your call sign at the end of a transmission or a series of transmissions, and at "
             "least every 15 minutes during a long conversation. Say it in English, or send it in "
             "Morse code.", "47 CFR 95.1751"),
        Para("Example: \"…see you at six. This is WRXX123.\" (Use your own call sign.)"),
        Para("FRS walkie-talkies, which need no license, share channels 1 to 22 with GMRS. You may talk to them."),
        Tip("Your license covers GMRS frequencies only. The Checks column warns about any channel "
            "that would transmit elsewhere."),
        Para("The GMRS Rules tab sums up all the rules, with links to the law itself."),
        Try("rules", "Open the GMRS Rules tab"),
    )),
    Lesson("gmrs-channels", "GMRS", "The GMRS channels", (
        Bullets((
            "Channels 1–7 (462.5625–462.7125 MHz): shared with FRS.",
            "Channels 8–14 (467.5625–467.7125 MHz): narrow, low power only.",
            "Channels 15–22 (462.5500–462.7250 MHz): the main channels; also repeater outputs.",
            "Repeater inputs (467.5500–467.7250 MHz): 5 MHz above channels 15–22.",
        )),
        Rule("On channels 1–7 a handheld may use at most 5 watts ERP; on channels 8–14 at most "
             "0.5 watt ERP. Mobile and repeater stations may use up to 50 watts on the main channels.",
             "47 CFR 95.1767"),
        Para("The UV-9G's High setting is 5 W, so on channels 8–14 use Low. The template in this app "
             "already sets 8–14 to Narrow and Low."),
    )),
    Lesson("find-repeater", "GMRS", "Finding and adding a repeater", (
        Para("Two websites list repeaters: myGMRS.com (GMRS only) and RepeaterBook.com (GMRS and "
             "amateur). Search near your town. Each listing shows the output frequency and often "
             "the tone, or says to contact the owner."),
        Tip("Many GMRS repeaters are private. Ask the owner first (myGMRS has a way to request "
            "access) and use the tone they give you."),
        Head("Add it in this app"),
        Steps((
            "Go to Channels and click an empty slot.",
            "Name: something short, such as \"PSL RPT\" (7 characters at most).",
            "RX MHz: the repeater's output, for example 462.6750.",
            "Duplex: + Offset, Offset MHz: 5.0000.",
            "TX tone: CTCSS or DCS, then the repeater's tone. RX tone: the same, or None.",
            "Power High, Bandwidth Wide, then Apply.",
            "Write to radio, then turn the radio off and on.",
        )),
        Try("channels", "Go to Channels"),
    )),
    Lesson("weather", "GMRS", "NOAA weather radio", (
        Para("The US weather service broadcasts forecasts and warnings on seven frequencies from "
             "162.400 to 162.550 MHz, called WX1 to WX7. They are receive only: no license needed."),
        Para("Usually one or two come in where you live. Add all seven and keep the one that is "
             "clear; weather.gov lists which station serves your county."),
        Try("template", "Add GMRS and weather channels"),
    )),
    Lesson("read", "Using this app", "Read your radio", (
        Steps((
            "Turn the radio off.",
            "Screw the programming cable into the accessory jack and plug it into the computer.",
            "Turn the radio on and turn the volume up.",
            "Pick the cable in the Port list (press Refresh if it isn't there).",
            "Click Read from radio.",
        )),
        Para("When it finishes you see the radio's channels. A backup of everything was saved, "
             "so you can always go back."),
        Try("read", "Read from radio"),
    )),
    Lesson("edit", "Using this app", "Edit a channel", (
        Para("Click a row in the Channels list. The editor on the right shows its name, frequency, "
             "duplex, tones, power and bandwidth. Change what you need and click Apply (or press Enter)."),
        Bullets((
            "Ctrl+Z undoes, Ctrl+Y redoes.",
            "Right-click rows to copy, paste, move, sort or change many at once.",
            "The Checks column warns about anything unusual, such as GMRS rules.",
        )),
        Try("channels", "Go to Channels"),
    )),
    Lesson("template", "Using this app", "Add the GMRS and weather channels", (
        Para("\"GMRS / weather…\" above the channel list adds GMRS 1–22, repeater channels "
             "15R–22R and WX1–WX7 in the radio's factory order, with the right bandwidth and power."),
        Para("Repeater channels have no tone yet; add the tone of a repeater you are allowed to use."),
        Try("template", "Add GMRS and weather channels"),
    )),
    Lesson("write", "Using this app", "Write to the radio", (
        Steps((
            "Connect the radio as for reading.",
            "Click Write to radio and check the list of changes.",
            "Click Write to radio in the box. The app reads the radio first and saves a backup, "
            "writes only what changed, then checks it.",
            "Turn the radio off and on to use the new programming.",
        )),
        Tip("Don't unplug the cable or turn the radio off while it is writing."),
    )),
    Lesson("backups", "Using this app", "Backups", (
        Para("Every read and every write saves a backup of the whole radio, named with the date and "
             "time. The Backups tab lists them. Open one to look at it, or use Restore to radio to "
             "put it back exactly as it was."),
        Try("backups", "Go to Backups"),
    )),
    Lesson("glossary", "Look it up", "Glossary", (
        Show("glossary"),
    )),
)

#: Terms explained in the Glossary, alphabetical.
GLOSSARY: tuple[tuple[str, str], ...] = tuple(sorted((
    ("Antenna", "The rod on top that sends and catches the radio signal."),
    ("BCL (Busy lockout)", "Stops you transmitting while someone else is talking on the channel."),
    ("Call sign", "The ID the FCC gives with your license; say it as the rules require."),
    ("Channel", "A saved slot holding a frequency and its settings."),
    ("CTCSS", "A tone in hertz (like 100.0) sent under your voice; opens repeaters and quiets other groups."),
    ("DCS", "A digital code (like D023N) that does the same job as CTCSS."),
    ("Dual watch", "The radio listens to both display lines, A and B."),
    ("Duplex", "How transmit relates to receive: Simplex, + or − Offset, Split or TX off."),
    ("ERP", "Effective radiated power: the power actually sent out, counting the antenna."),
    ("FRS", "Family Radio Service: license-free walkie-talkies sharing GMRS channels 1–22."),
    ("Frequency", "The exact spot radios meet on, in MHz, such as 462.5625."),
    ("GMRS", "General Mobile Radio Service: licensed US personal radio on 462 and 467 MHz."),
    ("Input / output", "A repeater listens on its input and re-sends on its output."),
    ("MHz", "Megahertz: the unit frequencies are written in."),
    ("Monitor", "Opens the squelch so you hear weak signals (hold SK2)."),
    ("Narrow / wide", "How wide your signal is; match the channel or repeater."),
    ("NOAA weather radio", "Weather broadcasts on WX1–WX7, 162.400–162.550 MHz; receive only."),
    ("Offset", "The gap between a repeater's input and output; 5 MHz on GMRS."),
    ("PTT", "Push To Talk: the side button you hold to transmit."),
    ("PTT ID", "A short DTMF code the radio can send when you press or release PTT."),
    ("Repeater", "A tower station that re-sends your signal much farther."),
    ("Reverse", "Listening on a repeater's input, to hear if someone is close enough to talk direct."),
    ("Scan", "The radio steps through channels and stops when it hears something."),
    ("Simplex", "Talking radio to radio on one frequency, without a repeater."),
    ("Squelch", "Keeps the speaker quiet until a signal is strong enough."),
    ("UHF / VHF", "The two bands the UV-9G covers: 400–520 MHz and 136–174 MHz."),
    ("VFO", "Frequency mode: tune any frequency instead of picking a saved channel."),
    ("VOX", "Voice-operated transmit: talks when you speak, without pressing PTT."),
), key=lambda term: term[0].lower()))


def lesson_index(key: str) -> int:
    """Return the position of a lesson, or 0 when the key is unknown.

    Args:
        key: The lesson's key.
    """
    return next((i for i, lesson in enumerate(LESSONS) if lesson.key == key), 0)


def step(index: int, move: int) -> int:
    """Return the lesson position after Next (+1) or Back (-1), staying in range.

    Args:
        index: Current position.
        move: +1 or -1.
    """
    return max(0, min(len(LESSONS) - 1, index + move))
