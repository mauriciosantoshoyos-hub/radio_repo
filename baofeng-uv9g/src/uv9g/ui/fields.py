"""Pure conversions between what the UI shows and the app's values.

Nothing here touches Tk, so it is tested directly. See spec: Channel
Editor, Settings.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Optional, Sequence

from .. import bandplan
from ..channel import (BadSlot, Channel, Duplex, DUPLEX_LABELS, POWER_LABELS, POWER_SHORT,
                       PTT_ID_LABELS, Power, PttId, Slot, check_channel, duplex_of,
                       format_mhz, offset_of, parse_mhz, tx_from)
from ..result import Err, Result
from ..settings import (BandLimit, Choice, Digits, DtmfCode, FmPreset, Number, Spec,
                        Switch, Text, Value, check_value)
from ..tones import CTCSS_TONES, DCS_CODES, Ctcss, Dcs, NoTone, Tone, tone_label
from ..validate import Issue, Severity

TONE_KINDS = ("None", "CTCSS", "DCS")
CTCSS_CHOICES = tuple(f"{t:.1f}" for t in CTCSS_TONES)
DCS_CHOICES = tuple(f"{c:03d}" for c in DCS_CODES)
DUPLEX_CHOICES = tuple(DUPLEX_LABELS[d] for d in Duplex)
POWER_CHOICES = tuple(POWER_LABELS[p] for p in Power)
PTT_CHOICES = tuple(PTT_ID_LABELS[p] for p in PttId)
SCODE_CHOICES = tuple(str(n) for n in range(1, 16))

COLUMNS: tuple[tuple[str, str, int], ...] = (
    ("slot", "Ch", 4), ("name", "Name", 8), ("rx", "RX MHz", 9), ("duplex", "Duplex", 8),
    ("tx", "Offset / TX", 9), ("txtone", "TX tone", 7), ("rxtone", "RX tone", 7),
    ("power", "Power", 6), ("bw", "Width", 6), ("scan", "Scan", 5), ("bcl", "BCL", 4),
    ("service", "Service", 9), ("check", "Checks", 18),
)


@dataclass(frozen=True, slots=True)
class ToneForm:
    """A tone as the editor shows it.

    Attributes:
        kind: ``None``, ``CTCSS`` or ``DCS``.
        value: The tone in Hz or the DCS code, as text.
        inverted: DCS polarity is inverted.
    """

    kind: str = "None"
    value: str = ""
    inverted: bool = False


@dataclass(frozen=True, slots=True)
class ChannelForm:
    """Everything in the Channel Editor, as typed.

    Attributes:
        name: Name text.
        rx: RX frequency in MHz.
        duplex: One of `DUPLEX_CHOICES`.
        amount: Offset in MHz, or TX frequency in MHz for Split.
        tx_tone: TX tone fields.
        rx_tone: RX tone fields.
        power: One of `POWER_CHOICES`.
        wide: Wide bandwidth.
        scan: In the scan list.
        bcl: Busy Channel Lockout.
        ptt_id: One of `PTT_CHOICES`.
        scode: One of `SCODE_CHOICES`.
    """

    name: str = ""
    rx: str = ""
    duplex: str = DUPLEX_LABELS[Duplex.SIMPLEX]
    amount: str = ""
    tx_tone: ToneForm = ToneForm()
    rx_tone: ToneForm = ToneForm()
    power: str = POWER_LABELS[Power.HIGH]
    wide: bool = True
    scan: bool = True
    bcl: bool = False
    ptt_id: str = PTT_ID_LABELS[PttId.OFF]
    scode: str = "1"


def tone_form(tone: Tone) -> ToneForm:
    """Return the editor fields for a Tone.

    Args:
        tone: The Tone.
    """
    if isinstance(tone, Ctcss):
        return ToneForm("CTCSS", f"{tone.tenths / 10:.1f}")
    if isinstance(tone, Dcs):
        return ToneForm("DCS", f"{tone.code:03d}", tone.inverted)
    return ToneForm()


def form_from_channel(ch: Channel) -> ChannelForm:
    """Return the editor fields for a Channel.

    Args:
        ch: The channel.
    """
    duplex = duplex_of(ch)
    amount = ""
    if duplex in (Duplex.PLUS, Duplex.MINUS):
        amount = format_mhz(offset_of(ch), 4)
    elif duplex is Duplex.SPLIT and ch.tx_hz is not None:
        amount = format_mhz(ch.tx_hz)
    return ChannelForm(
        name=ch.name, rx=format_mhz(ch.rx_hz), duplex=DUPLEX_LABELS[duplex], amount=amount,
        tx_tone=tone_form(ch.tx_tone), rx_tone=tone_form(ch.rx_tone),
        power=POWER_LABELS[ch.power], wide=ch.wide, scan=ch.scan, bcl=ch.bcl,
        ptt_id=PTT_ID_LABELS[ch.ptt_id], scode=str(ch.scode + 1),
    )


def parse_tone_form(form: ToneForm, label: str) -> Result[Tone]:
    """Turn tone fields into a Tone.

    Args:
        form: The fields.
        label: ``TX`` or ``RX``, for error text.
    """
    if form.kind == "CTCSS":
        try:
            tenths = round(float(form.value) * 10)
        except ValueError:
            return Err("bad_tone", f"{label} tone: pick a CTCSS tone.")
        if not 600 <= tenths <= 3000:
            return Err("bad_tone", f"{label} tone must be 60.0 to 300.0 Hz.")
        return Ctcss(tenths)
    if form.kind == "DCS":
        digits = form.value.strip().lstrip("Dd")
        if not digits.isdigit() or int(digits) not in DCS_CODES:
            return Err("bad_tone", f"{label} tone: pick a DCS code from the list.")
        return Dcs(int(digits), form.inverted)
    return NoTone()


def _pick(label: str, choices: Sequence[str]) -> int:
    return choices.index(label) if label in choices else 0


def channel_from_form(form: ChannelForm) -> Result[Channel]:
    """Turn the editor fields into a Channel, checking hard limits.

    Args:
        form: The fields as typed.

    Returns:
        The Channel, or an Err with a sentence for the user.
    """
    rx = parse_mhz(form.rx)
    if isinstance(rx, Err):
        return Err(rx.kind, f"RX frequency: {rx.detail}")
    duplex = list(Duplex)[_pick(form.duplex, DUPLEX_CHOICES)]
    amount = 0
    if duplex in (Duplex.PLUS, Duplex.MINUS, Duplex.SPLIT):
        parsed = parse_mhz(form.amount)
        if isinstance(parsed, Err):
            what = "TX frequency" if duplex is Duplex.SPLIT else "Offset"
            return Err(parsed.kind, f"{what}: {parsed.detail}")
        amount = parsed
    tx_tone = parse_tone_form(form.tx_tone, "TX")
    if isinstance(tx_tone, Err):
        return tx_tone
    rx_tone = parse_tone_form(form.rx_tone, "RX")
    if isinstance(rx_tone, Err):
        return rx_tone
    ch = Channel(
        rx_hz=rx, tx_hz=tx_from(rx, duplex, amount), name=form.name.rstrip(),
        tx_tone=tx_tone, rx_tone=rx_tone,
        power=list(Power)[_pick(form.power, POWER_CHOICES)], wide=form.wide,
        scan=form.scan, bcl=form.bcl, ptt_id=list(PttId)[_pick(form.ptt_id, PTT_CHOICES)],
        scode=_pick(form.scode, SCODE_CHOICES),
    )
    return check_channel(ch)


def new_channel_form(near: Optional[Channel]) -> ChannelForm:
    """Return editor fields for a new channel.

    Args:
        near: A channel next to the empty slot, copied for its frequency
            area; None starts on GMRS channel 1.
    """
    if near is None:
        return form_from_channel(bandplan.gmrs_channel(1))
    return ChannelForm(rx=format_mhz(near.rx_hz), power=POWER_LABELS[near.power], wide=near.wide)


def slot_values(index: int, slot: Slot, issues: Sequence[Issue]) -> tuple[str, ...]:
    """Return the table cells for one slot, in `COLUMNS` order.

    Args:
        index: Slot number.
        slot: What it holds.
        issues: Checks for this slot.
    """
    check = issues[0].text if issues else ""
    if len(issues) > 1:
        check = f"{check} (+{len(issues) - 1})"
    if slot is None:
        return (str(index),) + ("",) * (len(COLUMNS) - 1)
    if isinstance(slot, BadSlot):
        return (str(index), "?", "unreadable") + ("",) * (len(COLUMNS) - 4) + (check,)
    duplex = duplex_of(slot)
    if duplex in (Duplex.PLUS, Duplex.MINUS):
        tx = f"{'+' if duplex is Duplex.PLUS else '−'}{format_mhz(offset_of(slot), 4)}"
    elif duplex is Duplex.SPLIT and slot.tx_hz is not None:
        tx = format_mhz(slot.tx_hz, 4)
    else:
        tx = ""
    return (
        str(index), slot.name, format_mhz(slot.rx_hz, 4),
        DUPLEX_LABELS[duplex], tx, tone_label(slot.tx_tone), tone_label(slot.rx_tone),
        POWER_SHORT[slot.power], "Wide" if slot.wide else "Narrow",
        "✓" if slot.scan else "", "✓" if slot.bcl else "",
        bandplan.service_of(slot.rx_hz), check,
    )


def slot_tag(slot: Slot, issues: Sequence[Issue]) -> str:
    """Return the row style for a slot: ``empty``, ``error``, ``warning`` or ``ok``.

    Args:
        slot: What it holds.
        issues: Checks for this slot.
    """
    if slot is None:
        return "empty"
    severities = {i.severity for i in issues}
    if isinstance(slot, BadSlot) or Severity.ERROR in severities:
        return "error"
    return "warning" if Severity.WARNING in severities else "ok"


def matches(index: int, slot: Slot, query: str) -> bool:
    """Return True when a slot fits the search text.

    Matches the slot number, name, frequency or service.

    Args:
        index: Slot number.
        slot: What it holds.
        query: The search text; empty matches all.
    """
    q = query.strip().lower()
    if not q:
        return True
    if q == str(index):
        return True
    if not isinstance(slot, Channel):
        return False
    hay = f"{slot.name} {format_mhz(slot.rx_hz)} {bandplan.service_of(slot.rx_hz)}".lower()
    return q in hay


def setting_text(spec: Spec, value: Value) -> str:
    """Return a setting's value as shown in its field.

    Args:
        spec: Which setting.
        value: The value from `read_setting`.
    """
    if isinstance(spec, Choice) and isinstance(value, int):
        return spec.choices[value]
    if isinstance(spec, Number) and isinstance(value, int):
        return str(value + spec.display_offset)
    if isinstance(spec, Digits) and isinstance(value, int):
        return format_mhz(value, 4 if spec.length == 8 else 3)
    if isinstance(spec, FmPreset) and isinstance(value, int):
        return f"{value / 10:.1f}"
    return str(value)


def setting_from_text(spec: Spec, text: str) -> Result[Value]:
    """Parse a setting's field back into a value and check it.

    Args:
        spec: Which setting.
        text: The field's text (for a Switch, ``1`` or ``0``).
    """
    raw: Value
    if isinstance(spec, Choice):
        if text not in spec.choices:
            return Err("bad_value", f"{spec.label}: pick one of the listed values.")
        raw = spec.choices.index(text)
    elif isinstance(spec, Switch):
        raw = text in ("1", "True", "true")
    elif isinstance(spec, (Number, BandLimit)):
        if not text.strip().lstrip("-").isdigit():
            return Err("bad_value", f"{spec.label}: type a whole number.")
        offset = spec.display_offset if isinstance(spec, Number) else 0
        raw = int(text) - offset
    elif isinstance(spec, Digits):
        hz = parse_mhz(text)
        if isinstance(hz, Err):
            return Err(hz.kind, f"{spec.label}: {hz.detail}")
        raw = hz
    elif isinstance(spec, FmPreset):
        try:
            raw = round(float(text) * 10)
        except ValueError:
            return Err("bad_value", f"{spec.label}: type a number like 101.5.")
    elif isinstance(spec, (Text, DtmfCode)):
        raw = text.upper() if isinstance(spec, DtmfCode) else text
    else:
        raise AssertionError(spec)
    return check_value(spec, raw)


_ADVICE: dict[str, str] = {
    "no_port": "Plug in the programming cable, then press Refresh next to the port list.",
    "permission_denied": (
        "Your user can't open serial ports. On Guix System, add \"dialout\" to your user's "
        "supplementary-groups, run guix system reconfigure, then log out and back in."),
    "port_busy": "Another program (CHIRP, for example) has the port open. Close it and try again.",
    "port_error": "Unplug the cable, plug it back in, press Refresh and try again.",
    "unplugged": ("If this happened during a write, write again before using the radio; "
                  "the backup made before the write is in the Backups tab."),
    "no_response": (
        "Check that the radio is on, the cable's screw-on plug is tight, the volume is up and "
        "the right port is chosen. Then turn the radio off and on and try again."),
    "bad_reply": "Something answered, but not like a UV-9G. Check the port and the radio model.",
    "refused": "The radio stopped the clone. Turn it off and on and try again.",
    "cancelled": "Nothing was written to the radio.",
    "backup_failed": "Free some disk space or fix the backups folder, then try again.",
    "write_failed": (
        "Turn the radio off and on. Then open Backups and use Restore to radio on the newest "
        "before-write backup."),
    "cancelled_partial": (
        "Turn the radio off and on. Then open Backups and use Restore to radio on the newest "
        "before-write backup."),
    "verify_failed": "Read the radio again to see what it holds. The backup can be restored from Backups.",
    "aux_mismatch": "Use Open to load the backup and Write to radio instead; that keeps this radio's calibration.",
}


def advice(kind: str) -> str:
    """Return what the user can do about an error kind, or empty.

    Args:
        kind: The Err kind.
    """
    return _ADVICE.get(kind, "")


def bulk_change(ch: Channel, field: str, value: object) -> Channel:
    """Return a channel with one field changed by a bulk action.

    Args:
        ch: The channel.
        field: ``power`` (value is HIGH, MID or LOW), ``wide``, ``scan``,
            ``bcl`` (value is a bool) or ``tx`` (False turns transmit off).
        value: The new value.
    """
    if field == "power" and isinstance(value, str):
        return replace(ch, power=Power[value])
    if field == "wide" and isinstance(value, bool):
        return replace(ch, wide=value)
    if field == "scan" and isinstance(value, bool):
        return replace(ch, scan=value)
    if field == "bcl" and isinstance(value, bool):
        return replace(ch, bcl=value)
    if field == "tx" and value is False:
        return replace(ch, tx_hz=None)
    raise AssertionError(f"unknown bulk change {field}={value!r}")
