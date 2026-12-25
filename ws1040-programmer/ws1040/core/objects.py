"""Objects: channels, trunking systems, talkgroups, searches and sweepers.

The object table at 0x0980 has one LE16 entry per object slot: bits 12-15 the
kind, bit 11 "head of a thing", bits 0-10 the next slot (0x7FF ends a chain).
Each slot owns a 32-byte record at 0x1800 + 32*n. A thing longer than one slot
(a trunking system, a search) is read as one byte stream over its chain
(see spec: Objects). Allocation follows the rules recorded in OpenPSR's
memory map, so files stay interchangeable with the vendor editor.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from enum import IntEnum

from ws1040.core import tables as t
from ws1040.core.fields import Field, FieldValue, Kind, encode_text, write_field
from ws1040.core.image import (
    OBJECT_COUNT,
    RECORD_SIZE,
    RECORDS_AT,
    TABLE_AT,
    diff_offsets,
    le,
    put,
    u16,
    u24,
)
from ws1040.core.result import Err, Result

END = 0x7FF
HEAD = 0x0800
FREE = 0xFFFF
NO_SYSTEM = 0xFFFF


class ObjKind(IntEnum):
    """What a table entry's top four bits say a slot holds."""

    CHANNEL = 0
    TALKGROUP = 1
    SYSTEM = 2
    SEARCH = 3
    SWEEPER = 4
    FREE = 15


@dataclass(frozen=True, slots=True)
class Thing:
    """One programmed thing, however many slots it spans.

    Attributes:
        kind: What it is.
        head: Its head slot, which is also its object ID.
        chain: Every slot it uses, in stream order (head first).
        stream: The records of the chain joined together (32 bytes per slot).
    """

    kind: ObjKind
    head: int
    chain: tuple[int, ...]
    stream: bytes


# ---- table and records -------------------------------------------------------


def entry(image: bytes, slot: int) -> int:
    """Return the object table entry of a slot.

    Args:
        image: A whole image.
        slot: 0..1851.
    """
    return u16(image, TABLE_AT + 2 * slot)


def set_entry(image: bytes, slot: int, value: int) -> bytes:
    """Return a copy of the image with one table entry changed.

    Args:
        image: A whole image.
        slot: 0..1851.
        value: The new LE16 entry.
    """
    return put(image, TABLE_AT + 2 * slot, le(value, 2))


def record(image: bytes, slot: int) -> bytes:
    """Return a slot's 32-byte record.

    Args:
        image: A whole image.
        slot: 0..1851.
    """
    start = RECORDS_AT + RECORD_SIZE * slot
    return image[start : start + RECORD_SIZE]


def entry_kind(value: int) -> ObjKind:
    """Return the kind an entry encodes; unknown kinds read as FREE.

    Args:
        value: A table entry.
    """
    raw = value >> 12
    return ObjKind(raw) if raw in ObjKind._value2member_map_ else ObjKind.FREE


def read_chain(image: bytes, head: int) -> Result[tuple[int, ...]]:
    """Follow a chain from its head slot.

    Args:
        image: A whole image.
        head: The head slot.

    Returns:
        The slots in order, or an Err of kind ``broken_chain`` for a loop or a
        link past the table.
    """
    slots = [head]
    nxt = entry(image, head) & END
    while nxt != END:
        if nxt >= OBJECT_COUNT or nxt in slots or len(slots) > 16:
            return Err("broken_chain", f"Object {head}'s chain is broken at slot {nxt}.")
        slots.append(nxt)
        nxt = entry(image, nxt) & END
    return tuple(slots)


def read_stream(image: bytes, chain: tuple[int, ...]) -> bytes:
    """Join a chain's records into one stream.

    Args:
        image: A whole image.
        chain: Slots in order.
    """
    return b"".join(record(image, s) for s in chain)


def write_stream(image: bytes, chain: tuple[int, ...], stream: bytes) -> bytes:
    """Return a copy of the image with a stream spread back over its chain.

    Args:
        image: A whole image.
        chain: Slots in order; the stream is 32 bytes per slot.
        stream: The new records.
    """
    out = image
    for i, slot in enumerate(chain):
        out = put(out, RECORDS_AT + RECORD_SIZE * slot, stream[i * RECORD_SIZE : (i + 1) * RECORD_SIZE])
    return out


def things(image: bytes) -> tuple[Thing, ...]:
    """Return every programmed thing, in slot order of its head.

    Args:
        image: A whole image. Broken chains are skipped (see problems()).
    """
    found: list[Thing] = []
    for slot in range(OBJECT_COUNT):
        value = entry(image, slot)
        kind = entry_kind(value)
        if kind is ObjKind.FREE or not value & HEAD:
            continue
        if kind in (ObjKind.CHANNEL, ObjKind.TALKGROUP):
            found.append(Thing(kind, slot, (slot,), record(image, slot)))
            continue
        chain = read_chain(image, slot)
        if not isinstance(chain, Err):
            found.append(Thing(kind, slot, chain, read_stream(image, chain)))
    return tuple(found)


def of_kind(items: tuple[Thing, ...], *kinds: ObjKind) -> tuple[Thing, ...]:
    """Return the things of the given kinds.

    Args:
        items: Things from things().
        kinds: The kinds wanted.
    """
    return tuple(x for x in items if x.kind in kinds)


def find(image: bytes, head: int) -> Thing | None:
    """Return the thing whose head is a slot, or None.

    Args:
        image: A whole image.
        head: The head slot (object ID).
    """
    return next((x for x in things(image) if x.head == head), None)


def free_slots(image: bytes) -> tuple[int, ...]:
    """Return the free slots, lowest first.

    Args:
        image: A whole image.
    """
    return tuple(s for s in range(OBJECT_COUNT) if entry(image, s) == FREE)


def used_slots(image: bytes) -> int:
    """Return how many slots are in use.

    Args:
        image: A whole image.
    """
    return OBJECT_COUNT - len(free_slots(image))


def update(image: bytes, thing: Thing, stream: bytes) -> bytes:
    """Return a copy of the image with a thing's stream replaced.

    Args:
        image: A whole image.
        thing: The thing being edited (its chain decides where bytes go).
        stream: The edited stream, the same length as thing.stream.
    """
    return write_stream(image, thing.chain, stream)


def _claim(image: bytes, kind: ObjKind, chain: tuple[int, ...], stream: bytes) -> bytes:
    """Write table entries and records for a new chain.

    Args:
        image: A whole image.
        kind: The kind to store in each entry.
        chain: The slots to use, head first.
        stream: Records for the chain.
    """
    out = image
    for i, slot in enumerate(chain):
        nxt = chain[i + 1] if i + 1 < len(chain) else END
        value = (int(kind) << 12) | (HEAD if i == 0 else 0) | nxt
        out = set_entry(out, slot, value)
    return write_stream(out, chain, stream)


def _release(image: bytes, chain: tuple[int, ...]) -> bytes:
    """Free slots: entries to FFFF and records zeroed, as the vendor editor does.

    Args:
        image: A whole image.
        chain: Slots to free.
    """
    out = image
    for slot in chain:
        out = set_entry(out, slot, FREE)
    return write_stream(out, chain, bytes(RECORD_SIZE * len(chain)))


# ---- shared record fields ------------------------------------------------------


def scan_lists(stream: bytes) -> frozenset[int]:
    """Return the scan lists a thing is in: 1-20, 21 Favorites, 22 Skywarn.

    Args:
        stream: A channel, talkgroup, search or sweeper stream.
    """
    bits = u24(stream, 1)
    return frozenset(n + 1 for n in range(22) if bits & (1 << n))


def with_scan_lists(stream: bytes, lists: frozenset[int]) -> bytes:
    """Return a copy of a stream in exactly these scan lists.

    Args:
        stream: A channel, talkgroup, search or sweeper stream.
        lists: 1-20, 21 Favorites, 22 Skywarn. Unknown top bits are kept.
    """
    keep = u24(stream, 1) & ~((1 << 22) - 1)
    bits = keep | sum(1 << (n - 1) for n in lists if 1 <= n <= 22)
    return put(stream, 1, le(bits, 3))


def lists_text(lists: frozenset[int]) -> str:
    """Return scan lists as compact text, such as "1 2 11 F S".

    Args:
        lists: From scan_lists().
    """
    names = {21: "F", 22: "S"}
    return " ".join(names.get(n, str(n)) for n in sorted(lists))


def _alert_fields() -> tuple[Field, ...]:
    """Return the alert byte (+0x16) Fields shared by every scannable kind."""
    return (
        Field("alarm", "Alarm", 0x16, Kind.BITS, mask=0x07, choices=t.ALARMS),
        Field("led_color", "LED color", 0x16, Kind.BITS, mask=0x70, choices=t.LED_COLORS),
        Field("led_flash", "LED flashes", 0x16, Kind.FLAG, mask=0x80),
        Field("led_latch", "LED stays lit", 0x16, Kind.FLAG, mask=0x08),
    )


def _common_fields() -> tuple[Field, ...]:
    """Return the tag, flag and delay Fields every scannable kind shares."""
    return (
        Field("tag", "Name", 0x04, Kind.TEXT, length=16),
        Field("lockout", "Locked out", 0x15, Kind.FLAG, mask=0x20),
        Field("priority", "Priority", 0x15, Kind.FLAG, mask=0x01),
        Field("delay_on", "Delay", 0x15, Kind.FLAG, mask=0x40),
        Field("delay", "Delay time", 0x17, Kind.U8, lo=1, hi=250, scale=0.1, unit="s"),
        Field("backlight", "Backlight", 0x15, Kind.BITS, mask=0x18, choices=t.BACKLIGHT_OBJECT),
    ) + _alert_fields()


HITS = Field("hits", "Hit count", 0x18, Kind.U16)

CHANNEL_FIELDS: tuple[Field, ...] = (
    Field("freq", "Frequency", 0x1A, Kind.FREQ),
    Field("mode", "Mode", 0x1D, Kind.BITS, mask=0x03, choices=t.MODES),
    Field("squelch", "Squelch", 0x1D, Kind.BITS, mask=0x70, choices=t.SQUELCH_TYPES),
    Field("sq_value", "Tone/code", 0x1E, Kind.U16),
) + _common_fields() + (
    Field("attenuator", "Attenuator (20 dB)", 0x15, Kind.FLAG, mask=0x04),
    Field("audio_boost", "AudioBoost", 0x15, Kind.FLAG, mask=0x80),
    Field("digital_agc", "Digital AGC", 0x15, Kind.FLAG, mask=0x02),
    Field("supertrack", "SuperTrack", 0x1D, Kind.FLAG, mask=0x80),
    HITS,
)

TALKGROUP_FIELDS: tuple[Field, ...] = (
    Field("tgid", "Talkgroup ID", 0x1C, Kind.U16),
    Field("private", "Private call", 0x15, Kind.FLAG, mask=0x02),
) + _common_fields() + (
    Field("audio_boost", "AudioBoost", 0x15, Kind.FLAG, mask=0x80),
    HITS,
)

SEARCH_COMMON: tuple[Field, ...] = _common_fields() + (
    Field("attenuator", "Attenuator (20 dB)", 0x15, Kind.FLAG, mask=0x04),
    Field("zeromatic", "ZeroMatic", 0x15, Kind.FLAG, mask=0x02),
    Field("scan_down", "Search downward", 0x15, Kind.FLAG, mask=0x80),
    HITS,
)

LIMIT_FIELDS: tuple[Field, ...] = (
    Field("low", "From", 0x1B, Kind.FREQ),
    Field("high", "To", 0x1E, Kind.FREQ),
    Field("smode", "Mode", 0x2D, Kind.U8, choices=t.SEARCH_MODES),
) + SEARCH_COMMON


def service_fields(service: int) -> tuple[Field, ...]:
    """Return a service search's Fields, with one checkbox per group of its type.

    Args:
        service: The service type index (see tables.SERVICE_TYPES).
    """
    groups = t.SERVICE_GROUPS[service] if 0 <= service < len(t.SERVICE_GROUPS) else ()
    return (
        Field("service", "Service", 0x24, Kind.U8, choices=t.SERVICE_TYPES),
        Field("smode", "Mode", 0x2D, Kind.U8, choices=t.SEARCH_MODES),
    ) + tuple(
        Field(f"grp{n}", label, 0x25 + n // 8, Kind.FLAG, mask=1 << (n % 8))
        for n, label in enumerate(groups)
    ) + SEARCH_COMMON


SWEEPER_FIELDS: tuple[Field, ...] = (
    Field("sweep_type", "Sweep", 0x1A, Kind.U8, choices=t.SWEEP_TYPES),
    Field("special", "Special 1 MHz sweep", 0x1F, Kind.FLAG, mask=0x01),
) + tuple(
    Field(f"all{n}", f"All bands: {label}", 0x1B + n // 8, Kind.FLAG, mask=1 << (n % 8))
    for n, label in enumerate(t.SWEEP_ALL_GROUPS)
) + tuple(
    Field(f"ps{n}", f"Public safety: {label}", 0x1D, Kind.FLAG, mask=1 << n)
    for n, label in enumerate(t.SERVICE_GROUPS[0])
) + SEARCH_COMMON


def is_motorola_family(system_type: int) -> bool:
    """Return True for Motorola and P25 types, which use 10-slot chains.

    Args:
        system_type: 0..6 (see tables.SYSTEM_TYPES).
    """
    return system_type <= 3


def system_type(stream: bytes) -> int:
    """Return a system stream's type, 0..6.

    Args:
        stream: A trunking system stream.
    """
    return stream[1] & 0x07


def system_fields(stype: int) -> tuple[Field, ...]:
    """Return the Fields that apply to a system type (the vendor editor grays the rest).

    Args:
        stype: 0..6 (see tables.SYSTEM_TYPES).
    """
    base: tuple[Field, ...] = (
        Field("tag", "Name", 0x02, Kind.TEXT, length=16),
        Field("lockout", "Locked out", 0x74, Kind.FLAG, mask=0x20),
        Field("dwell", "Control channel dwell", 0x73, Kind.U8, hi=200, scale=0.1, unit="s",
              help="0 = automatic."),
        Field("audio_boost", "AudioBoost", 0x01, Kind.FLAG, mask=0x08),
        Field("attenuator", "Attenuator (20 dB)", 0x74, Kind.FLAG, mask=0x01),
        Field("nfm", "Narrow FM", 0x74, Kind.FLAG, mask=0x10),
        Field("digital_agc", "Digital AGC", 0x74, Kind.FLAG, mask=0x40),
        Field("supertrack", "SuperTrack", 0x74, Kind.FLAG, mask=0x80),
    )
    motorola: tuple[Field, ...] = (
        Field("multisite", "Multi-site", 0x01, Kind.BITS, mask=0x60, choices=t.MULTI_SITE),
        Field("roam_hi", "Roam threshold high", 0x75, Kind.U8, hi=99, unit="%"),
        Field("roam_lo", "Roam threshold low", 0x76, Kind.U8, hi=99, unit="%"),
        Field("stat_all", "Stat: scan all control channels", 0x74, Kind.FLAG, mask=0x02),
    )
    tables_field = Field(
        "tables", "Trunking tables", 0x74, Kind.BITS, mask=0x0C, choices=("Default", "Splinter", "Custom")
    )
    fleet = (Field("fleet", "Fleet map", 0x137, Kind.U8, choices=t.FLEET_MAPS),) + tuple(
        Field(f"block{b}", f"Block {b}", 0x138 + b, Kind.U8, choices=t.FLEET_BLOCKS) for b in range(8)
    )
    if stype in (0, 1):
        return base + motorola + (tables_field,) + fleet
    if stype == 2:
        return base + motorola + (tables_field,)
    if stype == 3:
        return base + motorola
    if stype == 5:
        return base + (Field("narrow_invert", "EDACS narrow invert", 0x01, Kind.FLAG, mask=0x80),)
    if stype == 6:
        return base + (Field("auto_hr", "LTR auto home repeater", 0x01, Kind.FLAG, mask=0x10),)
    return base


LCN_FIELDS: tuple[Field, ...] = tuple(
    Field(f"lcn{n}", f"LCN {n}", 0x13 + 3 * (n - 1), Kind.FREQ) for n in range(1, 33)
)


def table_row_fields(row: int) -> tuple[Field, ...]:
    """Return one custom frequency table row's Fields (Motorola and P25).

    Args:
        row: 0..15.
    """
    base = 0x77 + 12 * row
    return (
        Field(f"t{row}_lo", "Low channel", base, Kind.U16),
        Field(f"t{row}_hi", "High channel", base + 2, Kind.U16),
        Field(f"t{row}_step", "Step", base + 4, Kind.U16, hi=320, help="In 625 Hz steps (12.5 kHz = 20)."),
        Field(f"t{row}_offset", "Offset", base + 7, Kind.U16),
        Field(f"t{row}_base", "Base", base + 9, Kind.FREQ),
    )


def fields_for(thing: Thing) -> tuple[Field, ...]:
    """Return the editable Fields of a thing.

    Args:
        thing: Any thing from things().
    """
    if thing.kind is ObjKind.CHANNEL:
        return CHANNEL_FIELDS
    if thing.kind is ObjKind.TALKGROUP:
        return TALKGROUP_FIELDS
    if thing.kind is ObjKind.SYSTEM:
        return system_fields(system_type(thing.stream))
    if thing.kind is ObjKind.SWEEPER:
        return SWEEPER_FIELDS
    if thing.stream[0x1A] == 1:
        return service_fields(thing.stream[0x24])
    return LIMIT_FIELDS


def edit_field(stream: bytes, field: Field, value: FieldValue) -> Result[bytes]:
    """Set one Field on a thing's stream, keeping the scanner's paired bytes in step.

    A limit search keeps a second copy of its low frequency at +0x21, and a
    new service type starts with every group switched on (as the vendor editor does).

    Args:
        stream: The thing's stream.
        field: A Field from fields_for().
        value: The new value.
    """
    out = write_field(stream, field, value)
    if isinstance(out, Err):
        return out
    if field.key == "low" and isinstance(value, int):
        return put(out, 0x21, le(value, 3))
    if field.key == "service":
        return put(out, 0x25, b"\xff" * 8)
    if field.key == "fleet":
        return put(out, 0x138, bytes(8))
    return out


# ---- talkgroup IDs and wildcards ---------------------------------------------


def is_wildcard(stream: bytes) -> bool:
    """Return True for a wildcard talkgroup (ID bytes FF FF FF).

    Args:
        stream: A talkgroup record.
    """
    return stream[0x1C:0x1F] == b"\xff\xff\xff"


def with_wildcard(stream: bytes, wildcard: bool, tgid: int = 0) -> bytes:
    """Return a talkgroup record made a wildcard, or given a plain ID.

    Args:
        stream: A talkgroup record.
        wildcard: True to make it match any talkgroup.
        tgid: The ID to store when wildcard is False.
    """
    tail = b"\xff\xff\xff" if wildcard else le(tgid, 2) + b"\x00"
    return put(stream, 0x1C, tail)


def format_tgid(raw: int, stype: int, fmt: int) -> str:
    """Return a talkgroup ID as the person wants to see it.

    Args:
        raw: The stored 16-bit ID.
        stype: The system type, which decides the native form.
        fmt: 0 decimal, 1 hex, 2 native (EDACS AFS AA-FFS, LTR A-HH-UUU).
    """
    if fmt == 1:
        return f"{raw:04X}"
    if fmt == 2 and stype in (4, 5) and raw <= 0x7FF:  # AFS is 11 bits
        return f"{raw >> 7:02d}-{(raw >> 3) & 0xF:02d}{raw & 7}"
    if fmt == 2 and stype == 6:
        return f"{raw >> 13}-{(raw >> 8) & 0x1F:02d}-{raw & 0xFF:03d}"
    return str(raw)


def parse_tgid(text: str, stype: int, fmt: int) -> Result[int]:
    """Parse a talkgroup ID typed in decimal, hex or the system's native form.

    Args:
        text: What the person typed.
        stype: The system type.
        fmt: 0 decimal, 1 hex, 2 native.

    Returns:
        The 16-bit ID, or an Err of kind ``bad_tgid``.
    """
    s = text.strip()
    try:
        if fmt == 1:
            raw = int(s, 16)
        elif fmt == 2 and stype in (4, 5) and "-" in s:
            agency, rest = s.split("-", 1)
            a, f, sub = int(agency), int(rest[:-1]), int(rest[-1])
            if not (a < 16 and f < 16 and sub < 8):
                return Err("bad_tgid", "EDACS AFS is AA-FFS: agency 0-15, fleet 0-15, subfleet 0-7.")
            raw = (a << 7) | (f << 3) | sub
        elif fmt == 2 and stype == 6 and s.count("-") == 2:
            area, home, user = (int(p) for p in s.split("-"))
            if not (area < 8 and home < 32 and user < 256):
                return Err("bad_tgid", "LTR is A-HH-UUU: area 0-7, home 0-31, user 0-255.")
            raw = (area << 13) | (home << 8) | user
        else:
            raw = int(s)
    except ValueError:
        return Err("bad_tgid", "That is not a talkgroup ID in the chosen format.")
    if not 0 <= raw <= 0xFFFF:
        return Err("bad_tgid", "Talkgroup IDs go from 0 to 65535.")
    return raw


def system_of(stream: bytes) -> int:
    """Return the system head a talkgroup belongs to (NO_SYSTEM when none).

    Args:
        stream: A talkgroup record.
    """
    return u16(stream, 0x1A)


def talkgroups_of(items: tuple[Thing, ...], head: int) -> tuple[Thing, ...]:
    """Return the talkgroups that belong to a system.

    Args:
        items: Things from things().
        head: The system's head slot.
    """
    return tuple(x for x in items if x.kind is ObjKind.TALKGROUP and system_of(x.stream) == head)


# ---- adding, duplicating, deleting -------------------------------------------

Added = tuple[bytes, int]


def _full() -> Err:
    """Return the Err for a full memory."""
    return Err("memory_full", "The scanner's memory is full; delete something first.")


def _tag(text: str) -> Result[bytes]:
    """Return a 16-character tag, or an Err.

    Args:
        text: The name.
    """
    return encode_text(text, 16)


def new_channel(image: bytes, tag: str, freq_units: int) -> Result[Added]:
    """Add a conventional channel in the lowest free slot.

    Args:
        image: A whole image.
        tag: Its name, up to 16 characters.
        freq_units: Its frequency in 625 Hz steps.

    Returns:
        (new image, slot), or an Err.
    """
    free = free_slots(image)
    name = _tag(tag)
    if isinstance(name, Err):
        return name
    if not free:
        return _full()
    rec = bytearray(RECORD_SIZE)  # local scratch buffer, frozen to bytes below
    rec[0:4] = b"\x00\x01\x00\x00"
    rec[4:20] = name
    rec[0x15], rec[0x17], rec[0x1D] = 0x42, 0x14, 0x83
    rec[0x1A:0x1D] = le(freq_units, 3)
    return _claim(image, ObjKind.CHANNEL, (free[0],), bytes(rec)), free[0]


def new_talkgroup(image: bytes, system: int, tag: str, tgid: int) -> Result[Added]:
    """Add a talkgroup to a system, in the lowest free slot.

    Args:
        image: A whole image.
        system: The system's head slot.
        tag: Its name.
        tgid: Its 16-bit ID.
    """
    free = free_slots(image)
    name = _tag(tag)
    if isinstance(name, Err):
        return name
    if not free:
        return _full()
    rec = bytearray(RECORD_SIZE)
    rec[0:4] = b"\x01\x01\x00\x00"
    rec[4:20] = name
    rec[0x15], rec[0x17] = 0x40, 0x14
    rec[0x1A:0x1C] = le(system, 2)
    rec[0x1C:0x1E] = le(tgid, 2)
    return _claim(image, ObjKind.TALKGROUP, (free[0],), bytes(rec)), free[0]


def chain_length(stype: int) -> int:
    """Return how many slots a system of a type uses.

    Args:
        stype: 0..6.
    """
    return 10 if is_motorola_family(stype) else 4


def new_system(image: bytes, stype: int, tag: str) -> Result[Added]:
    """Add a trunking system in the highest free slots (head highest).

    Args:
        image: A whole image.
        stype: The system type, 0..6.
        tag: Its name.
    """
    count = chain_length(stype)
    free = free_slots(image)
    name = _tag(tag)
    if isinstance(name, Err):
        return name
    if len(free) < count:
        return _full()
    chain = tuple(reversed(free[-count:]))
    rec = bytearray(RECORD_SIZE * count)
    rec[0], rec[1] = 0x02, stype
    rec[2:18] = name
    rec[0x74:0x77] = b"\xc0\x5f\x4b" if is_motorola_family(stype) else b"\xc0\x00\x00"
    return _claim(image, ObjKind.SYSTEM, chain, bytes(rec)), chain[0]


def new_search(image: bytes, kind: ObjKind, service: int | None = None) -> Result[Added]:
    """Add a limit search, service search or sweeper in the two lowest free slots.

    Args:
        image: A whole image.
        kind: ObjKind.SEARCH or ObjKind.SWEEPER.
        service: For a search, None makes a limit search (25-1300 MHz), a
            service type index makes a service search.
    """
    free = free_slots(image)
    if len(free) < 2:
        return _full()
    rec = bytearray(2 * RECORD_SIZE)
    rec[0] = int(kind)
    rec[1] = 0x01
    rec[0x15], rec[0x17] = 0x42, 0x14
    if kind is ObjKind.SWEEPER:
        rec[4:20] = b"Spectrum Sweeper"
        rec[0x1B:0x20] = b"\xff\x03\x1f\x02\x00"
        rec[0x20], rec[0x22], rec[0x24] = 0x6F, 0x64, 0x65
    elif service is None:
        rec[4:20] = b"Limit Search".ljust(16)
        low, high = le(40_000, 3), le(2_080_000, 3)  # 25.0 and 1300.0 MHz
        rec[0x1B:0x1E], rec[0x1E:0x21], rec[0x21:0x24] = low, high, low
        rec[0x24], rec[0x26], rec[0x28], rec[0x2D] = 0x20, 0x20, 0x20, 2
    else:
        rec[4:20] = t.SERVICE_TYPES[service][:16].ljust(16).encode("ascii")
        rec[0x1A], rec[0x24], rec[0x2D] = 1, service, 2
        rec[0x25:0x2D] = b"\xff" * 8
    return _claim(image, kind, (free[0], free[1]), bytes(rec)), free[0]


def delete(image: bytes, thing: Thing) -> bytes:
    """Delete a thing; deleting a system also deletes its talkgroups.

    Args:
        image: A whole image.
        thing: What to delete.
    """
    out = _release(image, thing.chain)
    if thing.kind is ObjKind.SYSTEM:
        for tg in talkgroups_of(things(image), thing.head):
            out = _release(out, tg.chain)
    return out


def duplicate(image: bytes, thing: Thing) -> Result[Added]:
    """Copy a thing into free slots, with its hit count zeroed.

    Systems are copied without their talkgroups, as the vendor editor does.

    Args:
        image: A whole image.
        thing: What to copy.
    """
    count = len(thing.chain)
    free = free_slots(image)
    if len(free) < count:
        return _full()
    chain = tuple(reversed(free[-count:])) if thing.kind is ObjKind.SYSTEM else free[:count]
    stream = thing.stream if thing.kind is ObjKind.SYSTEM else put(thing.stream, 0x18, b"\x00\x00")
    return _claim(image, thing.kind, chain, stream), chain[0]


def change_system_type(image: bytes, thing: Thing, stype: int) -> Result[bytes]:
    """Change a system's type, growing or shrinking its chain when the family changes.

    Rules from the vendor editor: the head stays; on a family change the other
    slots are freed and new ones taken from the lowest free slots; the stream is
    cut at 128 bytes or zero-filled to 320; EDACS and LTR get roam thresholds 0
    and Motorola/P25 get 95/75 when they were 0; P25 auto, EDACS and LTR drop
    custom tables.

    Args:
        image: A whole image.
        thing: A trunking system.
        stype: The new type, 0..6.
    """
    stream = put(thing.stream, 1, bytes(((thing.stream[1] & 0xF8) | stype,)))
    if stype >= 3:
        stream = put(stream, 0x74, bytes((stream[0x74] & ~0x0C & 0xFF,)))
    if not is_motorola_family(stype):
        stream = put(stream, 0x75, b"\x00\x00")
    elif stream[0x75] == 0 and stream[0x76] == 0:
        stream = put(stream, 0x75, b"\x5f\x4b")
    count = chain_length(stype)
    if count == len(thing.chain):
        return update(image, thing, stream)
    freed = _release(image, thing.chain[1:])
    free = free_slots(freed)
    if len(free) < count - 1:
        return _full()
    chain = (thing.head,) + free[: count - 1]
    sized = stream[: RECORD_SIZE * count].ljust(RECORD_SIZE * count, b"\x00")
    return _claim(freed, ObjKind.SYSTEM, chain, sized)


def renumber_lists(image: bytes, thing: Thing, lists: frozenset[int]) -> bytes:
    """Return the image with a thing placed in exactly these scan lists.

    Args:
        image: A whole image.
        thing: A channel, talkgroup, search or sweeper.
        lists: 1-20, 21 Favorites, 22 Skywarn.
    """
    return update(image, thing, with_scan_lists(thing.stream, lists))


def refresh(image: bytes, thing: Thing) -> Thing:
    """Return a thing re-read from an image (after an edit).

    Args:
        image: The image after the edit.
        thing: The thing as it was.
    """
    return replace(thing, stream=read_stream(image, thing.chain))


# ---- checks ---------------------------------------------------------------------


def problems(image: bytes) -> tuple[str, ...]:
    """Return sentences about things the scanner would trip over.

    Args:
        image: A whole image.
    """
    found: list[str] = []
    items = things(image)
    heads = {x.head for x in of_kind(items, ObjKind.SYSTEM)}
    for slot in range(OBJECT_COUNT):
        value = entry(image, slot)
        if entry_kind(value) in (ObjKind.SYSTEM, ObjKind.SEARCH, ObjKind.SWEEPER) and value & HEAD:
            chain = read_chain(image, slot)
            if isinstance(chain, Err):
                found.append(chain.msg)
    for x in items:
        tag = x.stream[4:20].decode("ascii", "replace").strip()
        if x.kind is ObjKind.TALKGROUP and system_of(x.stream) not in heads | {NO_SYSTEM}:
            found.append(f"Talkgroup {x.head} ({tag}) points at a system that is not there.")
        if x.kind is ObjKind.CHANNEL and u24(x.stream, 0x1A) == 0:
            found.append(f"Channel {x.head} ({tag}) has no frequency.")
    for system in of_kind(items, ObjKind.SYSTEM):
        if not talkgroups_of(items, system.head):
            name = system.stream[2:18].decode("ascii", "replace").strip()
            found.append(f"System {name} has no talkgroups, so the scanner will never scan it.")
    return tuple(found)


# ---- squelch codes ------------------------------------------------------------


def squelch_text(sq_type: int, value: int) -> str:
    """Return a channel's tone or code as text.

    Args:
        sq_type: 0 none, 1 CTCSS, 2 DCS, 3 P25 NAC, 4 search.
        value: The stored LE16: a list index for CTCSS and DCS, the NAC itself for P25.
    """
    if sq_type == 1:
        return t.CTCSS_TONES[value] if value < len(t.CTCSS_TONES) else f"? ({value})"
    if sq_type == 2:
        return t.DCS_CODES[value] if value < len(t.DCS_CODES) else f"? ({value})"
    if sq_type == 3:
        return f"{value:03X}"
    return ""


def squelch_choices(sq_type: int) -> tuple[str, ...]:
    """Return the dropdown choices for a squelch type (empty for free text or none).

    Args:
        sq_type: 0..4 as in squelch_text().
    """
    return {1: t.CTCSS_TONES, 2: t.DCS_CODES}.get(sq_type, ())


def parse_squelch(sq_type: int, text: str) -> Result[int]:
    """Parse a tone, DCS code or NAC typed or picked by the person.

    Args:
        sq_type: 0..4 as in squelch_text().
        text: A CTCSS tone ("100.0"), a DCS code ("023"), or a NAC in hex ("293").

    Returns:
        The value to store, or an Err of kind ``bad_code``.
    """
    s = text.strip()
    if sq_type in (0, 4):
        return 0
    if sq_type == 3:
        try:
            nac = int(s, 16)
        except ValueError:
            return Err("bad_code", "A P25 NAC is three hex digits, such as 293.")
        return nac if 0 <= nac <= 0xFFF else Err("bad_code", "A P25 NAC is 000 to FFF.")
    choices = squelch_choices(sq_type)
    if s.lower() in ("", "search", "srch"):
        return 0
    wanted = s.zfill(3) if sq_type == 2 else s
    if sq_type == 1:
        try:
            wanted = f"{float(s):.1f}"
        except ValueError:
            return Err("bad_code", "Type a CTCSS tone such as 100.0.")
    if wanted not in choices:
        return Err("bad_code", f"{s} is not a code this scanner knows.")
    return choices.index(wanted)


def real_differences(written: bytes, read_back: bytes) -> tuple[int, ...]:
    """Return offsets that differ, leaving out hit counts the scanner updates by itself.

    A scanner that hears something between the write and the read-back counts a
    hit, which is not a failed write.

    Args:
        written: The image that was sent.
        read_back: The image read afterwards.
    """
    counted = {ObjKind.CHANNEL, ObjKind.TALKGROUP, ObjKind.SEARCH, ObjKind.SWEEPER}

    def is_hit_count(offset: int) -> bool:
        if offset < RECORDS_AT:
            return False
        slot, inner = divmod(offset - RECORDS_AT, RECORD_SIZE)
        value = entry(written, slot)
        return inner in (0x18, 0x19) and bool(value & HEAD) and entry_kind(value) in counted

    return tuple(o for o in diff_offsets(written, read_back) if not is_hit_count(o))
