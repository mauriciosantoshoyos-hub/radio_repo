"""Tests for the Document, edit planning, CSV, Checks, merging and UI conversions."""

from __future__ import annotations

from dataclasses import replace

from uv9g import document as docs
from uv9g import edits, layout
from uv9g.bandplan import TemplateChoice, gmrs_channel, template_channels
from uv9g.channel import Channel, Power, decode_channels
from uv9g.csvio import export_csv, import_csv
from uv9g.document import Origin
from uv9g.image import Image, blank_image
from uv9g.merge import merge_for_write, owned_mask
from uv9g.result import Err
from uv9g.settings import SPECS, SPEC_BY_KEY, Text, read_setting
from uv9g.tones import Ctcss, Dcs, NoTone
from uv9g.ui import fields
from uv9g.ui.app import icon_rows
from uv9g.ui.backups_tab import describe
from uv9g.validate import Severity, check_all


def test_undo_redo(sample: Image) -> None:
    doc = docs.new_document(sample, Origin.RADIO)
    image = docs.set_slots(sample, [(1, None)])
    assert isinstance(image, Image)
    doc2 = docs.commit(doc, image, "Clear 1")
    assert doc2.dirty and docs.slot_at(doc2.image, 1) is None
    back = docs.undo(doc2)
    assert back.image == sample and not back.dirty
    again = docs.redo(back)
    assert again.image == image
    assert docs.commit(doc, sample, "nothing") is doc


def test_move_insert_delete_sort(sample: Image) -> None:
    slots = decode_channels(sample.memory)
    moved = docs.permute_slots(sample, docs.move_order([1, 2], -1) or ())
    after = decode_channels(moved.memory)
    assert after[0] == slots[1] and after[1] == slots[2] and after[2] is None
    assert docs.move_order([0], -1) is None
    inserted = decode_channels(docs.permute_slots(sample, docs.insert_order(1, 2)).memory)
    assert inserted[1] is None and inserted[2] is None and inserted[3] == slots[1]
    deleted = decode_channels(docs.permute_slots(sample, docs.delete_order([1])).memory)
    assert deleted[1] == slots[2] and deleted[127] is None
    order = docs.sort_order(slots, range(1, 30), docs.by_frequency)
    ranked = decode_channels(docs.permute_slots(sample, order).memory)
    freqs = [s.rx_hz for s in ranked[1:30] if isinstance(s, Channel)]
    assert freqs == sorted(freqs)


def test_changed_slots_and_settings(sample: Image) -> None:
    image = docs.set_slots(sample, [(3, gmrs_channel(3))])
    assert isinstance(image, Image)
    changed = docs.changed_slots(sample, image)
    assert changed in ((), (3,))
    other = docs.apply_setting(sample, SPEC_BY_KEY["squelch"], 5)
    assert isinstance(other, Image)
    assert [s.key for s in docs.changed_settings(sample, other, SPECS)] == ["squelch"]


def test_place_rows_keeps_gaps_and_counts() -> None:
    slots = decode_channels(blank_image().memory)
    text = export_csv([(10, gmrs_channel(1)), (12, gmrs_channel(2))])
    parsed = import_csv(text)
    assert not isinstance(parsed, Err)
    plan = edits.place_rows(slots, parsed.rows, 126)
    assert [i for i, _ in plan.changes] == [126] and plan.dropped == 1
    plan2 = edits.place_rows(slots, parsed.rows, None)
    assert [i for i, _ in plan2.changes] == [10, 12]


def test_template() -> None:
    chans = template_channels(TemplateChoice())
    assert len(chans) == 37
    assert chans[7].power is Power.LOW and not chans[7].wide
    assert chans[22].tx_hz == chans[22].rx_hz + 5_000_000
    assert chans[30].tx_hz is None


def test_csv_round_trip(sample: Image) -> None:
    rows = [(i, s) for i, s in enumerate(decode_channels(sample.memory)) if isinstance(s, Channel)]
    parsed = import_csv(export_csv(rows))
    assert not isinstance(parsed, Err) and not parsed.problems
    for (slot, ch), row in zip(rows, parsed.rows):
        assert row.slot == slot
        expected = replace(ch, bcl=False, ptt_id=row.channel.ptt_id, scode=0)
        assert row.channel == expected


def test_csv_cross_tones() -> None:
    ch = Channel(rx_hz=146_520_000, tx_hz=146_520_000, tx_tone=Ctcss(1000), rx_tone=Dcs(23, True))
    parsed = import_csv(export_csv([(5, ch)]))
    assert not isinstance(parsed, Err)
    assert parsed.rows[0].channel.tx_tone == Ctcss(1000)
    assert parsed.rows[0].channel.rx_tone == Dcs(23, True)
    assert isinstance(import_csv("a,b\n1,2\n"), Err)
    bad = import_csv("Location,Frequency\n300,146.52\n5,abc\n")
    assert not isinstance(bad, Err) and len(bad.problems) == 2


def test_checks(sample: Image) -> None:
    issues = check_all(decode_channels(sample.memory), sample.memory)
    warned = {i.slot for i in issues if i.severity is Severity.WARNING}
    assert warned == set(range(8, 15))
    ham = Channel(rx_hz=146_520_000, tx_hz=146_520_000)
    image = docs.set_slots(blank_image(), [(0, ham)])
    assert isinstance(image, Image)
    notes = check_all(decode_channels(image.memory), image.memory)
    assert [i.severity for i in notes] == [Severity.WARNING]


def test_merge_takes_only_owned_bits(sample: Image) -> None:
    mask = owned_mask()
    merged = merge_for_write(blank_image().memory, sample.memory, mask)
    assert merged[0x1F00:0x2000] != blank_image().memory[0x1F00:0x2000]
    assert merged[0x1F60:0x1F70] == sample.memory[0x1F60:0x1F70]
    assert merged[0x0000:0x0800] == blank_image().memory[0x0000:0x0800]
    assert mask[0x0E4A] == 0b10011011
    assert merge_for_write(sample.memory, sample.memory, mask) == sample.memory


def test_form_round_trip(sample: Image) -> None:
    for slot in decode_channels(sample.memory):
        if isinstance(slot, Channel):
            assert fields.channel_from_form(fields.form_from_channel(slot)) == slot


def test_form_errors() -> None:
    form = fields.form_from_channel(gmrs_channel(1))
    assert isinstance(fields.channel_from_form(replace(form, rx="abc")), Err)
    assert isinstance(fields.channel_from_form(replace(form, rx="300")), Err)
    plus = replace(form, duplex=fields.DUPLEX_CHOICES[1], amount="")
    assert isinstance(fields.channel_from_form(plus), Err)
    dcs = replace(form, tx_tone=fields.ToneForm("DCS", "999"))
    assert isinstance(fields.channel_from_form(dcs), Err)
    ok = replace(form, duplex=fields.DUPLEX_CHOICES[1], amount="5")
    ch = fields.channel_from_form(ok)
    assert isinstance(ch, Channel) and ch.tx_hz == ch.rx_hz + 5_000_000


def test_setting_text_round_trip(sample: Image) -> None:
    for spec in SPECS:
        value = read_setting(sample.memory, spec)
        if isinstance(value, Err) or (isinstance(spec, Text) and spec.read_only):
            continue
        text = "1" if value is True else "0" if value is False else fields.setting_text(spec, value)
        assert fields.setting_from_text(spec, text) == value, spec.key


def test_slot_values_and_search(sample: Image) -> None:
    slots = decode_channels(sample.memory)
    row = fields.slot_values(1, slots[1], ())
    assert row[1] == "GMRS1" and row[2] == "462.5625" and row[5] == "67.0"
    assert len(row) == len(fields.COLUMNS)
    assert fields.matches(1, slots[1], "gmrs1") and fields.matches(1, slots[1], "462.56")
    assert not fields.matches(1, slots[1], "zzz") and fields.matches(0, None, "0")
    assert fields.slot_tag(None, ()) == "empty"


def test_bulk_change() -> None:
    ch = gmrs_channel(1)
    assert fields.bulk_change(ch, "power", "LOW").power is Power.LOW
    assert fields.bulk_change(ch, "tx", False).tx_hz is None
    assert fields.bulk_change(ch, "wide", False).wide is False


def test_advice_and_describe() -> None:
    assert "dialout" in fields.advice("permission_denied")
    assert fields.advice("unknown_kind") == ""
    assert describe("2026-12-25T143005-uv9g-before-write.img") == ("2026-12-25 14:30:05", "Before a write")


def test_icon_rows() -> None:
    rows = icon_rows(16, "#111111", "#2222ff")
    assert len(rows) == 16 and "#2222ff" in "".join(rows)


def test_blank_image_is_valid() -> None:
    mem = blank_image().memory
    assert len(mem) == layout.MEMORY_SIZE
    assert all(s is None for s in decode_channels(mem))
    assert read_setting(mem, SPEC_BY_KEY["fm_preset"]) == 1000
    assert read_setting(mem, SPEC_BY_KEY["vfo_a.freq"]) == 146_520_000
    assert NoTone() == NoTone()
