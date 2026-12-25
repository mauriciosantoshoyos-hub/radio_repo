"""Channel lists as CHIRP-style CSV, for export, import and the clipboard.

The columns are CHIRP's, so a list can move between this app, CHIRP and
a spreadsheet. See spec: CSV.
"""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass, replace
from typing import Optional, Sequence

from . import layout
from .channel import (Channel, Duplex, Power, PttId, duplex_of, format_mhz,
                      offset_of, parse_mhz, tx_from)
from .result import Err, Result
from .tones import Ctcss, Dcs, NoTone, Tone

COLUMNS: tuple[str, ...] = (
    "Location", "Name", "Frequency", "Duplex", "Offset", "Tone", "rToneFreq",
    "cToneFreq", "DtcsCode", "DtcsPolarity", "RxDtcsCode", "CrossMode", "Mode",
    "TStep", "Skip", "Power", "Comment", "URCALL", "RPT1CALL", "RPT2CALL", "DVCODE",
)
_DUPLEX_CSV = {Duplex.SIMPLEX: "", Duplex.PLUS: "+", Duplex.MINUS: "-",
               Duplex.SPLIT: "split", Duplex.OFF: "off"}
_POWER_CSV = {Power.HIGH: "High", Power.MID: "Med", Power.LOW: "Low"}


@dataclass(frozen=True, slots=True)
class CsvRow:
    """One imported row.

    Attributes:
        slot: Where it goes, 0 to 127.
        channel: The channel.
    """

    slot: int
    channel: Channel


def _kind(tone: Tone) -> str:
    return "Tone" if isinstance(tone, Ctcss) else "DTCS" if isinstance(tone, Dcs) else ""


def _tone_columns(ch: Channel) -> dict[str, str]:
    tx, rx = ch.tx_tone, ch.rx_tone
    cols = {"Tone": "", "rToneFreq": "88.5", "cToneFreq": "88.5", "DtcsCode": "023",
            "DtcsPolarity": "NN", "RxDtcsCode": "023", "CrossMode": "Tone->Tone"}
    pol_tx = "R" if isinstance(tx, Dcs) and tx.inverted else "N"
    pol_rx = "R" if isinstance(rx, Dcs) and rx.inverted else "N"
    cols["DtcsPolarity"] = pol_tx + pol_rx
    if isinstance(tx, Ctcss):
        cols["rToneFreq"] = f"{tx.tenths / 10:.1f}"
    if isinstance(rx, Ctcss):
        cols["cToneFreq"] = f"{rx.tenths / 10:.1f}"
    if isinstance(tx, Dcs):
        cols["DtcsCode"] = f"{tx.code:03d}"
    if isinstance(rx, Dcs):
        cols["RxDtcsCode"] = f"{rx.code:03d}"
    if isinstance(tx, NoTone) and isinstance(rx, NoTone):
        return cols
    if isinstance(tx, Ctcss) and isinstance(rx, NoTone):
        cols["Tone"] = "Tone"
    elif isinstance(tx, Ctcss) and isinstance(rx, Ctcss) and tx == rx:
        cols["Tone"] = "TSQL"
    elif isinstance(tx, Dcs) and isinstance(rx, Dcs) and tx.code == rx.code:
        cols["Tone"] = "DTCS"
    else:
        cols["Tone"] = "Cross"
        cols["CrossMode"] = f"{_kind(tx)}->{_kind(rx)}"
    return cols


def channel_row(slot: int, ch: Channel) -> dict[str, str]:
    """Return the CSV columns for one channel.

    Args:
        slot: The slot number, written as Location.
        ch: The channel.
    """
    duplex = duplex_of(ch)
    offset = (ch.tx_hz or 0) if duplex is Duplex.SPLIT else offset_of(ch)
    row = {c: "" for c in COLUMNS}
    row.update({
        "Location": str(slot), "Name": ch.name, "Frequency": format_mhz(ch.rx_hz, 6),
        "Duplex": _DUPLEX_CSV[duplex], "Offset": format_mhz(offset, 6),
        "Mode": "FM" if ch.wide else "NFM", "TStep": "5.00",
        "Skip": "" if ch.scan else "S", "Power": _POWER_CSV[ch.power],
    })
    row.update(_tone_columns(ch))
    return row


def export_csv(rows: Sequence[tuple[int, Channel]]) -> str:
    """Return CSV text for channels.

    Args:
        rows: (slot, channel) pairs in the order to write.
    """
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=COLUMNS, lineterminator="\n")
    writer.writeheader()
    for slot, ch in rows:
        writer.writerow(channel_row(slot, ch))
    return out.getvalue()


def _parse_tone_hz(text: str) -> Result[Tone]:
    try:
        return Ctcss(round(float(text or "88.5") * 10))
    except ValueError:
        return Err("bad_csv", f"'{text}' is not a tone.")


def _parse_dcs(code: str, polarity: str) -> Result[Tone]:
    digits = (code or "023").strip()
    if not digits.isdigit():
        return Err("bad_csv", f"'{code}' is not a DCS code.")
    return Dcs(int(digits), polarity.upper() in ("R", "I"))


def _tones(row: dict[str, str]) -> Result[tuple[Tone, Tone]]:
    mode = row.get("Tone", "").strip()
    pol = (row.get("DtcsPolarity", "") or "NN").ljust(2, "N")
    rtone = _parse_tone_hz(row.get("rToneFreq", ""))
    ctone = _parse_tone_hz(row.get("cToneFreq", ""))
    dtcs = _parse_dcs(row.get("DtcsCode", ""), pol[0])
    rx_dtcs = _parse_dcs(row.get("RxDtcsCode", "") or row.get("DtcsCode", ""), pol[1])
    for part in (rtone, ctone, dtcs, rx_dtcs):
        if isinstance(part, Err):
            return part
    assert not isinstance(rtone, Err) and not isinstance(ctone, Err)
    assert not isinstance(dtcs, Err) and not isinstance(rx_dtcs, Err)
    if mode == "":
        return NoTone(), NoTone()
    if mode == "Tone":
        return rtone, NoTone()
    if mode == "TSQL":
        return ctone, ctone
    if mode == "DTCS":
        rx_inverted = isinstance(rx_dtcs, Dcs) and rx_dtcs.inverted
        rx_same = Dcs(dtcs.code, rx_inverted) if isinstance(dtcs, Dcs) else dtcs
        return dtcs, rx_same
    if mode == "Cross":
        tx_kind, _, rx_kind = row.get("CrossMode", "Tone->Tone").partition("->")
        pick_tx = {"Tone": rtone, "DTCS": dtcs}.get(tx_kind, NoTone())
        pick_rx = {"Tone": ctone, "DTCS": rx_dtcs}.get(rx_kind, NoTone())
        return pick_tx, pick_rx
    return Err("bad_csv", f"Tone mode '{mode}' isn't one CHIRP uses.")


def parse_row(row: dict[str, str]) -> Result[CsvRow]:
    """Turn one CSV row into a slot and a Channel.

    Args:
        row: Column name to text, as `csv.DictReader` gives it.

    Returns:
        The row, or an Err naming the problem.
    """
    location = (row.get("Location") or "").strip()
    if not location.isdigit() or not 0 <= int(location) < layout.CHANNEL_COUNT:
        return Err("bad_csv", f"Location '{location}' isn't 0 to 127.")
    rx = parse_mhz(row.get("Frequency", ""))
    if isinstance(rx, Err):
        return rx
    duplex_text = (row.get("Duplex") or "").strip()
    duplex = {v: k for k, v in _DUPLEX_CSV.items()}.get(duplex_text)
    if duplex is None:
        return Err("bad_csv", f"Duplex '{duplex_text}' isn't one CHIRP uses.")
    amount = parse_mhz(row.get("Offset") or "0")
    if isinstance(amount, Err):
        return amount
    tones = _tones(row)
    if isinstance(tones, Err):
        return tones
    power_text = (row.get("Power") or "High").strip().lower()
    power = Power.LOW if power_text.startswith(("low", "0.5")) else (
        Power.MID if power_text.startswith(("med", "mid", "1.0", "1w")) else Power.HIGH)
    ch = Channel(
        rx_hz=rx, tx_hz=tx_from(rx, duplex, amount), name=(row.get("Name") or "")[:7],
        tx_tone=tones[0], rx_tone=tones[1], power=power,
        wide=(row.get("Mode") or "FM").strip() != "NFM",
        scan=(row.get("Skip") or "").strip() != "S", ptt_id=PttId.OFF,
    )
    return CsvRow(int(location), ch)


@dataclass(frozen=True, slots=True)
class CsvImport:
    """What an import found.

    Attributes:
        rows: Rows that could be read.
        problems: One line per row that couldn't, with its line number.
    """

    rows: tuple[CsvRow, ...]
    problems: tuple[str, ...]


def import_csv(text: str) -> Result[CsvImport]:
    """Read CSV text into rows.

    Args:
        text: The whole CSV file or clipboard text.

    Returns:
        The rows and per-row problems, or an Err when it isn't a channel CSV.
    """
    reader = csv.DictReader(io.StringIO(text.lstrip("\ufeff")))
    if not reader.fieldnames or "Frequency" not in reader.fieldnames or "Location" not in reader.fieldnames:
        return Err("not_csv", "This isn't a CHIRP-style channel CSV (no Location and Frequency columns).")
    rows: list[CsvRow] = []
    problems: list[str] = []
    for line, raw in enumerate(reader, start=2):
        parsed = parse_row({k: (v or "") for k, v in raw.items() if k is not None})
        if isinstance(parsed, Err):
            problems.append(f"Line {line}: {parsed.detail}")
        else:
            rows.append(parsed)
    return CsvImport(tuple(rows), tuple(problems))


def keep_extras(new: Channel, old: Optional[Channel]) -> Channel:
    """Return ``new`` with the settings CSV can't carry taken from ``old``.

    Args:
        new: The imported channel.
        old: What the slot held before, if it was a Channel.
    """
    if old is None:
        return new
    return replace(new, bcl=old.bcl, ptt_id=old.ptt_id, scode=old.scode)
