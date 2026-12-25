"""Fixed lists the scanner uses: tones, codes and dropdown choices (see spec: Glossary).

Order matters: the stored value is the index into each list.
"""

from __future__ import annotations

# Index 0 means "search for the tone". Index 13 is 100.0 Hz and 24 is 146.2 Hz,
# the two spot values in the published memory map.
CTCSS_TONES: tuple[str, ...] = ("Search",) + tuple(
    f"{t:.1f}"
    for t in (
        67.0, 69.3, 71.9, 74.4, 77.0, 79.7, 82.5, 85.4, 88.5, 91.5, 94.8, 97.4, 100.0,
        103.5, 107.2, 110.9, 114.8, 118.8, 123.0, 127.3, 131.8, 136.5, 141.3, 146.2,
        151.4, 156.7, 159.8, 162.2, 165.5, 167.9, 171.3, 173.8, 177.3, 179.9, 183.5,
        186.2, 189.9, 192.8, 196.6, 199.5, 203.5, 206.5, 210.7, 218.1, 225.7, 229.1,
        233.6, 241.8, 250.3, 254.1,
    )
)

# The usual 104 DCS codes plus 006 007 015 017 021 050 141 214, in stored order.
# These scanners have no inverted codes.
DCS_CODES: tuple[str, ...] = ("Search",) + tuple(
    """006 007 015 017 021 023 025 026 031 032 036 043 047 050 051 053 054 065 071 072 073
    074 114 115 116 122 125 131 132 134 141 143 145 152 155 156 162 165 172 174 205 212 214
    223 225 226 243 244 245 246 251 252 255 261 263 265 266 271 274 306 311 315 325 331 332
    343 346 351 356 364 365 371 411 412 413 423 431 432 445 446 452 454 455 462 464 465 466
    503 506 516 523 526 532 546 565 606 612 624 627 631 632 654 662 664 703 712 723 731 732
    734 743 754""".split()
)

MODES = ("AM", "FM", "NFM", "Auto")
SEARCH_MODES = ("AM", "FM", "Auto")
SQUELCH_TYPES = ("None", "CTCSS", "DCS", "P25 NAC", "Search")
ALARMS = ("None", "Chirp", "Hi-Lo", "Alert", "Ring", "Double chirp", "Hi-Lo fast", "DTMF")
LED_COLORS = ("Off", "Red", "Yellow", "Green", "Aqua", "Blue", "Magenta", "White")
BACKLIGHT_OBJECT = ("Off", "On", "Flash")

BACKLIGHT_MODES = ("Normal", "Key press", "Ignore", "Always on", "Stealth")
BACKLIGHT_AREAS = ("LCD and keypad", "LCD only", "Keypad only")
BACKLIGHT_LEVELS = ("Bright", "Dim", "Off")
SOUND_ALERTS = ("Tone and light", "Tone only", "Light only", "Off")
BATTERY_TYPES = ("NiMH", "Alkaline", "NiCd")
TUNE_LINE3 = ("Off", "RSSI", "ZeroMatic", "DSP")
WX_CHANNELS = ("162.400", "162.425", "162.450", "162.475", "162.500", "162.525", "162.550")
WX_PRIORITY = ("Off",) + tuple(f"WX{n} {f}" for n, f in enumerate(WX_CHANNELS, start=1))
SAME_ALERTS = ("None", "Default", "Siren 1", "Siren 2", "Siren 3", "Siren 4")
SAME_EVENTS = tuple(
    """*** BZW CFA CFW DSW FFA FFW FFS FLA FLW FLS HWA HWW HUA HUW HLS SVA SVR SVS SMW SPS
    TOA TOR TRA TRW TSA TSW WSA WSW EAN EAT NIC AVA AVW CAE CDW CEM EQW EVI FRW HMW LEW LAE
    TOE NUW RHW SPW VOW ADR NPT NMN DMO RMT RWT""".split()
)

SYSTEM_TYPES = (
    "Motorola 800/900",
    "Motorola VHF/UHF",
    "P25 manual",
    "P25 auto",
    "EDACS standard",
    "EDACS narrow",
    "LTR",
)
MULTI_SITE = ("Off", "Roam", "Stat")
FLEET_MAPS = ("Type II",) + tuple(f"E1P{n}" for n in range(1, 17)) + ("Custom",)
FLEET_BLOCKS = tuple(f"S{n:02d}" for n in range(15))

SERVICE_TYPES = (
    "Public safety",
    "Aircraft",
    "Amateur radio",
    "Citizens band",
    "Marine",
    "FRS/GMRS/MURS",
    "Railroad",
)
SERVICE_GROUPS: tuple[tuple[str, ...], ...] = (
    ("33.4-46.5 MHz", "151-170 MHz", "453-467 MHz", "764-806 MHz", "851-869 MHz"),
    ("108-118 MHz", "118-137 MHz", "138-150 MHz", "225-400 MHz"),
    ("10 m", "6 m", "2 m", "1.25 m", "70 cm", "33 cm", "23 cm"),
    tuple(f"CB {n}" for n in range(1, 41)),
    tuple(
        f"Ch {c}"
        for c in (
            "1 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20 20a 21 22 23 24 24a 25 25a 26 26a 27 "
            "27a 28 28a 63 64 64a 65 66 67 68 69 70 71 72 73 74 77 78 79 80 81 82 83 84 84a 85 "
            "85a 86 86a 87 87a 88"
        ).split()
    ),
    tuple(f"Ch {n}" for n in range(1, 35)),
    (),
)
SWEEP_ALL_GROUPS = (
    "25-54 MHz",
    "108-137 MHz",
    "137-174 MHz",
    "216-300 MHz",
    "300-406 MHz",
    "406-470 MHz",
    "470-512 MHz",
    "764-806 MHz",
    "806-869 MHz",
    "896-1300 MHz",
)
SWEEP_TYPES = ("All bands", "Public safety")

SCAN_LIST_NAMES = tuple(f"List {n}" for n in range(1, 21)) + ("Favorites", "Skywarn")
DEFAULT_SCAN_LIST = ("None",) + tuple(f"List {n}" for n in range(1, 21)) + (
    "Favorites",
    "Skywarn",
)
TGID_FORMATS = ("Decimal", "Hex", "Native")
