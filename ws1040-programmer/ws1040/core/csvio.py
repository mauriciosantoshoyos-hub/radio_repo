"""Channel and talkgroup spreadsheets (CSV) in and out (see spec: CSV).

Rows that cannot be used are skipped and reported; the rest are added.
"""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass

from ws1040.core import tables as t
from ws1040.core.fields import Field, FieldValue, by_key, read_field
from ws1040.core.freq import parse_mhz, units_to_mhz
from ws1040.core.objects import (
    CHANNEL_FIELDS,
    ObjKind,
    TALKGROUP_FIELDS,
    Thing,
    edit_field,
    format_tgid,
    lists_text,
    new_channel,
    new_talkgroup,
    parse_squelch,
    parse_tgid,
    refresh,
    scan_lists,
    squelch_text,
    talkgroups_of,
    things,
    update,
    with_scan_lists,
)
from ws1040.core.result import Err, Result

CHANNEL_COLUMNS = (
    "Name", "Frequency", "Mode", "Squelch", "Tone/code", "Scan lists",
    "Priority", "Lockout", "Delay", "Delay time", "Attenuator", "AudioBoost", "Alarm", "LED color",
)
TALKGROUP_COLUMNS = (
    "Name", "ID", "Type", "Scan lists", "Priority", "Lockout", "Delay", "Delay time",
    "AudioBoost", "Alarm", "LED color",
)

# Column -> (field key, how its text maps); shared by both kinds.
_FLAG_COLUMNS = {
    "Priority": "priority", "Lockout": "lockout", "Delay": "delay_on",
    "Attenuator": "attenuator", "AudioBoost": "audio_boost",
}
_PICK_COLUMNS = {"Mode": ("mode", t.MODES), "Alarm": ("alarm", t.ALARMS), "LED color": ("led_color", t.LED_COLORS)}


@dataclass(frozen=True, slots=True)
class Imported:
    """The outcome of an import.

    Attributes:
        image: The image with the new rows added.
        added: How many rows became objects.
        skipped: One sentence per row left out, with its row number.
    """

    image: bytes
    added: int
    skipped: tuple[str, ...]


def parse_lists(text: str) -> Result[frozenset[int]]:
    """Parse scan list text such as "1 2 11 F S".

    Args:
        text: Numbers 1-20, F for Favorites, S for Skywarn, separated by spaces or commas.
    """
    out: set[int] = set()
    for part in text.replace(",", " ").split():
        p = part.upper()
        if p in ("F", "FAV"):
            out.add(21)
        elif p in ("S", "SKY"):
            out.add(22)
        elif p.isdigit() and 1 <= int(p) <= 20:
            out.add(int(p))
        else:
            return Err("bad_lists", f"{part} is not a scan list (1-20, F or S).")
    return frozenset(out)


def _yes(value: FieldValue) -> str:
    """Return Yes or No for a flag.

    Args:
        value: A FLAG field's value.
    """
    return "Yes" if value else "No"


def channel_row(thing: Thing) -> dict[str, str]:
    """Return one channel as a spreadsheet row.

    Args:
        thing: A conventional channel.
    """
    s = thing.stream
    v = {f.key: read_field(s, f) for f in CHANNEL_FIELDS}
    sq = int(v["squelch"])
    return {
        "Name": str(v["tag"]),
        "Frequency": units_to_mhz(int(v["freq"])),
        "Mode": t.MODES[int(v["mode"])],
        "Squelch": t.SQUELCH_TYPES[sq] if sq < len(t.SQUELCH_TYPES) else "None",
        "Tone/code": squelch_text(sq, int(v["sq_value"])),
        "Scan lists": lists_text(scan_lists(s)),
        "Priority": _yes(v["priority"]),
        "Lockout": _yes(v["lockout"]),
        "Delay": _yes(v["delay_on"]),
        "Delay time": f"{int(v['delay']) / 10:.1f}",
        "Attenuator": _yes(v["attenuator"]),
        "AudioBoost": _yes(v["audio_boost"]),
        "Alarm": t.ALARMS[int(v["alarm"])],
        "LED color": t.LED_COLORS[int(v["led_color"])],
    }


def talkgroup_row(thing: Thing, stype: int, fmt: int) -> dict[str, str]:
    """Return one talkgroup as a spreadsheet row.

    Args:
        thing: A talkgroup.
        stype: Its system's type (for the ID's native form).
        fmt: ID format, 0 decimal, 1 hex, 2 native.
    """
    s = thing.stream
    v = {f.key: read_field(s, f) for f in TALKGROUP_FIELDS}
    wildcard = s[0x1C:0x1F] == b"\xff\xff\xff"
    return {
        "Name": str(v["tag"]),
        "ID": "*" if wildcard else format_tgid(int(v["tgid"]), stype, fmt),
        "Type": "Private" if v["private"] else "Group",
        "Scan lists": lists_text(scan_lists(s)),
        "Priority": _yes(v["priority"]),
        "Lockout": _yes(v["lockout"]),
        "Delay": _yes(v["delay_on"]),
        "Delay time": f"{int(v['delay']) / 10:.1f}",
        "AudioBoost": _yes(v["audio_boost"]),
        "Alarm": t.ALARMS[int(v["alarm"])],
        "LED color": t.LED_COLORS[int(v["led_color"])],
    }


def to_csv(columns: tuple[str, ...], rows: tuple[dict[str, str], ...]) -> str:
    """Return rows as CSV text with a header line.

    Args:
        columns: Column names, in order.
        rows: One dict per row.
    """
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=list(columns), lineterminator="\r\n")
    writer.writeheader()
    for row in rows:
        writer.writerow(row)
    return out.getvalue()


def export_channels(image: bytes) -> str:
    """Return every conventional channel as CSV.

    Args:
        image: A whole image.
    """
    rows = tuple(channel_row(x) for x in things(image) if x.kind is ObjKind.CHANNEL)
    return to_csv(CHANNEL_COLUMNS, rows)


def export_talkgroups(image: bytes, system: Thing, fmt: int) -> str:
    """Return one system's talkgroups as CSV.

    Args:
        image: A whole image.
        system: The trunking system.
        fmt: ID format, 0 decimal, 1 hex, 2 native.
    """
    stype = system.stream[1] & 0x07
    rows = tuple(talkgroup_row(x, stype, fmt) for x in talkgroups_of(things(image), system.head))
    return to_csv(TALKGROUP_COLUMNS, rows)


def _apply(stream: bytes, fields: tuple[Field, ...], row: dict[str, str]) -> Result[bytes]:
    """Apply the shared optional columns of a row to a new object's stream.

    Args:
        stream: The new object's record.
        fields: The object kind's Fields.
        row: The CSV row; blank or missing cells keep the default.
    """
    out = stream
    keys = {f.key for f in fields}
    for column, key in _FLAG_COLUMNS.items():
        cell = row.get(column, "").strip().lower()
        if cell and key in keys:
            step = edit_field(out, by_key(fields, key), cell in ("yes", "y", "1", "true", "on"))
            if isinstance(step, Err):
                return step
            out = step
    for column, (key, choices) in _PICK_COLUMNS.items():
        cell = row.get(column, "").strip().lower()
        if cell and key in keys:
            names = [c.lower() for c in choices]
            if cell not in names:
                return Err("bad_cell", f"{column} '{row[column]}' is not one of: {', '.join(choices)}.")
            step = edit_field(out, by_key(fields, key), names.index(cell))
            out = out if isinstance(step, Err) else step
    delay = row.get("Delay time", "").strip()
    if delay:
        try:
            tenths = round(float(delay) * 10)
        except ValueError:
            return Err("bad_cell", f"Delay time '{delay}' is not a number of seconds.")
        step = edit_field(out, by_key(fields, "delay"), tenths)
        if isinstance(step, Err):
            return step
        out = step
    lists = parse_lists(row.get("Scan lists", ""))
    if isinstance(lists, Err):
        return lists
    return with_scan_lists(out, lists) if row.get("Scan lists", "").strip() else out


def _rows(text: str) -> tuple[dict[str, str], ...]:
    """Return CSV text as rows keyed by the header line.

    Args:
        text: CSV text whose first line names the columns.
    """
    return tuple({k.strip(): (v or "") for k, v in r.items() if k} for r in csv.DictReader(io.StringIO(text)))


def _channel_stream(stream: bytes, row: dict[str, str]) -> Result[bytes]:
    """Return a new channel's record with a row's squelch and optional columns.

    Args:
        stream: The record made by new_channel.
        row: The CSV row.
    """
    sq_name = row.get("Squelch", "").strip().lower() or "none"
    names = [s.lower() for s in t.SQUELCH_TYPES] + ["nac", "p25"]
    if sq_name not in names:
        return Err("bad_cell", f"Squelch '{row.get('Squelch')}' is not one of: {', '.join(t.SQUELCH_TYPES)}.")
    sq = min(names.index(sq_name), 3) if sq_name in ("nac", "p25") else names.index(sq_name)
    code = parse_squelch(sq, row.get("Tone/code", ""))
    if isinstance(code, Err):
        return code
    out = edit_field(stream, by_key(CHANNEL_FIELDS, "squelch"), sq)
    if isinstance(out, Err):
        return out
    out = edit_field(out, by_key(CHANNEL_FIELDS, "sq_value"), code)
    return out if isinstance(out, Err) else _apply(out, CHANNEL_FIELDS, row)


def import_channels(image: bytes, text: str) -> Imported:
    """Add one conventional channel per CSV row.

    Args:
        image: A whole image.
        text: CSV with at least Name and Frequency columns.
    """
    out, added, skipped = image, 0, []
    for n, row in enumerate(_rows(text), start=2):
        freq = parse_mhz(row.get("Frequency", ""))
        made = freq if isinstance(freq, Err) else new_channel(out, row.get("Name", "").strip()[:16], freq)
        if isinstance(made, Err):
            skipped.append(f"Row {n}: {made.msg}")
            continue
        candidate, slot = made
        thing = refresh(candidate, Thing(ObjKind.CHANNEL, slot, (slot,), b""))
        stream = _channel_stream(thing.stream, row)
        if isinstance(stream, Err):
            skipped.append(f"Row {n}: {stream.msg}")
            continue
        out, added = update(candidate, thing, stream), added + 1
    return Imported(out, added, tuple(skipped))


def import_talkgroups(image: bytes, system: Thing, text: str, fmt: int) -> Imported:
    """Add one talkgroup per CSV row to a system, skipping IDs it already has.

    Args:
        image: A whole image.
        system: The trunking system.
        text: CSV with at least Name and ID columns.
        fmt: How the ID column is written, 0 decimal, 1 hex, 2 native.
    """
    stype = system.stream[1] & 0x07
    existing = {x.stream[0x1C] | x.stream[0x1D] << 8 for x in talkgroups_of(things(image), system.head)}
    out, added, skipped = image, 0, []
    for n, row in enumerate(_rows(text), start=2):
        tgid = parse_tgid(row.get("ID", ""), stype, fmt)
        if isinstance(tgid, Err):
            skipped.append(f"Row {n}: {tgid.msg}")
            continue
        if tgid in existing:
            skipped.append(f"Row {n}: ID {row.get('ID', '').strip()} is already in this system.")
            continue
        made = new_talkgroup(out, system.head, row.get("Name", "").strip()[:16], tgid)
        if isinstance(made, Err):
            skipped.append(f"Row {n}: {made.msg}")
            continue
        candidate, slot = made
        thing = refresh(candidate, Thing(ObjKind.TALKGROUP, slot, (slot,), b""))
        stream = _apply(thing.stream, TALKGROUP_FIELDS, row)
        if not isinstance(stream, Err) and row.get("Type", "").strip().lower().startswith("p"):
            stream = edit_field(stream, by_key(TALKGROUP_FIELDS, "private"), True)
        if isinstance(stream, Err):
            skipped.append(f"Row {n}: {stream.msg}")
            continue
        out, added = update(candidate, thing, stream), added + 1
        existing.add(tgid)
    return Imported(out, added, tuple(skipped))
