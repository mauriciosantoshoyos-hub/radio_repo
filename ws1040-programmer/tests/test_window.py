"""A light check of the window: it builds, edits flow into the history, undo works.

Runs headless (QT_QPA_PLATFORM=offscreen). Skipped when PySide6 is missing.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtCore = pytest.importorskip("PySide6.QtCore")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")

from ws1040.core import objects as o  # noqa: E402
from ws1040.core.result import Err  # noqa: E402
from ws1040.core.image import checksum_ok  # noqa: E402
from ws1040.shell import logs  # noqa: E402
from ws1040.ui.mainwindow import MainWindow  # noqa: E402


@pytest.fixture()
def window(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> MainWindow:
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    assert app is not None
    settings = QtCore.QSettings(str(tmp_path / "s.ini"), QtCore.QSettings.Format.IniFormat)
    return MainWindow(settings, logs.setup(tmp_path / "logs"))


def test_every_page_shows(window: MainWindow) -> None:
    for row in range(window.nav.count()):
        window.nav.setCurrentRow(row)
        assert window.stack.currentIndex() == row


def test_edit_undo_redo(window: MainWindow) -> None:
    start = window.history.present
    made = o.new_channel(start, "Fire", 247_088)
    assert not isinstance(made, Err)
    window.apply_edit(made[0])
    assert checksum_ok(window.history.present)
    assert len(o.things(window.history.present)) == 1
    window.undo()
    assert window.history.present == start
    window.redo()
    assert len(o.things(window.history.present)) == 1


def test_theme_and_font_remembered(window: MainWindow) -> None:
    window.set_theme("dark")
    window.set_font(30)
    assert window.settings.value("theme") == "dark"
    assert int(str(window.settings.value("font_pt"))) == 24
    window.set_font(window.font_pt - 1)
    assert window.font_pt == 23


def test_learn_page_links_and_progress(window: MainWindow) -> None:
    window.open_lesson("stlucie")
    assert window.stack.currentWidget() is window.learn
    window.learn._link(QtCore.QUrl("app:channels"))
    assert window.nav.currentRow() == [k for _, k in __import__("ws1040.ui.mainwindow", fromlist=["NAV"]).NAV].index("channels")
    window.learn.show_lesson("tour")
    window.learn._part("L/O")
    assert "permanently" in window.learn.part_text.toPlainText()
    window.learn._toggle_done()
    assert "tour" in str(window.settings.value("learn_done"))
    assert window.settings.value("learn_offered") in (True, "true")


def test_live_panel_lists_channels(window: MainWindow) -> None:
    made = o.new_channel(window.history.present, "Tower", 205_120)
    assert not isinstance(made, Err)
    window.apply_edit(made[0])
    window.go_to("panel")
    assert window.panel.channels.count() == 1
    assert not window.panel.running()
    assert all(not b.isEnabled() for b in window.panel.buttons)


def test_exports_suggest_timestamp_first_names(window: MainWindow, tmp_path: Path,
                                                monkeypatch: pytest.MonkeyPatch) -> None:
    import re
    from ws1040.ui import pages

    QtCore.QSettings.setPath(QtCore.QSettings.Format.IniFormat, QtCore.QSettings.Scope.UserScope,
                             str(tmp_path / "conf"))
    monkeypatch.setenv("WS1040_EXPORT_DIR", str(tmp_path / "exports"))
    made = o.new_channel(window.history.present, "Fire", 247_088)
    assert not isinstance(made, Err)
    window.apply_edit(made[0])
    system = o.new_system(window.history.present, 1, "PSIC P25")
    assert not isinstance(system, Err)
    window.apply_edit(system[0])
    asked: list[str] = []

    def fake_save(parent: object, title: str, suggested: str, filters: str) -> tuple[str, str]:
        asked.append(suggested)
        return str(tmp_path / "picked" / Path(suggested).name), filters

    monkeypatch.setattr(QtWidgets.QFileDialog, "getSaveFileName", fake_save)
    channels = next(p for p in window.pages if isinstance(p, pages.ChannelsPage))
    trunking = next(p for p in window.pages if isinstance(p, pages.TrunkingPage))
    (tmp_path / "picked").mkdir()
    window.nav.setCurrentRow(window.pages.index(channels))
    channels._export()
    window.nav.setCurrentRow(window.pages.index(trunking))
    trunking._export()
    stamp = r"\d{4}-\d{2}-\d{2}T\d{6}-"
    assert re.fullmatch(stamp + "ws1040-channels.csv", Path(asked[0]).name)
    assert re.fullmatch(stamp + "ws1040-talkgroups-[a-z0-9-]+.csv", Path(asked[1]).name)
    assert Path(asked[0]).parent == tmp_path / "exports"  # first save starts in the exports folder
    assert (tmp_path / "exports").is_dir()  # made on first use
    assert all((tmp_path / "picked" / Path(a).name).exists() for a in asked)
    assert Path(asked[1]).parent == tmp_path / "picked"  # then the folder last saved to is remembered
