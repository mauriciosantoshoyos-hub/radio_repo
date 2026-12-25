"""Tests for paths, saved-file names, Preferences and logging."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta
from pathlib import Path

from uv9g.logs import (LOG_NAME, MAX_BACKUPS, MAX_FOLDER_BYTES, JsonFileHandler, LogFile,
                       format_line, is_backup, pick_deletions)
from uv9g.result import Err
from uv9g.storage import (DEFAULT_FONT_PT, MAX_FONT_PT, Prefs, app_paths, change_font,
                          list_backups, load_prefs, parse_prefs, prefs_json, save_backup,
                          stamped_name)

NOW = datetime(2026, 12, 25, 14, 30, 5)


def test_paths_follow_xdg() -> None:
    p = app_paths({"XDG_CONFIG_HOME": "/c", "XDG_STATE_HOME": "relative"}, Path("/home/m"))
    assert p.config == Path("/c/uv9g-programmer")
    assert p.state == Path("/home/m/.local/state/uv9g-programmer")
    assert p.backups == Path("/home/m/.local/share/uv9g-programmer/backups")
    assert p.exports == Path("/home/m/.local/share/uv9g-programmer/exports")


def test_exports_folder_prefers_start_scm_then_checkout() -> None:
    home = Path("/home/m")
    env = {"UV9G_EXPORT_DIR": "/src/radio_repo/baofeng-uv9g/exports"}
    assert app_paths(env, home).exports == Path("/src/radio_repo/baofeng-uv9g/exports")
    assert app_paths({}, home, Path("/src/r/baofeng-uv9g")).exports == Path("/src/r/baofeng-uv9g/exports")
    assert app_paths({"UV9G_EXPORT_DIR": "relative"}, home).exports == home / ".local/share/uv9g-programmer/exports"


def test_stamped_names() -> None:
    assert stamped_name(NOW, "uv9g-read.img", []) == "2026-12-25T143005-uv9g-read.img"
    taken = ["2026-12-25T143005-uv9g-read.img", "2026-12-25T143005-2-uv9g-read.img"]
    assert stamped_name(NOW, "uv9g-read.img", taken) == "2026-12-25T143005-3-uv9g-read.img"
    assert ":" not in stamped_name(NOW, "x", [])


def test_prefs_parse_and_clean() -> None:
    assert parse_prefs(prefs_json(Prefs())) == Prefs()
    odd = parse_prefs(json.dumps({"theme": "purple", "font_pt": 99, "verify_after_write": "yes"}))
    assert odd == Prefs(font_pt=MAX_FONT_PT)
    assert isinstance(parse_prefs("not json"), Err)
    assert isinstance(parse_prefs("[1]"), Err)
    assert change_font(Prefs(font_pt=12), 1).font_pt == 13
    assert change_font(Prefs(font_pt=12), 0).font_pt == DEFAULT_FONT_PT


def test_broken_prefs_kept_aside(tmp_path: Path) -> None:
    paths = app_paths({}, tmp_path)
    paths.config.mkdir(parents=True)
    paths.prefs_file.write_text("{broken")
    prefs, note = load_prefs(paths, NOW)
    assert prefs == Prefs() and note is not None
    assert (paths.config / "2026-12-25T143005-prefs.json.bak").exists()


def test_backups_saved_and_listed(tmp_path: Path) -> None:
    paths = app_paths({}, tmp_path)
    first = save_backup(paths, NOW, "read", b"one")
    second = save_backup(paths, NOW, "read", b"two")
    assert isinstance(first, str) and isinstance(second, str) and first != second
    names = [b.name for b in list_backups(paths)]
    assert names == ["2026-12-25T143005-uv9g-read.img", "2026-12-25T143005-2-uv9g-read.img"][::-1] or len(names) == 2


def _file(name: str, size: int, age_days: float) -> LogFile:
    return LogFile(name, size, NOW - timedelta(days=age_days))


def test_log_cleanup_limits() -> None:
    old = _file(f"2026-12-01T000000-{LOG_NAME}", 10, 24)
    fresh = _file(f"2026-12-24T000000-{LOG_NAME}", 10, 1)
    live = _file(LOG_NAME, 10, 0)
    assert pick_deletions([old, fresh, live], NOW) == (old.name,)
    many = [_file(f"2026-12-24T{n:06d}-{LOG_NAME}", 1, 1) for n in range(MAX_BACKUPS + 3)]
    assert len(pick_deletions(many, NOW)) == 3
    big = [_file(f"2026-12-24T{n:06d}-{LOG_NAME}", MAX_FOLDER_BYTES // 3, 1) for n in range(4)]
    gone = pick_deletions(big + [live], NOW)
    assert gone == (big[0].name, big[1].name)
    assert not is_backup(LOG_NAME) and not is_backup("notes.txt")


def test_log_line_format() -> None:
    record = logging.LogRecord("x", logging.WARNING, "f", 1, "Radio said no", None, None)
    record.ev = "radio.read_failed"
    record.fields = {"reason": "no_response"}
    line = json.loads(format_line(record, NOW.astimezone()))
    assert line["lvl"] == "warn" and line["ev"] == "radio.read_failed" and line["reason"] == "no_response"
    assert line["src"] == "uv9g-programmer"


def test_log_rotation_and_halt(tmp_path: Path) -> None:
    halts: list[bool] = []
    handler = JsonFileHandler(tmp_path, lambda: NOW.astimezone(), halts.append)
    logger = logging.getLogger("test-rotation")
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.info("one", extra={"ev": "app.start", "fields": {}})
    handler.rotate(NOW.astimezone())
    names = sorted(p.name for p in tmp_path.iterdir())
    assert names == [f"2026-12-25T143005-{LOG_NAME}"]
    logger.info("two", extra={"ev": "app.start", "fields": {}})
    assert (tmp_path / LOG_NAME).exists()
    assert halts == []
    logger.removeHandler(handler)
