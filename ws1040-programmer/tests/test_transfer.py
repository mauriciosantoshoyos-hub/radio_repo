"""The shell's transfers against the fake scanner (no real scanner was available)."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from fake_scanner import FakeScanner

from ws1040.core import objects as o
from ws1040.core.defaults import factory_image
from ws1040.core.history import dirty, mark_saved, push, redo, start, undo
from ws1040.core.result import Err
from ws1040.shell import logs, transfer


def _nap(_s: float) -> None:
    """Sleep that doesn't."""


def _now() -> datetime:
    return datetime(2026, 12, 25, 10, 0, 0)


def _sample() -> bytes:
    made = o.new_channel(factory_image(), "Fire", 247_088)
    assert not isinstance(made, Err)
    return made[0]


def test_download() -> None:
    scanner = FakeScanner(_sample())
    seen: list[int] = []
    out = transfer.download(scanner, _nap, lambda d, t: seen.append(d))
    assert out == scanner.memory and seen[-1] == 511


def test_download_silent_scanner() -> None:
    out = transfer.download(FakeScanner(_sample(), silent=True), _nap)
    assert isinstance(out, Err) and out.kind == "no_data"


def test_safe_write_backs_up_then_verifies(tmp_path: Path) -> None:
    old = factory_image()
    scanner = FakeScanner(old)
    stages: list[str] = []
    report = transfer.safe_write(scanner, _sample(), tmp_path, _nap, stages.append, lambda d, t: None, _now)
    assert isinstance(report, transfer.WriteReport) and report.verified
    assert report.backup.name == "2026-12-25T100000-ws1040-backup.img"
    assert report.backup.read_bytes() == old
    assert scanner.memory == _sample() and scanner.uploads == 1 and scanner.downloads == 2
    assert stages[0].startswith("Reading the scanner for a backup")


def test_safe_write_never_writes_without_backup(tmp_path: Path) -> None:
    scanner = FakeScanner(factory_image(), silent=True)
    out = transfer.safe_write(scanner, _sample(), tmp_path, _nap, lambda s: None, lambda d, t: None, _now)
    assert isinstance(out, Err) and "nothing was written" in out.msg
    assert scanner.uploads == 0 and not list(tmp_path.iterdir())


def test_safe_write_reports_mismatch(tmp_path: Path) -> None:
    scanner = FakeScanner(factory_image(), corrupt_write=True)
    out = transfer.safe_write(scanner, _sample(), tmp_path, _nap, lambda s: None, lambda d, t: None, _now)
    assert isinstance(out, Err) and out.kind == "verify_failed" and "0x2000" in out.msg


def test_safe_write_refuses_bad_checksum(tmp_path: Path) -> None:
    bad = _sample()[:0x09] + b"\x1f" + _sample()[0x0A:]
    out = transfer.safe_write(FakeScanner(factory_image()), bad, tmp_path, _nap, lambda s: None,
                              lambda d, t: None, _now)
    assert isinstance(out, Err) and out.kind == "bad_checksum"


def test_remote() -> None:
    scanner = FakeScanner(_sample())
    status = transfer.ping(scanner)
    assert not isinstance(status, Err) and status.freq_hz == 154_430_000
    st, screen = transfer.poll(scanner)
    assert screen is not None and screen.lines[1].startswith("Fire Dispatch")
    transfer.press(scanner, "SCAN")
    assert scanner.keys == [15]


def test_vscanner_cycle() -> None:
    scanner = FakeScanner(factory_image())
    sample = _sample()
    listing = transfer.vs_list(scanner, _nap)
    assert not isinstance(listing, Err) and len(listing) == 21 and all(f.empty for f in listing)
    assert transfer.vs_upload(scanner, 1, sample, "Home", _nap) is None
    listing = transfer.vs_list(scanner, _nap)
    assert not isinstance(listing, Err) and listing[1].name == "Home" and listing[1].valid
    back = transfer.vs_download(scanner, 1, _nap)
    assert isinstance(back, bytes)
    gaps = set(range(0x06FD, 0x0980)) | set(range(0x17F8, 0x1800))
    assert all(back[i] == sample[i] for i in range(len(back)) if i not in gaps)
    assert scanner.memory == factory_image()  # folders never touch main memory
    assert transfer.vs_erase(scanner, 1, _nap) is None
    listing = transfer.vs_list(scanner, _nap)
    assert not isinstance(listing, Err) and listing[1].empty


def test_history() -> None:
    a, b, c = b"a", b"b", b"c"
    h = push(push(start(a), b), c)
    assert dirty(h) and undo(h).present == b and redo(undo(h)).present == c
    assert not dirty(mark_saved(h)) and push(h, c) is h


def test_log_cleanup_plan() -> None:
    now = 1_000_000_000.0
    old = logs.LogFile("2026-01-01T000000-ws1040-programmer.log", 10, now - 11 * 86400, False)
    many = tuple(
        logs.LogFile(f"2026-12-{d:02d}T000000-ws1040-programmer.log", 10, now - 3600, False) for d in range(1, 23)
    )
    live = logs.LogFile("ws1040-programmer.log", 10, now, True)
    doomed = logs.plan_cleanup((old, live) + many, now)
    assert old.name in doomed and live.name not in doomed
    assert len(doomed) == 1 + 2  # the old one, then two to get down to 20 backups
    big = tuple(logs.LogFile(f"2026-12-{d:02d}T000000-ws1040-programmer.log", 20 * 1024 * 1024, now, False)
                for d in range(1, 5))
    assert len(logs.plan_cleanup(big + (live,), now)) == 2


def test_json_log_line(tmp_path: Path) -> None:
    logger = logs.setup(tmp_path)
    logger.info("Read the scanner", extra={"ev": "read.done", "port": "/dev/ttyUSB0"})
    line = (tmp_path / "ws1040-programmer.log").read_text().strip().splitlines()[-1]
    assert '"ev": "read.done"' in line and '"lvl": "info"' in line
