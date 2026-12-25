"""Frames, blocks, files and the checksum, against the documented byte values."""

from __future__ import annotations

from hypothesis import given, settings
from hypothesis import strategies as st

from ws1040.core import files, image, remote, vscanner, wire
from ws1040.core.defaults import factory_image
from ws1040.core.result import Err


def test_documented_frames() -> None:
    assert remote.status_request() == bytes.fromhex("02 41 03 44")
    assert remote.screen_request() == bytes.fromhex("02 4C 03 4F")
    assert wire.download_commands() == (bytes.fromhex("02 43 00 03 46"), bytes.fromhex("02 50 01 03 54"), b"E")
    assert wire.upload_commands()[1] == bytes.fromhex("02 50 03 03 56")
    assert vscanner.enter_commands()[1] == bytes.fromhex("02 5A 01 03 5E")
    assert vscanner.leave_command() == bytes.fromhex("02 5A 00 03 5D")
    assert vscanner.erase_command(1) == bytes.fromhex("02 45 31 03 79")


def test_sizes() -> None:
    assert wire.BLOCK_COUNT == 511
    assert wire.STREAM_SIZE == 67_452
    assert vscanner.FOLDER_LEN == 64_781


def test_block_check() -> None:
    block = wire.encode_block(bytes(128))
    assert block[:2] == b"\x55\x55" and block[-2:] == b"\xff\xff"
    assert wire.encode_block(b"\x01" * 128)[-2:] == (0xFFFF - 128).to_bytes(2, "big")


def test_factory_image_checksum_rule() -> None:
    img = factory_image()
    assert len(img) == image.IMAGE_SIZE and img[:4] == b"\x01\x05\x2f\x00"
    assert image.checksum_ok(img)
    assert (sum(img[: image.CHECKSUM_AT]) + image.stored_checksum(img)) & 0xFFFF == 5


@settings(max_examples=25)
@given(st.binary(min_size=1, max_size=256))
def test_stream_round_trip(seed: bytes) -> None:
    body = (seed * (image.IMAGE_SIZE // len(seed) + 1))[: image.IMAGE_SIZE - 2]
    img = image.with_checksum(b"\x01\x05" + body)
    assert wire.stream_to_image(wire.image_to_stream(img)) == img
    assert files.decode_file(files.encode_file(img, files.FileFormat.STREAM)) == (img, files.FileFormat.STREAM)


def test_stream_with_leading_noise_and_bad_check() -> None:
    img = factory_image()
    stream = wire.image_to_stream(img)
    assert wire.stream_to_image(b"\x00\x13" + stream) == img
    broken = stream[:200] + bytes(((stream[200] + 1) & 0xFF,)) + stream[201:]
    out = wire.stream_to_image(broken)
    assert isinstance(out, Err) and out.kind == "bad_check"
    short = wire.stream_to_image(stream[:1000])
    assert isinstance(short, Err) and short.kind == "short_stream"


def test_decode_file_rejects() -> None:
    assert isinstance(files.decode_file(b"x" * 10), Err)
    bad = b"\x00\x00" + factory_image()[2:]
    out = files.decode_file(bad)
    assert isinstance(out, Err) and out.kind == "bad_signature"


def test_find_reply_picks_last_good() -> None:
    a = wire.frame(0x41, bytes(16))
    b = wire.frame(0x41, b"\x01" * 16)
    bad = b[:-1] + b"\x00"
    found = wire.find_reply(b"junk" + a + bad + b + b"\x02", 0x41, 16)
    assert found is not None and found.data == b"\x01" * 16


def test_parse_status_and_screen() -> None:
    data = bytes((1, 0x13, 0x10, 0x82, 0x72, 0x01, 0, 0, 40, 220, 12)) + (851_012_500).to_bytes(4, "little") + b"\x01"
    s = remote.parse_status(data)
    assert s.mode == 1 and s.signal and s.squelch_open and s.tone and s.external_power
    assert s.rssi == 370 and s.led == (40, 220, 204) and s.freq_hz == 851_012_500
    raw = b"\xf6Scanning".ljust(16) + b"A" * 48 + bytes((0x15, 0x41))
    sc = remote.parse_screen(raw)
    assert sc.lines[0].startswith("▶Scanning") and sc.bars == 5 and {"F", "light", "battery"} <= sc.icons


def test_stamped_names() -> None:
    from datetime import datetime

    now = datetime(2026, 12, 25, 9, 30, 0)
    assert files.stamped_name(now, "x.img") == "2026-12-25T093000-x.img"
    taken = frozenset({"2026-12-25T093000-x.img", "2026-12-25T093000-2-x.img"})
    assert files.stamped_name(now, "x.img", taken) == "2026-12-25T093000-3-x.img"


def test_restamped_names_replace_an_old_stamp() -> None:
    from datetime import datetime

    now = datetime(2026, 12, 25, 13, 6, 45)
    assert files.restamped_name(now, "channels.csv") == "2026-12-25T130645-channels.csv"
    assert files.restamped_name(now, "2026-12-24T080000-channels.csv") == "2026-12-25T130645-channels.csv"
    assert files.restamped_name(now, "2026-12-24T080000-2-my scanner.img") == "2026-12-25T130645-my scanner.img"
    assert files.safe_name_part("  PSIC P25 ", "system") == "psic-p25"
    assert files.safe_name_part("///", "system") == "system"


def test_export_folder_prefers_start_scm_then_checkout() -> None:
    from pathlib import Path

    data = Path("/home/m/.local/share")
    assert files.export_folder("/src/radio_repo/ws1040-programmer/exports", None, data) == Path(
        "/src/radio_repo/ws1040-programmer/exports")
    assert files.export_folder("", Path("/src/r/ws1040-programmer"), data) == Path("/src/r/ws1040-programmer/exports")
    assert files.export_folder("", None, data) == data / "ws1040-programmer" / "exports"
