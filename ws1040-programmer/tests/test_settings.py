"""General Configuration fields, lockouts, SAME and frequencies."""

from __future__ import annotations

import pytest

from ws1040.core import general, image
from ws1040.core.defaults import factory_image
from ws1040.core.fields import Field, Kind, by_key, read_all, read_field, write_field
from ws1040.core.freq import parse_mhz, units_to_mhz
from ws1040.core.result import Err


def test_defaults_read_back() -> None:
    img = factory_image()
    values = read_all(img, general.DISPLAY + general.WELCOME + general.SIGNAL_BARS + general.BATTERY)
    assert values["contrast"] == 16
    assert str(values["welcome3"]).strip() == "Whistler Group"
    assert [values[f"bar{n}"] for n in range(1, 6)] == [190, 230, 260, 290, 320]
    assert values["battery_type"] == 1
    assert read_field(img, by_key(general.ADVANCED, "mot_pattern")) == 0x2B2B
    assert read_field(img, by_key(general.SCANNING, "hit_counts")) is True


def test_flag_and_bits_keep_neighbours() -> None:
    buf = bytes((0b1010_0101,))
    flag = Field("f", "F", 0, Kind.FLAG, mask=0x02)
    bits = Field("b", "B", 0, Kind.BITS, mask=0x70, choices=tuple("abcdefgh"))
    out = write_field(buf, flag, True)
    assert out == bytes((0b1010_0111,))
    assert isinstance(out, bytes)
    out2 = write_field(out, bits, 5)
    assert out2 == bytes((0b1101_0111,))
    assert read_field(bytes((0b1101_0111,)), bits) == 5


def test_inverted_flag() -> None:
    field = by_key(general.SCANNING, "hit_counts")
    img = factory_image()
    off = write_field(img, field, False)
    assert isinstance(off, bytes) and off[0x06D5] & 0x02


def test_range_and_text_errors() -> None:
    img = factory_image()
    contrast = by_key(general.DISPLAY, "contrast")
    out = write_field(img, contrast, 40)
    assert isinstance(out, Err) and out.kind == "out_of_range"
    line = general.WELCOME[0]
    assert isinstance(write_field(img, line, "x" * 17), Err)
    assert isinstance(write_field(img, line, "café"), Err)
    ok = write_field(img, line, "Hello")
    assert isinstance(ok, bytes) and ok[0x0A:0x1A] == b"Hello".ljust(16)


def test_checksum_after_settings_edit() -> None:
    img = factory_image()
    out = write_field(img, by_key(general.DISPLAY, "contrast"), 20)
    assert isinstance(out, bytes)
    assert not image.checksum_ok(out)
    assert image.checksum_ok(image.with_checksum(out))


def test_lockouts_packed_ascending() -> None:
    img = factory_image()
    a = parse_mhz("150.000")
    b = parse_mhz("462.5625")
    assert isinstance(a, int) and isinstance(b, int)
    out = general.set_lockouts(img, (b, a, a))
    assert isinstance(out, bytes)
    assert out[0x029B:0x029E] == bytes.fromhex("80 A9 03")
    assert general.lockouts(out) == (a, b)
    too_many = general.set_lockouts(img, tuple(range(1, 252)))
    assert isinstance(too_many, Err)


@pytest.mark.parametrize(
    ("text", "units"),
    [("851.0125", 1_361_620), ("150.000", 240_000), ("25", 40_000), ("1300.0", 2_080_000)],
)
def test_parse_mhz(text: str, units: int) -> None:
    assert parse_mhz(text) == units


@pytest.mark.parametrize(("text", "kind"), [("abc", "bad_number"), ("154.4301", "off_step"),
                                            ("20.0", "out_of_range"), ("880.0", "blocked")])
def test_parse_mhz_errors(text: str, kind: str) -> None:
    out = parse_mhz(text)
    assert isinstance(out, Err) and out.kind == kind


def test_units_to_mhz() -> None:
    assert units_to_mhz(1_361_620) == "851.0125"
    assert units_to_mhz(247_088) == "154.4300"
    assert units_to_mhz(0) == ""


def test_same_entry() -> None:
    img = factory_image()
    fields = general.same_fields(1)
    values = read_all(img, fields)
    assert values["same1_loc"] == "******" and values["same1_event"] == "***"
    out = write_field(img, by_key(fields, "same1_alert"), 5)
    assert isinstance(out, bytes) and out[0x05A5 + 29 + 0x1C] == 0x0A  # Siren 4 = 0x0A as documented
    assert isinstance(general.check_same_location("12*45"), Err)
    assert general.check_same_location("012011") == "012011"


def test_led_presets() -> None:
    img = factory_image()
    assert general.led_presets(img)[1] == (255, 0, 0)
    out = general.set_led_preset(img, 3, (40, 220, 200))
    assert general.led_presets(out)[3] == (40, 220, 200)
