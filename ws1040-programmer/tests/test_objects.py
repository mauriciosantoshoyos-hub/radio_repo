"""Object table, allocation and record codecs, against the documented editor behavior."""

from __future__ import annotations

from ws1040.core import objects as o
from ws1040.core.csvio import export_channels, export_talkgroups, import_channels, import_talkgroups
from ws1040.core.defaults import factory_image
from ws1040.core.fields import by_key, read_field
from ws1040.core.image import put
from ws1040.core.result import Err, Result


def _added(result: Result[o.Added]) -> o.Added:
    assert not isinstance(result, Err), result
    return result


def test_new_channel_bytes_and_slot() -> None:
    img, slot = _added(o.new_channel(factory_image(), "Fire", 247_088))
    assert slot == 0 and o.entry(img, 0) == 0x0FFF
    rec = o.record(img, 0)
    assert rec[:4] == b"\x00\x01\x00\x00" and rec[4:20] == b"Fire".ljust(16)
    assert (rec[0x15], rec[0x17], rec[0x1D]) == (0x42, 0x14, 0x83)
    assert rec[0x1A:0x1D] == (247_088).to_bytes(3, "little")
    img2, slot2 = _added(o.new_channel(img, "EMS", 247_100))
    assert slot2 == 1


def test_deleted_slot_is_reused_and_zeroed() -> None:
    img, _ = _added(o.new_channel(factory_image(), "A", 247_088))
    img, _ = _added(o.new_channel(img, "B", 247_088))
    first = o.find(img, 0)
    assert first is not None
    img = o.delete(img, first)
    assert o.entry(img, 0) == 0xFFFF and o.record(img, 0) == bytes(32)
    img, slot = _added(o.new_channel(img, "C", 247_088))
    assert slot == 0


def test_new_motorola_system_chain() -> None:
    img, head = _added(o.new_system(factory_image(), 0, "County"))
    assert head == 1851
    sysx = o.find(img, head)
    assert sysx is not None and sysx.chain == tuple(range(1851, 1841, -1))
    assert o.entry(img, 1851) == 0x2800 | 1850
    assert o.entry(img, 1842) == 0x27FF
    assert sysx.stream[0x74:0x77] == b"\xc0\x5f\x4b" and len(sysx.stream) == 320


def test_new_edacs_system_is_four_slots() -> None:
    img, head = _added(o.new_system(factory_image(), 4, "State"))
    sysx = o.find(img, head)
    assert sysx is not None and sysx.chain == (1851, 1850, 1849, 1848)
    assert sysx.stream[1] == 4 and sysx.stream[0x74:0x77] == b"\xc0\x00\x00"


def test_lcn_straddles_records() -> None:
    img, head = _added(o.new_system(factory_image(), 0, "County"))
    sysx = o.find(img, head)
    assert sysx is not None
    lcn5 = by_key(o.LCN_FIELDS, "lcn5")  # R[0x1F..0x21] crosses into the second slot
    stream = o.edit_field(sysx.stream, lcn5, 1_361_620)
    assert isinstance(stream, bytes)
    img = o.update(img, sysx, stream)
    again = o.find(img, head)
    assert again is not None and read_field(again.stream, lcn5) == 1_361_620
    assert o.record(img, 1850)[0] == (1_361_620 >> 8) & 0xFF


def test_talkgroups_and_system_delete() -> None:
    img, head = _added(o.new_system(factory_image(), 0, "County"))
    img, tg = _added(o.new_talkgroup(img, head, "Dispatch", 1234))
    rec = o.record(img, tg)
    assert rec[:4] == b"\x01\x01\x00\x00" and rec[0x1A:0x1C] == (head).to_bytes(2, "little")
    assert rec[0x1C:0x1E] == b"\xd2\x04" and o.entry(img, tg) == 0x1FFF
    sysx = o.find(img, head)
    assert sysx is not None
    cleared = o.delete(img, sysx)
    assert all(o.entry(cleared, s) == 0xFFFF for s in range(1852))


def test_duplicate_zeroes_hits() -> None:
    img, slot = _added(o.new_channel(factory_image(), "A", 247_088))
    ch = o.find(img, slot)
    assert ch is not None
    img = o.update(img, ch, put(ch.stream, 0x18, b"\x10\x00"))
    ch = o.find(img, slot)
    assert ch is not None
    img, copy = _added(o.duplicate(img, ch))
    assert o.record(img, copy)[0x18:0x1A] == b"\x00\x00"
    assert o.record(img, copy)[:0x18] == ch.stream[:0x18]


def test_type_change_across_families() -> None:
    img, head = _added(o.new_system(factory_image(), 0, "County"))
    sysx = o.find(img, head)
    assert sysx is not None
    out = o.change_system_type(img, sysx, 4)
    assert isinstance(out, bytes)
    edacs = o.find(out, head)
    assert edacs is not None and edacs.chain == (1851, 0, 1, 2)
    assert edacs.stream[1] & 7 == 4 and edacs.stream[0x75:0x77] == b"\x00\x00"
    assert o.used_slots(out) == 4
    back = o.change_system_type(out, edacs, 3)
    assert isinstance(back, bytes)
    p25 = o.find(back, head)
    assert p25 is not None and len(p25.chain) == 10 and p25.stream[0x75:0x77] == b"\x5f\x4b"


def test_searches() -> None:
    img, head = _added(o.new_search(factory_image(), o.ObjKind.SEARCH))
    s = o.find(img, head)
    assert s is not None and s.chain == (0, 1)
    assert o.entry(img, 0) == 0x3801 and o.entry(img, 1) == 0x37FF
    low = by_key(o.LIMIT_FIELDS, "low")
    stream = o.edit_field(s.stream, low, 240_000)
    assert isinstance(stream, bytes) and stream[0x21:0x24] == stream[0x1B:0x1E]
    img, sw = _added(o.new_search(img, o.ObjKind.SWEEPER))
    sweeper = o.find(img, sw)
    assert sweeper is not None and sweeper.stream[0x1B:0x1E] == b"\xff\x03\x1f"
    img, svc = _added(o.new_search(img, o.ObjKind.SEARCH, service=3))
    service = o.find(img, svc)
    assert service is not None and len(o.fields_for(service)) > 40  # 40 CB channel boxes


def test_scan_lists_bits() -> None:
    stream = bytes(32)
    out = o.with_scan_lists(stream, frozenset({1, 9, 16, 20, 21, 22}))
    assert out[1:4] == bytes((0x01, 0x81, 0x38))
    assert o.scan_lists(out) == frozenset({1, 9, 16, 20, 21, 22})
    assert o.lists_text(o.scan_lists(out)) == "1 9 16 20 F S"


def test_tgid_formats() -> None:
    assert o.format_tgid(1234, 4, 2) == "09-102"
    assert o.format_tgid(1234, 6, 2) == "0-04-210"
    assert o.format_tgid(0xFFFF, 6, 2) == "7-31-255"
    assert o.format_tgid(1234, 0, 1) == "04D2"
    for raw in (0, 1, 1234, 0x3FFF, 0xFFFF):
        for stype in (0, 4, 6):
            for fmt in (0, 1, 2):
                assert o.parse_tgid(o.format_tgid(raw, stype, fmt), stype, fmt) == raw


def test_wildcard_and_squelch() -> None:
    rec = o.with_wildcard(bytes(32), True)
    assert o.is_wildcard(rec)
    assert not o.is_wildcard(o.with_wildcard(rec, False, 65535))
    assert o.parse_squelch(1, "100") == 13 and o.squelch_text(1, 24) == "146.2"
    assert o.parse_squelch(2, "23") == 6 and o.squelch_text(2, 6) == "023"
    assert o.parse_squelch(3, "293") == 0x293
    assert isinstance(o.parse_squelch(1, "99.9"), Err)


def test_problems() -> None:
    img, _ = _added(o.new_system(factory_image(), 0, "Empty"))
    assert any("no talkgroups" in p for p in o.problems(img))


def test_hit_counts_ignored_on_verify() -> None:
    img, slot = _added(o.new_channel(factory_image(), "A", 247_088))
    ch = o.find(img, slot)
    assert ch is not None
    later = o.update(img, ch, put(ch.stream, 0x18, b"\x05\x00"))
    assert o.real_differences(img, later) == ()
    renamed = o.update(img, ch, put(ch.stream, 4, b"B"))
    assert o.real_differences(img, renamed) == (0x1800 + 4,)


def test_channel_csv_round_trip() -> None:
    text = (
        "Name,Frequency,Mode,Squelch,Tone/code,Scan lists,Priority,Delay time,LED color\r\n"
        "Fire,154.430,NFM,CTCSS,100.0,1 2 F,Yes,2.5,Red\r\n"
        "Bad,999.99999,FM,None,,,No,,\r\n"
        "P25,851.0125,Auto,P25 NAC,293,3,No,,\r\n"
    )
    result = import_channels(factory_image(), text)
    assert result.added == 2 and len(result.skipped) == 1 and "Row 3" in result.skipped[0]
    out = export_channels(result.image)
    assert "Fire,154.4300,NFM,CTCSS,100.0,1 2 F,Yes,No,Yes,2.5" in out
    assert "P25 NAC,293,3" in out
    again = import_channels(factory_image(), out)
    assert again.added == 2 and export_channels(again.image) == out


def test_talkgroup_csv() -> None:
    img, head = _added(o.new_system(factory_image(), 4, "State"))
    sysx = o.find(img, head)
    assert sysx is not None
    text = "Name,ID,Type\r\nOps,09-102,Group\r\nDup,09-102,Group\r\nUnit 5,00-005,Private\r\n"
    result = import_talkgroups(img, sysx, text, 2)
    assert result.added == 2 and "already" in result.skipped[0]
    sysx = o.find(result.image, head)
    assert sysx is not None
    out = export_talkgroups(result.image, sysx, 2)
    assert '"Ops' in out or "Ops" in out
    assert "09-102" in out and "Private" in out
