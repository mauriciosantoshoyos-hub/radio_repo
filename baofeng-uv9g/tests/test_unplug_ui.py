"""Pulling the cable out during a Read or Write: the window says so and stays usable."""

from __future__ import annotations

import logging
import os
import time
from pathlib import Path

import pytest

tk = pytest.importorskip("tkinter")
pytestmark = pytest.mark.skipif(not os.environ.get("DISPLAY"), reason="needs an X display")

from uv9g.fake_radio import FakeRadio  # noqa: E402
from uv9g.image import Image  # noqa: E402
from uv9g.serialport import UNPLUGGED, CableUnplugged, PortInfo  # noqa: E402


class PulledRadio:
    """A fake radio on a cable that is pulled out after a number of port calls."""

    def __init__(self, memory: bytes, good_calls: int) -> None:
        self.radio = FakeRadio(bytearray(memory))
        self.left = good_calls
        self.closed = 0

    def _tick(self) -> None:
        if self.left <= 0:
            raise CableUnplugged(5, UNPLUGGED)
        self.left -= 1

    def write(self, data: bytes) -> None:
        self._tick()
        self.radio.write(data)

    def read(self, size: int) -> bytes:
        self._tick()
        return self.radio.read(size)

    def reset_input(self) -> None:
        self._tick()

    def close(self) -> None:
        self.closed += 1


@pytest.mark.parametrize("action,good_calls", [("read", 0), ("read", 20), ("write", 3), ("write", 60)])
def test_cable_pulled_during_a_transfer(action: str, good_calls: int, sample: Image, tmp_path: Path,
                                        monkeypatch: pytest.MonkeyPatch) -> None:
    from uv9g.logs import setup_logging
    from uv9g.storage import Prefs, app_paths
    from uv9g.ui import app as appmod
    from uv9g.ui import dialogs

    shown: list[str] = []
    monkeypatch.setattr(dialogs, "confirm_write", lambda *a, **k: True)
    monkeypatch.setattr(dialogs, "show_message", lambda root, heading, detail, *a, **k: shown.append(detail))
    cable = PulledRadio(sample.memory, good_calls)
    monkeypatch.setattr(appmod, "open_port", lambda device, *a, **k: cable)
    paths = app_paths({}, tmp_path)
    logger, handler = setup_logging(paths.state, True, lambda halted: None)
    root = tk.Tk()
    app = appmod.App(root, paths, Prefs(show_connect_steps=False, tutorial_offered=True), logger, handler, 1.0, False)
    app.ports = (PortInfo("/dev/ttyUSB0", "USB serial (ttyUSB0)"),)
    app.port_choice.set("USB serial (ttyUSB0)")
    (app.read_from_radio if action == "read" else app.write_to_radio)()
    deadline = time.monotonic() + 30
    while app.busy and time.monotonic() < deadline:
        root.update()
        time.sleep(0.01)
    root.update()
    assert not app.busy  # the window is usable again
    assert shown and shown[-1] == UNPLUGGED
    assert app.status_text.get() == UNPLUGGED
    assert cable.closed >= 1
    app.doc = app.doc.__class__(app.doc.image, app.doc.image, app.doc.image, app.doc.origin)
    app.quit()
    logging.getLogger("uv9g-programmer").handlers.clear()
