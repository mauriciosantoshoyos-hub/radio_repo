"""Lessons for someone new to scanners, in plain words (see spec: Learn).

Each lesson is HTML for a QTextBrowser. Links: ``app:<page>`` opens a page of
the app, ``lesson:<id>`` opens another lesson. Facts about the scanner come
from the WS1040 owner's manual; where the manual is silent the text says so.
"""

from __future__ import annotations

from dataclasses import dataclass
from html import escape

from ws1040.learn.hardware import ICONS, PARTS, Shape

PAGES = frozenset(
    {"overview", "channels", "trunking", "searches", "lists", "settings", "weather",
     "lockouts", "advanced", "remote", "panel", "vscanner", "learn"}
)


@dataclass(frozen=True, slots=True)
class Lesson:
    """One lesson.

    Attributes:
        key: Stable id, used in links and to remember progress.
        group: The heading it is listed under.
        title: Its name in the list.
        html: The body.
        drawing: True to show the scanner drawing beside it.
    """

    key: str
    group: str
    title: str
    html: str
    drawing: bool = False


def steps(*items: str) -> str:
    """Return numbered steps as HTML.

    Args:
        items: One step each (HTML allowed).
    """
    return "<ol>" + "".join(f"<li>{i}</li>" for i in items) + "</ol>"


def bullets(*items: str) -> str:
    """Return a bullet list as HTML.

    Args:
        items: One point each (HTML allowed).
    """
    return "<ul>" + "".join(f"<li>{i}</li>" for i in items) + "</ul>"


def tip(text: str) -> str:
    """Return a highlighted tip box.

    Args:
        text: The tip (HTML allowed).
    """
    return f"<p class='tip'><b>Tip:</b> {text}</p>"


def note(text: str) -> str:
    """Return a highlighted caution box.

    Args:
        text: The caution (HTML allowed).
    """
    return f"<p class='note'><b>Good to know:</b> {text}</p>"


def go(page: str, label: str) -> str:
    """Return a link that opens a page of the app.

    Args:
        page: A key from PAGES.
        label: Link text.
    """
    return f"<a href='app:{page}'>{label}</a>"


def see(lesson: str, label: str) -> str:
    """Return a link to another lesson.

    Args:
        lesson: A Lesson.key.
        label: Link text.
    """
    return f"<a href='lesson:{lesson}'>{label}</a>"


def web(url: str, label: str) -> str:
    """Return a link to an official web page (opens in the browser).

    Args:
        url: An https address on an official site.
        label: Link text.
    """
    return f"<a href='{url}'>{label}</a>"


def k(name: str) -> str:
    """Return a key name styled like a key cap.

    Args:
        name: The label printed on the key.
    """
    return f"<span class='key'>{escape(name)}</span>"


START = "Start here"
BASICS = "Radio basics"
HARDWARE = "Your WS1040"
ON_SCANNER = "On the scanner, step by step"
APP = "Using this app"
PRACTICE = "Practice"
REFERENCE = "Reference"


GLOSSARY: tuple[tuple[str, str], ...] = (
    ("AM", "Amplitude modulation. Used by aircraft radio."),
    ("Attenuator", "Cuts incoming signal strength by 20 dB, to tame strong nearby signals that sound garbled."),
    ("Band", "A range of frequencies used for similar things, such as VHF (136-174 MHz) or 800 MHz."),
    ("Backup", "A copy of the scanner's memory this app saves before every write."),
    ("Control channel", "The data channel of a trunked system that tells radios which frequency each call is on."),
    ("Conventional channel", "One frequency used by one group, like a walkie-talkie channel."),
    ("CTCSS", "A low tone sent under the voice so radios only open for their own group. Also called PL."),
    ("DCS", "A digital code sent under the voice for the same job as CTCSS. Also called DPL."),
    ("DMR", "A digital radio type the WS1040 cannot decode."),
    ("Encryption", "Scrambled digital voice. No scanner can play it."),
    ("Favorites", "Scan list 21: your own pick of channels, scanned with FAV."),
    ("FIPS code", "A number for each US county; SAME alerts use it (St. Lucie County, Florida is 012111)."),
    ("FM / NFM", "Frequency modulation. NFM (narrow FM) is what most public safety uses since 2013."),
    ("Frequency", "Where on the dial a signal is, in MHz (millions of cycles a second)."),
    ("FUNC", "The shift key: press it, let go, then press a second key for its other job."),
    ("Hit count", "How many times the scanner stopped on a channel."),
    ("LCN", "Logical channel number: a trunked system's list position for each of its frequencies."),
    ("Lockout", "Telling the scanner to skip a channel: temporary until power off, or permanent."),
    ("LTR", "An older analog trunking type used by businesses. The WS1040 follows it."),
    ("Manual mode", "Staying on one channel instead of scanning (MAN)."),
    ("NAC", "The code a P25 digital channel uses in place of a CTCSS tone (three hex digits)."),
    ("P25 Phase I", "A digital public safety radio type the WS1040 decodes."),
    ("P25 Phase II", "A newer digital type that fits two calls per frequency. The WS1040 cannot decode it."),
    ("Priority", "A channel the scanner checks every few seconds even while scanning others."),
    ("RadioReference", "The website with frequency lists for every US county."),
    ("SAME", "Codes in NOAA weather broadcasts that say which counties an alert is for."),
    ("Scan list", "A group of channels you can switch on or off together. The WS1040 has 20, plus Favorites and Skywarn."),
    ("Search", "Sweeping a range of frequencies to find activity, instead of listening to stored channels."),
    ("Site", "One tower location of a trunked system, with its own control channel."),
    ("Skywarn", "Storm spotter channels; scan list 22, started with FUNC then WX."),
    ("Squelch", "The level a signal must reach before you hear it; stops hiss between calls."),
    ("Sweeper", "A search that jumps to strong nearby signals across whole bands."),
    ("Talkgroup", "A group on a trunked system, like 'Fire Dispatch', with a number ID."),
    ("Trunked system", "A shared pool of frequencies; a computer gives each call a free one."),
    ("V-Scanner", "21 folders in the scanner, each holding a whole saved copy of its memory."),
    ("Wildcard", "A talkgroup entry that catches every talkgroup on a system."),
)


def glossary_html() -> str:
    """Return the glossary as an HTML definition list."""
    rows = "".join(f"<dt>{escape(t)}</dt><dd>{escape(d)}</dd>" for t, d in GLOSSARY)
    return f"<p>The words used in this guide and in the app, in plain terms.</p><dl>{rows}</dl>"


def keycard_html() -> str:
    """Return the quick reference card of every key, knob and jack."""
    keys = [p for p in PARTS if p.shape is Shape.KEY]
    other = [p for p in PARTS if p.shape is not Shape.KEY]
    key_rows = "".join(
        f"<tr><td>{k(p.label)}</td><td>{escape(p.press)}</td><td>{escape(p.func) or '—'}</td></tr>" for p in keys
    )
    other_rows = "".join(f"<tr><td><b>{escape(p.label)}</b></td><td>{escape(p.press)}</td></tr>" for p in other)
    icon_rows = "".join(f"<tr><td><b>{escape(n)}</b></td><td>{escape(m)}</td></tr>" for n, m in ICONS)
    return (
        "<p>Press <b>Save as HTML</b> to keep a copy you can print.</p>"
        "<h3>Keys</h3><table><tr><th>Key</th><th>Press</th><th>FUNC, then the key</th></tr>"
        f"{key_rows}</table>"
        f"<h3>Knobs, jacks and display</h3><table>{other_rows}</table>"
        f"<h3>Display icons</h3><table>{icon_rows}</table>"
    )


LESSONS: tuple[Lesson, ...] = (
    Lesson("welcome", START, "Welcome", f"""
<p>This guide teaches you enough radio to enjoy your WS1040, from the words people use to the buttons on the
scanner and the steps in this app. Read it in order, or jump around with the list on the left.</p>
{bullets(
    "<b>Radio basics</b>: what frequencies, trunking and digital radio mean, in plain words.",
    "<b>Your WS1040</b>: every knob, key and jack, with a drawing you can click.",
    "<b>On the scanner, step by step</b>: scanning, holding, locking out, weather alerts.",
    "<b>Using this app</b>: reading the scanner, editing, importing St. Lucie County, writing back.",
    "<b>Practice</b>: short exercises that build real skills.",
    "<b>Reference</b>: a key card and a glossary.",
)}
{tip("Press <b>Mark as done</b> after each lesson; a check mark shows in the list, and the app remembers.")}
{note("A scanner only listens. It never transmits, so you can't interfere with anyone by pressing buttons. Florida limits scanners in cars: see " + see("laws", "Laws and references") + ".")}
"""),
    Lesson("what", START, "What a scanner does", f"""
<p>Police, fire, EMS, airports, schools and businesses talk by radio. Each conversation happens on a
<b>frequency</b>. A scanner stores a list of frequencies and checks them one after another, many per second
(the WS1040 does about 55 a second). When it finds someone talking, it stops so you can listen, then carries
on when they finish.</p>
<p>Two things decide what you will hear:</p>
{bullets(
    "<b>What is programmed</b>: the scanner only checks what is in its memory. This app fills that memory.",
    "<b>What it can decode</b>: some radio is digital in ways the WS1040 can't play. "
    + see("digital", "Digital radio and encryption") + " explains which.",
)}
"""),
    Lesson("freq", BASICS, "Frequencies and bands", f"""
<p>A <b>frequency</b> is a place on the dial, written in megahertz (MHz), such as <b>154.4300</b>. Each agency
is licensed to use certain frequencies.</p>
<p>Frequencies are grouped into <b>bands</b>. The ones you will meet most:</p>
<table>
<tr><th>Band</th><th>Range</th><th>Who uses it</th></tr>
<tr><td>Aircraft</td><td>108-137 MHz</td><td>Airport towers and planes (AM)</td></tr>
<tr><td>VHF high</td><td>136-174 MHz</td><td>Rural police and fire, marine, weather radio, businesses</td></tr>
<tr><td>UHF</td><td>406-512 MHz</td><td>Cities, schools, hospitals, businesses</td></tr>
<tr><td>700 and 800 MHz</td><td>764-869 MHz</td><td>Trunked public safety systems</td></tr>
</table>
<p>The WS1040 covers 25 to 1300 MHz with gaps, and it can't tune cellular phone frequencies (it is the law).</p>
{tip("In this app you type frequencies in MHz on the " + go("channels", "Channels page") + ". If a number is off the scanner's tuning steps, the app tells you.")}
"""),
    Lesson("modes", BASICS, "AM, FM and narrow FM", f"""
<p>The <b>mode</b> is how the voice is carried on the frequency. Pick the wrong one and voices sound
distorted or quiet.</p>
{bullets(
    "<b>AM</b>: aircraft radio. Use it for the airport channels.",
    "<b>FM</b>: older and wider channels, marine radio.",
    "<b>NFM</b> (narrow FM): most police, fire, school and business radio. Since 2013 most of these moved to narrow channels.",
    "<b>Auto</b>: the scanner picks the usual mode for that frequency. Also the setting for P25 digital channels.",
)}
<p>When a list says <i>FMN</i>, that is the same as NFM.</p>
"""),
    Lesson("squelch", BASICS, "Squelch and tones", f"""
<p>Between calls a radio hears only hiss. <b>Squelch</b> keeps the speaker quiet until a real signal comes in.
You set it with the {k("SQUELCH")} knob (see {see("onoff", "Turn on and set the knobs")}).</p>
<p>Sometimes two groups share one frequency. A <b>tone</b> sent under the voice keeps them apart:</p>
{bullets(
    "<b>CTCSS</b> (also called PL): a low hum, such as 131.8 Hz.",
    "<b>DCS</b> (also called DPL): a short digital code, such as 116.",
    "<b>NAC</b>: the same idea for P25 digital channels, three hex digits such as 293.",
)}
<p>If a channel has a tone set, the scanner only plays transmissions with that tone. Choose <b>Search</b> and it
plays everything and shows which tone it heard. Choose <b>None</b> to hear the frequency whatever tone is used.</p>
{tip("On the " + go("channels", "Channels page") + ", set Squelch to CTCSS, DCS or P25 NAC, then pick the code in Tone or code.")}
"""),
    Lesson("trunking", BASICS, "Conventional channels and trunked systems", f"""
<p>There are two ways agencies organize their radio.</p>
<h3>Conventional</h3>
<p>One group, one frequency. The fire department's backup channel is always 453.050. You program it as a
<b>channel</b>: a frequency, a mode and maybe a tone.</p>
<h3>Trunked</h3>
<p>A big system shares a pool of frequencies among many groups. A computer gives each call whichever frequency
is free, so one conversation can jump around. To follow it, the scanner listens to the system's
<b>control channel</b>, a data stream that announces every call: "Fire Dispatch is now on 852.275".</p>
<p>Each group on a trunked system is a <b>talkgroup</b> with a number ID, such as 5336 (Animal Control). You
program a <b>system</b> (its frequencies and type) and then the talkgroups you want to hear.</p>
{note("While the scanner is locked onto a control channel the <b>T</b> icon shows.")}
{tip("Trunked systems live on the " + go("trunking", "Trunking page") + ". Next: " + see("systems", "Control channels, sites and talkgroups") + ".")}
"""),
    Lesson("systems", BASICS, "Control channels, sites and talkgroups", f"""
{bullets(
    "<b>System type</b>: the WS1040 follows Motorola, P25 (Phase I voice), EDACS and LTR systems.",
    "<b>Site</b>: one tower location. Big systems have several sites, each with its own control channels. Program the site nearest you.",
    "<b>Control channel</b>: list it among the system's frequencies. Most systems have a few that take turns.",
    "<b>LCN</b>: some types (LTR, EDACS) need each frequency in its numbered slot, exactly as RadioReference lists it.",
    "<b>Talkgroup ID</b>: the group's number. EDACS and LTR also have their own way of writing it; the app's Show IDs as choice switches between them.",
    "<b>Wildcard</b>: a talkgroup entry that catches every talkgroup on the system, handy for finding what is active.",
)}
{note("A trunked system with no talkgroups programmed is never scanned. Add at least one talkgroup or a wildcard.")}
"""),
    Lesson("digital", BASICS, "Digital radio and encryption", f"""
<p>Much radio today is digital. Whether you can hear it depends on the type:</p>
<table>
<tr><th>Type</th><th>WS1040?</th></tr>
<tr><td>Analog FM, NFM, AM</td><td>Yes</td></tr>
<tr><td>P25 Phase I (digital, conventional or trunked)</td><td>Yes</td></tr>
<tr><td>P25 Phase II (two calls per frequency)</td><td><b>No</b></td></tr>
<tr><td>DMR, MotoTRBO, NXDN</td><td><b>No</b></td></tr>
<tr><td>Encrypted anything</td><td><b>No</b> (no scanner can)</td></tr>
</table>
<p><b>Encryption</b> scrambles the voice on purpose. RadioReference marks encrypted talkgroups with an E in the
mode column (for example "DE" or "T Enc").</p>
<p>Listening to unencrypted radio is legal; trying to break encryption is not. See {see("laws", "Laws and references")}.</p>
{note("In St. Lucie County, the Sheriff, Port St. Lucie and Fort Pierce police, and county fire and EMS dispatch use the Treasure Coast Regional system, which is P25 Phase II and encrypted. The WS1040 can't hear it. " + see("stlucie", "Importing the St. Lucie County files") + " lists what you can hear.")}
"""),
    Lesson("lists", BASICS, "Scan lists, priority and lockouts", f"""
{bullets(
    "<b>Scan lists</b>: every channel and talkgroup belongs to one or more of 20 lists. Switch whole lists on or off to change what you hear, for example list 1 police, list 2 fire.",
    "<b>Favorites</b> (list 21): your own pick, scanned on its own with " + k("FAV") + ".",
    "<b>Skywarn</b> (list 22): storm spotter channels, started with " + k("FUNC") + " then " + k("WX") + ".",
    "<b>Priority</b>: a channel checked every couple of seconds even while scanning others, so you don't miss it.",
    "<b>Lockout</b>: skip a channel. Temporary lockouts clear when you turn the scanner off; permanent ones stay.",
    "<b>Delay</b>: how long the scanner waits after a call ends before moving on, so you catch the reply.",
)}
{tip("Name your lists on the " + go("lists", "Scan lists page") + ". Put a channel in lists with the number buttons on its page.")}
"""),
    Lesson("searching", BASICS, "Searches and the sweeper", f"""
<p>Stored channels only cover what you already know. Searches find the rest.</p>
{bullets(
    "<b>Limit search</b>: steps through a range you choose, such as 450-470 MHz.",
    "<b>Service search</b>: steps through a ready-made set, such as aircraft or marine.",
    "<b>Spectrum Sweeper</b>: jumps to strong signals nearby across whole bands. Great for finding what is active close to you.",
    "<b>Search lockouts</b>: frequencies searches should skip, such as a noisy one. Up to 250.",
)}
{tip("Set these up on the " + go("searches", "Searches page") + " and " + go("lockouts", "Lockouts page") + ".")}
"""),
    Lesson("weather", BASICS, "Weather radio and SAME alerts", f"""
<p>NOAA weather radio broadcasts forecasts on seven channels, 162.400 to 162.550 MHz. The WS1040 knows them
already: press {k("WX")}.</p>
<p>When there is a warning, the broadcast includes <b>SAME</b> codes saying which counties it covers. Each
county has a 6-digit <b>FIPS code</b>: a 0, the state number and the county number. St. Lucie County, Florida is
<b>012111</b> (12 Florida, 111 St. Lucie).</p>
<p>Set up a SAME entry with that code and the scanner sounds an alarm only for alerts that include your county,
and lights the LED red for warnings, yellow for watches and blue for tests.</p>
{tip("Set SAME entries on the " + go("weather", "Weather page") + ". Use ****** to mean every county, and *** for every kind of alert. Practice: " + see("ex_same", "Set up a weather alert") + ".")}
"""),
    Lesson("sources", BASICS, "Where frequency lists come from", f"""
{bullets(
    "<b>RadioReference.com</b>: the big database, organized by state and county. The free pages list systems, talkgroups and frequencies; a paid Premium account adds downloads.",
    "<b>RadioReference forums</b>: local listeners say what is actually active and what changed.",
    "<b>FCC license search</b>: who is licensed for which frequency.",
)}
<p>When you read a RadioReference table: <b>Mode</b> A is analog, D digital, E encrypted, T a tone-alert channel;
<b>Tone</b> "131.8 PL" is a CTCSS tone and "116 DPL" a DCS code; <b>FMN</b> means NFM.</p>
"""),
    Lesson("tour", HARDWARE, "A tour of the scanner", """
<p>The drawing shows the WS1040's controls. <b>Click any knob, key or jack</b> to see what it does below. The
layout is simplified; names come from the manual, and the label printed on your scanner is the final word.</p>
""", drawing=True),
    Lesson("power", HARDWARE, "Power and batteries", f"""
{bullets(
    "Four AA cells go in the back. Use the <b>black holder</b> for alkaline cells, the <b>yellow holder</b> for rechargeable NiMH or NiCd.",
    "Tell the scanner which kind: " + k("PGM") + ", the GLOB soft key, Battery, then SAVE. Or on this app's " + go("settings", "Settings page") + " (Battery type), then write to the scanner.",
    "The <b>PWR DC 9V</b> jack takes a 9 V, 400 mA adapter with positive center. It runs the scanner and charges rechargeables, only in the yellow holder.",
    "The battery icon flashes while charging, stays on when low, and flashes fast when the batteries are about to die.",
)}
{note("Never charge alkaline cells; that's why they have their own holder.")}
""", drawing=True),
    Lesson("keys", HARDWARE, "Keys and FUNC", f"""
<p>Most keys have two jobs. The first is printed on the key. For the second, press {k("FUNC")}, let go (an
<b>F</b> shows on the display), then press the key.</p>
{bullets(
    k("F1") + " " + k("F2") + " " + k("F3") + ": soft keys. Their job changes; the bottom line of the display names it.",
    "The <b>four-way pad</b>: up and down scroll, left and right change a setting, " + k("SEL") + " in the middle picks.",
    "Number keys type digits, and while scanning switch scan lists on and off.",
)}
<p>Every key is in the {see("keycard", "key card")}.</p>
""", drawing=True),
    Lesson("display", HARDWARE, "The display, icons and LED", f"""
<p>Four lines of 16 characters. The top shows icons, the middle shows what is playing, and the bottom line
names the soft keys.</p>
<table>{''.join(f"<tr><td><b>{escape(n)}</b></td><td>{escape(m)}</td></tr>" for n, m in ICONS)}</table>
<p>The <b>Alert LED</b> above the screen can light or flash in a color you pick for each channel (red, yellow,
green, aqua, blue, magenta or white). Pick colors on each channel's page in this app.</p>
""", drawing=True),
    Lesson("jacks", HARDWARE, "Antenna, headphones and the PC port", f"""
{bullets(
    "<b>Antenna (BNC)</b>: push on and twist to lock. An outside antenna on coax hears much farther.",
    "<b>Headphone jack</b>: 3.5 mm; plugging in turns off the speaker.",
    "<b>PC/IF port</b>: the USB programming cable plugs in here; this app talks through it.",
    "<b>PWR DC 9V</b>: power adapter (see " + see("power", "Power and batteries") + ").",
)}
{note("The scanner's Clone menu is for copying one scanner to another with a cable. Leave the scanner on its normal screen when using this app, not in Clone.")}
""", drawing=True),
    Lesson("onoff", ON_SCANNER, "Turn on and set the knobs", steps(
        "Screw on the antenna.",
        "Turn " + k("VOLUME") + " to switch the scanner on. The welcome screen shows, then it starts.",
        "Turn " + k("SQUELCH") + " left until you hear a steady hiss.",
        "Turn " + k("SQUELCH") + " right slowly, just past where the hiss stops. Now only real signals play.",
        "Set " + k("VOLUME") + " when someone talks.",
    ) + note("The manual doesn't say how to turn off. On a knob that switches on, turning it fully left until it clicks normally switches off.")
      + tip("If you hear nothing at all for a long time, turn SQUELCH a little left; it may be set too high.")),
    Lesson("scanning", ON_SCANNER, "Scan, pause and hold", steps(
        "Press " + k("SCAN") + ". The scanner checks every channel in the scan lists that are on.",
        "When something interesting plays, press " + k("PSE") + " to stay on it.",
        "Press " + k("PSE") + " or " + k("SCAN") + " to carry on scanning.",
        "To pick one channel and stay there: press " + k("MAN") + ", scroll with the pad, press " + k("SEL") + ".",
    ) + tip(k("FUNC") + " then " + k("TUNE") + " goes back to the frequency it last stopped on.")),
    Lesson("listsonoff", ON_SCANNER, "Switch scan lists while scanning", steps(
        "Press " + k("SCAN") + ". The display shows two rows of list numbers; a square means a list that is off.",
        "Press " + k("1") + " to " + k("9") + " for lists 1-9, " + k("0") + " for list 10.",
        "For lists 11-20 press " + k("FUNC") + " then the last digit: " + k("FUNC") + " " + k("3") + " is list 13.",
    ) + tip("Plan your lists in the app: list 1 police, 2 fire and EMS, and so on. The St. Lucie files already do this.")),
    Lesson("lockout", ON_SCANNER, "Lock out a channel", steps(
        "While a channel you don't want is playing, press " + k("L/OUT") + ". It is skipped until you turn the scanner off (small flashing l).",
        "To skip it for good, press " + k("FUNC") + " then " + k("L/OUT") + " (capital L).",
        "To undo: go to it (with " + k("MAN") + "), and press the same keys again.",
    ) + tip("You can also lock channels out in this app: tick Locked out on the channel's page.")),
    Lesson("priority", ON_SCANNER, "Priority and Favorites", steps(
        "While a channel you care about plays, press " + k("PRI") + " to make it a priority channel.",
        "Press " + k("FUNC") + " then " + k("PRI") + " to turn priority checking on or off.",
        "Press " + k("FUNC") + " then " + k("FAV") + " to add what is playing to Favorites.",
        "Press " + k("FAV") + " to scan only Favorites.",
    )),
    Lesson("tune", ON_SCANNER, "Listen to a frequency directly", steps(
        "Press " + k("TUNE") + ".",
        "Press the MODE soft key to pick AM, FM or NFM.",
        "Type the frequency with the number keys and press " + k("ENT") + ".",
    ) + tip("Good for trying a frequency before you save it as a channel in the app.")),
    Lesson("wx", ON_SCANNER, "Weather, SAME standby and Skywarn", steps(
        "Press " + k("WX") + ". The scanner finds the weather channels you can hear.",
        "Press " + k("PRI") + " on the strongest to make it the weather priority channel.",
        "To wait quietly for alerts: when it is on a weather channel, press the Stby soft key. It stays silent until an alert for your SAME entries. Press Stby, " + k("MAN") + ", " + k("SCAN") + " or " + k("PGM") + " to leave.",
        "During storms, " + k("FUNC") + " then " + k("WX") + " starts Skywarn.",
    ) + tip("SAME entries are easiest to set on the " + go("weather", "Weather page") + ".")),
    Lesson("handy", ON_SCANNER, "Key lock, backlight and attenuator", bullets(
        "<b>Backlight</b>: press the light key. How long it stays on is set in the global settings (" + go("settings", "Settings page") + ", Display).",
        "<b>Key lock</b>: " + k("FUNC") + " then the light key. Do the same to unlock.",
        "<b>Attenuator</b>: " + k("ATT") + " for the channel playing (A icon); " + k("FUNC") + " " + k("ATT") + " for all channels (G icon). Use it when a strong nearby signal sounds garbled.",
    ) + note("The manual's key list doesn't print the light key's label; it is the backlight key on your keypad.")),
    Lesson("search_hw", ON_SCANNER, "Search a range of frequencies", steps(
        "Press " + k("SRCH") + " until the display shows Srch Limit.",
        "Press the Lmts soft key and set FrLo (from) and FrHi (to).",
        "Press Save. The scanner sweeps the range and stops on activity.",
        "Press " + k("FUNC") + " " + k("SCAN") + " to start the Spectrum Sweeper instead.",
    )),
    Lesson("vs_hw", ON_SCANNER, "V-Scanner folders on the scanner", steps(
        "To save the whole memory: " + k("FUNC") + " " + k("PGM") + ", the Stor soft key, pick a folder, Stor again.",
        "To load one: " + k("FUNC") + " " + k("PGM") + ", Load, pick a folder, Load again, confirm.",
    ) + note("Loading replaces the scanner's current memory for good. Read the scanner into this app first, or store it in a folder.")
      + tip("The " + go("vscanner", "V-Scanner page") + " does the same from the computer.")),
    Lesson("connect", APP, "Connect the scanner", steps(
        "Turn the scanner on and leave it on its normal scanning screen.",
        "Plug the programming cable into the scanner's PC/IF port and a USB port.",
        "In the toolbar, pick the port (usually /dev/ttyUSB0; press ↻ if it isn't listed).",
        "Press <b>Test</b>. \"The scanner answered\" means the cable works.",
    ) + note("If the port won't open, your user needs the dialout group. On Guix, add it to supplementary-groups in your system configuration, reconfigure, and log in again.")),
    Lesson("read", APP, "Read the scanner", steps(
        "Press <b>Read from scanner</b> (about 8 seconds).",
        "Everything on the scanner now shows in the app: " + go("overview", "Overview") + " has the counts.",
        "Save a copy with File, Save as, so you can always go back.",
    ) + tip("Reading never changes the scanner.")),
    Lesson("edit", APP, "Edit channels and settings", bullets(
        go("channels", "Channels") + ": pick a row, change it on the right. Add, Duplicate and Delete are above the table.",
        go("trunking", "Trunking") + ": systems on the left; their settings, frequencies and talkgroups in the tabs.",
        go("lists", "Scan lists") + ": names and which lists are on.",
        go("settings", "Settings") + ": welcome text, backlight, battery type, beeps, LED colors.",
        "Every change applies at once. Ctrl+Z undoes, Ctrl+Shift+Z redoes.",
    )),
    Lesson("stlucie", APP, "Import the St. Lucie County files", f"""
<p>The St. Lucie files hold what the WS1040 <b>can</b> hear in the county: 38 conventional channels (law and fire
backup, EMS and hospitals, schools and the college, the Red Cross, the airport), the PSIC P25 Phase I system and
the Car-Comm LTR system. Their README explains the rest.</p>
<h3>Channels</h3>
{steps("Open the " + go("channels", "Channels page") + ".", "Press <b>Import CSV…</b> and pick the st-lucie-channels file.", "The app says how many were added. They go into lists 1-6.")}
<h3>PSIC (P25 Phase I)</h3>
{steps(
    "Open the " + go("trunking", "Trunking page") + ", press <b>+ System</b>, choose <b>P25 auto</b>.",
    "Name it PSIC P25 on the System tab.",
    "On the Frequencies tab: LCN 1 769.78125, LCN 2 770.30625, LCN 3 771.15625.",
    "On the Talkgroups tab, leave Show IDs as on Decimal and press <b>Import CSV…</b> with the psic file.",
)}
<h3>Car-Comm (LTR)</h3>
{steps(
    "+ System, choose <b>LTR</b>, name it Car-Comm LTR.",
    "Frequencies: LCN 2 463.475, LCN 6 464.625, LCN 10 463.825, LCN 14 461.975, LCN 18 461.625.",
    "Talkgroups tab: set Show IDs as to <b>Native</b>, then import the car-comm file.",
)}
{tip("Then name lists 1-8 on the " + go("lists", "Scan lists page") + " (1 law, 2 fire and EMS, 3 hospitals, 4 schools, 5 airport, 6 county, 7 PSIC, 8 Car-Comm) and write to the scanner.")}
"""),
    Lesson("write", APP, "Write to the scanner and get a backup back", steps(
        "Press <b>Write to scanner</b> and read the confirmation.",
        "The app first reads the scanner and saves a backup, then writes, then reads back and checks every byte (about 45 seconds). Keep the cable in.",
        "\"Written and checked\" means done. The backup's location is shown.",
    ) + "<h3>Going back</h3>" + steps(
        "Scanner menu, <b>Open backups folder</b>: backups are named by date and time.",
        "File, Open the backup you want, then Write to scanner.",
    )),
    Lesson("remote", APP, "Remote keypad, Live panel and V-Scanner", bullets(
        go("remote", "Remote keypad") + ": press Connect to see the scanner's screen live and press its keys from the computer, one to one. Use it to practice the steps in this guide: what you press there is what you would press on the scanner.",
        go("panel", "Live panel") + ": the no-digging version. One click to scan, hold, lock out, switch a scan list, start weather or a search, or tune a frequency, with the frequency, channel name and signal shown live. Volume and squelch are knobs, so they stay on the scanner.",
        go("vscanner", "V-Scanner") + ": list the 21 folders, open one in the editor, save one to a file, store what you are editing, or erase one.",
    ) + tip("Disconnect the remote before reading or writing; the app does it for you if you forget.")),
    Lesson("ex_first", PRACTICE, "Exercise 1: your first channel", steps(
        "Read your scanner into the app and save a copy (" + see("read", "how") + ").",
        "On " + go("channels", "Channels") + " press + Channel. Name it FPR Tower, frequency 128.200, mode AM, scan list 5 only.",
        "Write to the scanner.",
        "On the scanner press " + k("MAN") + ", scroll to FPR Tower, press " + k("SEL") + ". Planes and the tower talk here during the day.",
    ) + tip("Check: Overview's Channels count went up by one.")),
    Lesson("ex_scan", PRACTICE, "Exercise 2: squelch, scan, lock out", steps(
        "Set squelch properly (" + see("onoff", "how") + ").",
        "Press " + k("SCAN") + ". When it stops, read the channel name on the display.",
        "Press " + k("L/OUT") + " on something you don't want. Watch the small l.",
        "Turn the scanner off and on. Was it still locked out? (It shouldn't be; temporary lockouts clear.)",
        "Now try " + k("FUNC") + " " + k("L/OUT") + " for a permanent one, then undo it the same way.",
    )),
    Lesson("ex_lists", PRACTICE, "Exercise 3: switch lists while scanning", steps(
        "Import the St. Lucie channels (" + see("stlucie", "how") + ") and write them to the scanner.",
        "Press " + k("SCAN") + ". Press " + k("4") + " to turn off list 4 (schools). Its number becomes a square.",
        "Press " + k("4") + " again to turn it back on.",
        "Turn on list 15 with " + k("FUNC") + " " + k("5") + ", then off again.",
    )),
    Lesson("ex_same", PRACTICE, "Exercise 4: set up a weather alert", steps(
        "Open the " + go("weather", "Weather page") + ".",
        "In SAME entry 1: tick On, name it St Lucie, location code 012111, event ***, alert Default.",
        "Write to the scanner.",
        "Press " + k("WX") + ", wait for a weather channel, press Stby. The scanner now waits silently.",
        "NOAA sends a Required Weekly Test (RWT), usually on Wednesdays; the LED should light blue.",
    )),
    Lesson("ex_trunk", PRACTICE, "Exercise 5: build a trunked system", steps(
        "Follow the PSIC steps in " + see("stlucie", "Import the St. Lucie County files") + ".",
        "Add a Wildcard talkgroup to the system (Talkgroups tab, + Wildcard), in list 7.",
        "Write to the scanner and scan with only list 7 on.",
        "Watch for the <b>T</b> icon: the scanner is reading the control channel. PSIC is an interop system, so it can be quiet for long stretches.",
    )),
    Lesson("ex_live", PRACTICE, "Exercise 7: keypad versus Live panel", steps(
        "Connect the " + go("remote", "Remote keypad") + ". Press " + k("FUNC") + " then " + k("WX") + " and watch the F icon, then Skywarn, on the copied screen.",
        "Press " + k("SCAN") + " to go back to scanning, then Disconnect.",
        "Open the " + go("panel", "Live panel") + " and Connect. Press <b>Skywarn</b>: the same two keys, in one click.",
        "Press <b>Scan</b>, then scan list button <b>4</b> twice: list 4 goes off and on again.",
        "Type 128.200 in Go to a frequency and press Listen: the scanner tunes the airport tower.",
    )),
    Lesson("ex_vs", PRACTICE, "Exercise 6: save and restore with V-Scanner", steps(
        "On the scanner: " + k("FUNC") + " " + k("PGM") + ", Stor, pick folder 01, Stor. Your whole setup is saved.",
        "In the app, change the welcome text on " + go("settings", "Settings") + " and write it to the scanner.",
        "Turn it off and on to see the new welcome text.",
        "Load folder 01 on the scanner (" + see("vs_hw", "how") + "). The old welcome text is back.",
    )),
    Lesson("laws", REFERENCE, "Laws and references", f"""
<p><b>This is not legal advice.</b> It is a plain summary of the official texts linked below, read in December
2026. Laws change; read the current text, and ask a lawyer if it matters.</p>
<h3>Florida: scanners in cars (section 843.16)</h3>
<p>In Florida it is a first-degree misdemeanor to install or carry, in a <b>motor vehicle or a business</b>, a radio
receiver tuned to frequencies assigned to police, law enforcement, fire rescue or state agencies, unless you are
exempt. Listening at home is not what this section covers.</p>
<p>The exemptions in the text include:</p>
{bullets(
    "Holders of a valid FCC <b>amateur radio</b> operator or station license.",
    "News publications, and certified alarm contractors running central monitoring.",
    "Sworn officers and emergency service employees commuting in their own vehicles.",
    "Employees of a government agency that holds an FCC station license (or has an access agreement).",
    "Emergency vehicles and approved crime watch vehicles.",
)}
{note("A <b>GMRS</b> license is not an amateur radio license, and the text names only amateur licenses for individuals. So by the text, a GMRS license does not exempt you. An amateur (ham) license would.")}
<p>Official text: {web("https://www.flsenate.gov/Laws/Statutes/2026/0843.16", "Florida Statutes 843.16 (2026), Florida Senate")}</p>
<h3>Federal: what you may listen to (18 U.S.C. 2511)</h3>
<p>The federal wiretap law (ECPA) says it is not unlawful to listen to radio that is readily accessible to the
general public, naming police, fire and other public safety systems, amateur, citizens band and <b>general mobile
radio service (GMRS)</b>, and marine and aircraft radio. Encrypted or scrambled radio is <b>not</b> "readily
accessible" under the law's definitions (section 2510), and cell phone calls are protected; the WS1040 can't play
either anyway.</p>
<p>Official text: {web("https://www.govinfo.gov/content/pkg/USCODE-2021-title18/html/USCODE-2021-title18-partI-chap119-sec2511.htm", "18 U.S.C. 2511, govinfo")}
and the definitions in {web("https://www.govinfo.gov/content/pkg/USCODE-2011-title18/html/USCODE-2011-title18-partI-chap119.htm", "chapter 119 (section 2510), govinfo")}.</p>
<h3>Federal: sharing what you hear (47 U.S.C. 605)</h3>
<p>Listening is one thing; <b>passing on or using</b> what you hear is another. This section bars divulging or
publishing radio communications not meant for you, or using them for anyone's benefit, except for broadcasts meant
for the general public, distress calls, and amateur and citizens band radio.</p>
<p>Official text: {web("https://www.govinfo.gov/content/pkg/USCODE-2023-title47/html/USCODE-2023-title47-chap5-subchapVI-sec605.htm", "47 U.S.C. 605, govinfo")}</p>
<h3>Federal: why scanners skip cell phone bands</h3>
<p>Scanners sold in the US must not be able to tune the cellular phone bands, or be easily changed to (47 U.S.C.
302a(d) and FCC rule 47 CFR 15.121). The WS1040 follows this, and this app refuses those frequencies too.</p>
<p>Official text: {web("https://www.govinfo.gov/link/uscode/47/302a", "47 U.S.C. 302a, govinfo")} and
{web("https://www.govinfo.gov/content/pkg/CFR-2009-title47-vol1/pdf/CFR-2009-title47-vol1-sec15-121.pdf", "47 CFR 15.121 (2009 edition), govinfo")}
(check the current eCFR for later changes).</p>
"""),
    Lesson("keycard", REFERENCE, "Key quick reference", keycard_html()),
    Lesson("glossary", REFERENCE, "Glossary", glossary_html()),
)


def lesson(key: str) -> Lesson | None:
    """Return the lesson with a key, or None.

    Args:
        key: Lesson.key.
    """
    return next((x for x in LESSONS if x.key == key), None)


def neighbours(key: str) -> tuple[str | None, str | None]:
    """Return the keys of the lessons before and after one, for Previous and Next.

    Args:
        key: Lesson.key.
    """
    keys = [x.key for x in LESSONS]
    if key not in keys:
        return None, None
    i = keys.index(key)
    return (keys[i - 1] if i > 0 else None), (keys[i + 1] if i + 1 < len(keys) else None)


def links(html: str) -> tuple[str, ...]:
    """Return every href in a lesson body, in order.

    Args:
        html: A lesson's HTML.
    """
    out: list[str] = []
    rest = html
    while "href='" in rest:
        rest = rest.split("href='", 1)[1]
        out.append(rest.split("'", 1)[0])
    return tuple(out)


def parse_done(text: str) -> frozenset[str]:
    """Return the lesson keys stored as done in settings.

    Args:
        text: Comma-separated keys as saved; unknown keys are dropped.
    """
    known = {x.key for x in LESSONS}
    return frozenset(p for p in text.split(",") if p in known)


def format_done(done: frozenset[str]) -> str:
    """Return done lesson keys as text for settings, in lesson order.

    Args:
        done: Keys marked done.
    """
    return ",".join(x.key for x in LESSONS if x.key in done)


def page_css(text: str, muted: str, accent: str, panel: str, border: str, tip_bg: str, note_bg: str) -> str:
    """Return the lesson style sheet for a theme.

    Args:
        text: Body text color.
        muted: Secondary text color.
        accent: Headings and links.
        panel: Table header background.
        border: Table lines.
        tip_bg: Tip box background.
        note_bg: Caution box background.
    """
    return f"""
body {{ color: {text}; }}
h2 {{ color: {accent}; }}
h3 {{ color: {accent}; margin-top: 14px; }}
a {{ color: {accent}; }}
table {{ border-collapse: collapse; margin: 6px 0; }}
th {{ background: {panel}; color: {muted}; text-align: left; padding: 5px 8px; border: 1px solid {border}; }}
td {{ padding: 5px 8px; border: 1px solid {border}; vertical-align: top; }}
dt {{ font-weight: bold; color: {accent}; margin-top: 8px; }}
dd {{ margin-left: 16px; }}
.key {{ background: {panel}; border: 1px solid {border}; font-weight: bold; padding: 0 4px; }}
.tip {{ background: {tip_bg}; padding: 8px; }}
.note {{ background: {note_bg}; padding: 8px; }}
li {{ margin: 3px 0; }}
"""
