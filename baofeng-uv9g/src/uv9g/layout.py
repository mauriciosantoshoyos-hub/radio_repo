"""Addresses and sizes in the UV-9G Memory Map.

These come from CHIRP's ``baofeng_wp970i.py`` driver (class ``UV9G``) and
``baofeng_common.py``. See spec: Memory Map for sources and which parts
are unverified.
"""

from __future__ import annotations

#: Bytes of radio memory read by a Clone.
MEMORY_SIZE = 0x2000
#: Bytes of the ident reply the radio sends when it enters Clone Mode.
IDENT_SIZE = 8

CHANNEL_COUNT = 128
CHANNEL_BASE = 0x0000
CHANNEL_SIZE = 16
NAME_BASE = 0x1000
NAME_SIZE = 16
NAME_LENGTH = 7

PTT_ID_BASE = 0x0B00
PTT_ID_COUNT = 15
PTT_ID_SIZE = 16
DTMF_CODE_LENGTH = 5

ANI_CODE = 0x0CAA
ANI_ID = 0x0CAF
DTMF_ON = 0x0CB2
DTMF_OFF = 0x0CB3

SETTINGS_BASE = 0x0E20
MR_CHANNEL_A = 0x0E76
MR_CHANNEL_B = 0x0E77
VFO_A = 0x0F00
VFO_B = 0x0F20
FM_PRESET = 0x0F4E

SIX_POWER_ON_MSG = 0x1ED0
POWER_ON_MSG = 0x1EE0
FIRMWARE_MSG = 0x1EF0
MESSAGE_LINE_LENGTH = 7

LIMIT_VHF = 0x1FC0
LIMIT_UHF = 0x1FC5

#: Characters the radio accepts in a channel name (CHIRP's list).
NAME_CHARS = (
    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz 1234567890"
    "!@#$%^&*()+-=[]:\";'<>?,./"
)
#: Index of each DTMF character in the stored code (index 10 is unused).
DTMF_TABLE = "0123456789 *#ABCD"
DTMF_CHARS = "0123456789*#ABCD"

#: Frequency bands the radio can tune, in hertz, inclusive (CHIRP's ranges).
BANDS: tuple[tuple[int, int], ...] = (
    (130_000_000, 180_000_000),
    (400_000_000, 521_000_000),
)

#: Memory written in every Write (CHIRP's ``_ranges`` for this radio).
SAFE_WRITE_RANGES: tuple[tuple[int, int], ...] = (
    (0x0000, 0x0DF0),
    (0x0E00, 0x1800),
    (0x1EE0, 0x1EF0),
    (0x1F60, 0x1F70),
    (0x1F80, 0x1F90),
    (0x1FC0, 0x1FD0),
)
#: Memory written when the Aux Area matches the radio (CHIRP's wider list).
FULL_WRITE_RANGES: tuple[tuple[int, int], ...] = (
    (0x0000, 0x0DF0),
    (0x0E00, 0x1800),
    (0x1E80, 0x2000),
)
#: Aux Area pieces compared between the Image and the radio before a Write.
AUX_COMPARE_RANGES: tuple[tuple[int, int], ...] = (
    (0x1F00, 0x1F60),
    (0x1F70, 0x1F80),
    (0x1F90, 0x1FC0),
)
