"""Tests for codecs, channels, settings and Image Files."""

from __future__ import annotations

from dataclasses import replace

from hypothesis import given, settings as hsettings, strategies as st

from uv9g import layout
from uv9g.channel import (BadSlot, Channel, Duplex, Power, PttId, decode_channels,
                          decode_slot, duplex_of, encode_slot, format_mhz, offset_of,
                          parse_mhz, tx_from)
from uv9g.codec import bbcd_decode, bbcd_encode, lbcd_decode, lbcd_encode
from uv9g.image import Image, blank_image, image_file_bytes, parse_image_file
from uv9g.result import Err
from uv9g.settings import SPECS, SPEC_BY_KEY, Text, read_setting, write_setting
from uv9g.tones import (DCS_CODES, Ctcss, Dcs, NoTone, decode_tone, encode_tone,
                        parse_tone_label, tone_label)


def test_bcd_round_trip() -> None:
    assert lbcd_decode(bytes.fromhex("50622546")) == 46256250
    assert lbcd_encode(46256250, 4) == bytes.fromhex("50622546")
    assert bbcd_decode(b"\x01\x36") == 136
    assert bbcd_encode(520, 2) == b"\x05\x20"
    assert isinstance(lbcd_decode(b"\xfa"), Err)


def test_sample_channels_decode(sample: Image) -> None:
    slots = decode_channels(sample.memory)
    assert slots[0] is None
    ch1 = slots[1]
    assert isinstance(ch1, Channel)
    assert ch1.name == "GMRS1" and ch1.rx_hz == 462_562_500 and ch1.tx_hz == 462_562_500
    assert ch1.tx_tone == Ctcss(670) and ch1.rx_tone == Ctcss(670)
    assert ch1.wide and ch1.scan and ch1.power is Power.HIGH
    ch8 = slots[8]
    assert isinstance(ch8, Channel)
    assert ch8.rx_hz == 467_562_500 and not ch8.wide and ch8.power is Power.MID
    assert ch8.tx_tone == Dcs(23, False)


def test_every_sample_slot_re_encodes_to_the_same_bytes(sample: Image) -> None:
    memory = sample.memory
    for i, slot in enumerate(decode_channels(memory)):
        if isinstance(slot, BadSlot):
            continue
        again = encode_slot(memory, i, slot)
        assert not isinstance(again, Err)
        if slot is not None:
            assert decode_slot(again, i) == slot
        rec = slice(i * 16, i * 16 + 16)
        assert again[rec][:12] == memory[rec][:12] or slot is None


def test_empty_slot_clears_both_records(sample: Image) -> None:
    out = encode_slot(sample.memory, 1, None)
    assert not isinstance(out, Err)
    assert decode_slot(out, 1) is None
    assert out[0x1010:0x1020] == b"\xff" * 16


def test_tx_off_and_duplex() -> None:
    ch = Channel(rx_hz=462_550_000, tx_hz=467_550_000)
    assert duplex_of(ch) is Duplex.PLUS and offset_of(ch) == 5_000_000
    assert duplex_of(replace(ch, tx_hz=None)) is Duplex.OFF
    assert duplex_of(replace(ch, tx_hz=146_520_000)) is Duplex.SPLIT
    assert tx_from(462_550_000, Duplex.MINUS, 5_000_000) == 457_550_000
    blank = blank_image().memory
    out = encode_slot(blank, 3, replace(ch, tx_hz=None))
    assert not isinstance(out, Err)
    assert out[3 * 16 + 4:3 * 16 + 8] == b"\xff" * 4
    assert decode_slot(out, 3) == replace(ch, tx_hz=None)


def test_bad_channels_are_refused() -> None:
    blank = blank_image().memory
    assert isinstance(encode_slot(blank, 0, Channel(rx_hz=300_000_000, tx_hz=None)), Err)
    assert isinstance(encode_slot(blank, 0, Channel(rx_hz=146_520_000, tx_hz=None, name="TOOLONGNAME")), Err)
    assert isinstance(encode_slot(blank, 0, Channel(rx_hz=146_520_000, tx_hz=None, name="é")), Err)
    assert isinstance(encode_slot(blank, 0, Channel(rx_hz=146_520_000, tx_hz=None, tx_tone=Dcs(999))), Err)


def test_parse_mhz() -> None:
    assert parse_mhz("462.5625") == 462_562_500
    assert parse_mhz(" 146,52 ") == 146_520_000
    assert isinstance(parse_mhz("146.520001"), Err)
    assert isinstance(parse_mhz("abc"), Err)
    assert format_mhz(462_562_500) == "462.56250"


def test_tones() -> None:
    for code in DCS_CODES:
        for inv in (False, True):
            raw = encode_tone(Dcs(code, inv))
            assert isinstance(raw, int)
            assert decode_tone(raw) == Dcs(code, inv)
    assert decode_tone(0) == NoTone() and decode_tone(0xFFFF) == NoTone()
    assert decode_tone(885) == Ctcss(885)
    assert parse_tone_label("D023I") == Dcs(23, True)
    assert parse_tone_label(tone_label(Ctcss(1000))) == Ctcss(1000)
    assert isinstance(parse_tone_label("D999N"), Err)
    assert isinstance(parse_tone_label("5"), Err)


channels = st.builds(
    Channel,
    rx_hz=st.integers(13_000_000, 17_999_999).map(lambda n: n * 10),
    tx_hz=st.one_of(st.none(), st.integers(40_000_000, 52_099_999).map(lambda n: n * 10)),
    name=st.text(alphabet=layout.NAME_CHARS.strip(), max_size=7),
    tx_tone=st.one_of(st.just(NoTone()), st.sampled_from(DCS_CODES).map(Dcs),
                      st.integers(600, 3000).map(Ctcss)),
    rx_tone=st.one_of(st.just(NoTone()), st.builds(Dcs, st.sampled_from(DCS_CODES), st.booleans())),
    power=st.sampled_from(list(Power)), wide=st.booleans(), scan=st.booleans(),
    bcl=st.booleans(), ptt_id=st.sampled_from(list(PttId)), scode=st.integers(0, 14),
)


@hsettings(max_examples=300)
@given(channels, st.integers(0, 127))
def test_channel_round_trip_property(ch: Channel, index: int) -> None:
    out = encode_slot(blank_image().memory, index, ch)
    assert not isinstance(out, Err)
    assert decode_slot(out, index) == replace(ch, name=ch.name.rstrip())
    assert len(out) == layout.MEMORY_SIZE


def test_sample_settings(sample: Image) -> None:
    mem = sample.memory
    assert read_setting(mem, SPEC_BY_KEY["squelch"]) == 1
    assert read_setting(mem, SPEC_BY_KEY["tot"]) == 3
    assert read_setting(mem, SPEC_BY_KEY["voice"]) == 1
    assert read_setting(mem, SPEC_BY_KEY["led_standby"]) == 3
    assert read_setting(mem, SPEC_BY_KEY["vfo_a.freq"]) == 162_525_000
    assert read_setting(mem, SPEC_BY_KEY["vfo_b.freq"]) == 462_600_000
    assert read_setting(mem, SPEC_BY_KEY["vfo_b.shift"]) == 5_000_000
    assert read_setting(mem, SPEC_BY_KEY["fm_preset"]) == 1035
    assert read_setting(mem, SPEC_BY_KEY["vhf_low"]) == 136
    assert read_setting(mem, SPEC_BY_KEY["uhf_high"]) == 520
    assert read_setting(mem, SPEC_BY_KEY["power_on_1"]) == "BAOFENG"
    assert read_setting(mem, SPEC_BY_KEY["mr_a"]) == 27
    assert read_setting(mem, SPEC_BY_KEY["display_ab"]) == 1


def test_every_setting_round_trips_on_the_sample(sample: Image) -> None:
    mem = sample.memory
    for spec in SPECS:
        value = read_setting(mem, spec)
        if isinstance(value, Err) or (isinstance(spec, Text) and spec.read_only):
            continue
        out = write_setting(mem, spec, value)
        assert not isinstance(out, Err), spec.key
        assert read_setting(out, spec) == value, spec.key


def test_setting_writes_touch_only_their_bits(sample: Image) -> None:
    mem = sample.memory
    out = write_setting(mem, SPEC_BY_KEY["menu_reset"], False)
    assert not isinstance(out, Err)
    diff = [i for i in range(len(mem)) if mem[i] != out[i]]
    assert diff == [0x0E4A] and out[0x0E4A] == mem[0x0E4A] & ~0x02


def test_setting_checks() -> None:
    mem = blank_image().memory
    assert isinstance(write_setting(mem, SPEC_BY_KEY["squelch"], 10), Err)
    assert isinstance(write_setting(mem, SPEC_BY_KEY["firmware_1"], "X"), Err)
    assert isinstance(write_setting(mem, SPEC_BY_KEY["ani_code"], "12E"), Err)
    assert isinstance(write_setting(mem, SPEC_BY_KEY["vfo_a.freq"], 300_000_000), Err)
    out = write_setting(mem, SPEC_BY_KEY["ani_code"], "12a#")
    assert not isinstance(out, Err) and read_setting(out, SPEC_BY_KEY["ani_code"]) == "12A#"


def test_fm_preset_keeps_storage_method() -> None:
    mem = blank_image().memory
    spec = SPEC_BY_KEY["fm_preset"]
    old_style = mem[:spec.offset] + (300).to_bytes(2, "big") + mem[spec.offset + 2:]
    assert read_setting(old_style, spec) == 950
    out = write_setting(old_style, spec, 1000)
    assert not isinstance(out, Err) and int.from_bytes(out[spec.offset:spec.offset + 2], "big") == 350
    swapped = mem[:spec.offset] + (1000).to_bytes(2, "little") + mem[spec.offset + 2:]
    assert read_setting(swapped, spec) == 1000


def test_image_file_round_trip(sample: Image) -> None:
    data = image_file_bytes(sample)
    again = parse_image_file(data)
    assert again == sample
    assert parse_image_file(sample.memory) == Image(sample.memory)


def test_image_file_problems(sample: Image) -> None:
    assert isinstance(parse_image_file(b"short"), Err)
    assert isinstance(parse_image_file(sample.memory + b"x" * 3), Err)
    other = image_file_bytes(sample).replace(b"eyJ2", b"eyJ2")
    import base64
    import json
    meta = base64.b64encode(json.dumps({"vendor": "Baofeng", "model": "UV-5R"}).encode())
    wrong = sample.memory + sample.ident + b"\x00\xffchirp\xeeimg\x00\x01" + meta
    result = parse_image_file(wrong)
    assert isinstance(result, Err) and result.kind == "wrong_model"
    assert not isinstance(parse_image_file(other), Err)
