"""Smoke test: build the real window and do a Read and a Write on the Demo Radio."""

from __future__ import annotations

import logging
import os
import time
from pathlib import Path

import pytest

tk = pytest.importorskip("tkinter")
pytestmark = pytest.mark.skipif(not os.environ.get("DISPLAY"), reason="needs an X display")


def test_read_edit_write_on_demo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from uv9g.channel import Channel
    from uv9g.document import Origin, slots_of
    from uv9g.logs import setup_logging
    from uv9g.storage import Prefs, app_paths, list_backups
    from uv9g.ui import app as appmod
    from uv9g.ui import dialogs

    monkeypatch.setattr(dialogs, "confirm_write", lambda *a, **k: True)
    monkeypatch.setattr(dialogs, "show_message", lambda *a, **k: None)
    paths = app_paths({}, tmp_path)
    logger, handler = setup_logging(paths.state, True, lambda halted: None)
    root = tk.Tk()
    app = appmod.App(root, paths, Prefs(show_connect_steps=False, tutorial_offered=True), logger, handler, 1.0, True)

    def wait() -> None:
        deadline = time.monotonic() + 30
        while app.busy and time.monotonic() < deadline:
            root.update()
            time.sleep(0.01)
        root.update()

    app.read_from_radio()
    wait()
    assert app.doc.origin is Origin.RADIO
    assert isinstance(slots_of(app.doc.image)[1], Channel)
    app.channels.select([40])
    root.update()
    editor = app.channels.editor
    editor.name.set("TEST")
    editor.rx.set("146.52")
    editor.apply()
    edited = slots_of(app.doc.image)[40]
    assert isinstance(edited, Channel) and edited.name == "TEST" and edited.rx_hz == 146_520_000
    app.write_to_radio()
    wait()
    assert app.doc.baseline == app.doc.image
    kinds = sorted(b.name.split("-uv9g-")[1] for b in list_backups(paths))
    assert kinds == ["before-write.img", "read.img"]
    app.undo()
    assert slots_of(app.doc.image)[40] != slots_of(app.doc.baseline)[40]
    app.font_step(1)
    app.set_theme("light")
    # The always-visible View Buttons: one click each, and the choice is remembered.
    app.dark_btn.invoke()
    assert app.prefs.theme == "dark" and str(app.dark_btn.cget("style")) == "SegOn.TButton"
    app.light_btn.invoke()
    assert app.prefs.theme == "light" and str(app.light_btn.cget("style")) == "SegOn.TButton"
    app.font_step(0)
    assert str(app.size_label.cget("text")) == "11 pt"
    app.font_step(1)
    assert str(app.size_label.cget("text")) == "12 pt"
    from uv9g.storage import parse_prefs
    saved = parse_prefs(paths.prefs_file.read_text())
    assert isinstance(saved, Prefs) and saved.theme == "light" and saved.font_pt == 12
    # Saves and exports start in the exports folder, made on first use; then the folder last saved to.
    assert app._save_dir() == str(paths.exports) and paths.exports.is_dir()
    picked = tmp_path / "picked"
    picked.mkdir()
    from tkinter import filedialog
    monkeypatch.setattr(filedialog, "asksaveasfilename",
                        lambda **k: str(picked / str(k["initialfile"])))
    app.export_csv_file()
    assert len(list(picked.glob("*-uv9g-channels.csv"))) == 1 and app._save_dir() == str(picked)
    app.open_lesson("overview")
    assert app.learn.pages[app.learn.index].key == "overview"
    from uv9g.ui.lesson_view import RadioDiagram
    for view in (app.learn, app.rules):
        for i in range(len(view.pages)):
            view.show(i)
            root.update()
    app.learn.show_key("parts")
    diagrams = [w for w in app.learn.text.winfo_children() if isinstance(w, RadioDiagram)]
    assert len(diagrams) == 1
    diagrams[0].select(5)
    assert "knob" in str(diagrams[0].caption.cget("text"))
    app.run_lesson_action("rules")
    app.run_lesson_action("demo")
    assert app.port_choice.get() == appmod.DEMO_LABEL
    app.doc = app.doc.__class__(app.doc.image, app.doc.image, app.doc.image, Origin.FILE)
    app.quit()
    log_text = (paths.state / "uv9g-programmer.log").read_text()
    assert "TEST" not in log_text  # channel names typed by the user are never logged
    logging.getLogger("uv9g-programmer").handlers.clear()
