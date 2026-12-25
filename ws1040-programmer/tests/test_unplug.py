"""Pulling the USB cable out: the port says so, workers stop cleanly, the app never crashes.

Runs headless (QT_QPA_PLATFORM=offscreen). Skipped when PySide6 is missing.
"""

from __future__ import annotations

import logging
import os
import threading
import time

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PySide6.QtWidgets")

from fake_scanner import FakeScanner  # noqa: E402
from ws1040.core.defaults import factory_image  # noqa: E402
from ws1040.core.result import Err  # noqa: E402
from ws1040.shell import transfer  # noqa: E402
from ws1040.shell.serialport import UNPLUGGED, CableUnplugged, SerialPort  # noqa: E402
from ws1040.ui import device  # noqa: E402


class PulledPort:
    """A port that works for a few calls, then behaves as if the cable was pulled."""

    def __init__(self, good_calls: int) -> None:
        self.left = good_calls
        self.closed = False

    def _tick(self) -> None:
        if self.left <= 0:
            raise CableUnplugged(5, UNPLUGGED)
        self.left -= 1

    def write(self, data: bytes) -> None:
        self._tick()

    def read(self, size: int, timeout: float) -> bytes:
        self._tick()
        return b""

    def flush_input(self) -> None:
        self._tick()

    def close(self) -> None:
        self.closed = True


def _app() -> object:
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def test_real_port_reports_unplugged_after_hangup() -> None:
    master, slave = os.openpty()
    port = SerialPort(slave, "/dev/pts/test")
    os.close(master)  # the other end vanishes, as a pulled USB cable does
    with pytest.raises(CableUnplugged):
        port.read(16, 0.2)
    with pytest.raises(CableUnplugged):
        port.write(b"\x02SNS\x03")
    port.close()
    port.close()  # closing twice stays safe
    with pytest.raises(CableUnplugged):
        port.read(16, 0.1)  # a closed port reads as unplugged, not a crash


class PulledScanner:
    """A talking fake scanner whose cable is pulled after a number of port calls."""

    def __init__(self, good_calls: int) -> None:
        self.scanner = FakeScanner(factory_image())
        self.cable = PulledPort(good_calls)

    def write(self, data: bytes) -> None:
        self.cable.write(data)
        self.scanner.write(data)

    def read(self, size: int, timeout: float) -> bytes:
        self.cable.read(size, timeout)
        return self.scanner.read(size, timeout)

    def flush_input(self) -> None:
        self.cable.flush_input()
        self.scanner.flush_input()

    def close(self) -> None:
        self.cable.close()


def _run_job(work: device.Work, port: object) -> object:
    _app()
    job = device.Job("/dev/ttyUSB0", work, lambda path: port)  # type: ignore[arg-type,return-value]
    results: list[object] = []
    job.finished_with.connect(results.append)
    job.run()  # on this thread, so the result is ready at once
    return results[0]


@pytest.mark.parametrize("good_calls", [0, 3, 12])  # a whole read takes about 21 port calls
def test_job_reports_unplugged_mid_read(good_calls: int) -> None:
    port = PulledScanner(good_calls)
    result = _run_job(lambda p, prog, st: transfer.download(p, lambda s: None, prog), port)
    assert isinstance(result, Err) and result.kind == "unplugged" and result.msg == UNPLUGGED
    assert port.cable.closed


@pytest.mark.parametrize("good_calls", [3, 250])  # a whole write takes about 515 port calls
def test_job_reports_unplugged_mid_write(good_calls: int) -> None:
    port = PulledScanner(good_calls)
    image = factory_image()
    result = _run_job(lambda p, prog, st: transfer.upload(p, image, lambda s: None, prog), port)
    assert isinstance(result, Err) and result.kind == "unplugged"
    assert port.cable.closed


def test_job_with_cable_already_gone() -> None:
    _app()
    job = device.Job("/dev/ttyUSB-not-there", lambda p, prog, st: None)
    results: list[object] = []
    job.finished_with.connect(results.append)
    job.run()
    assert isinstance(results[0], Err)


@pytest.mark.parametrize("failure", [CableUnplugged(5, UNPLUGGED), OSError(5, "Input/output error"),
                                     OSError(13, "odd"), RuntimeError("bug")])
def test_live_worker_never_lets_an_error_escape(failure: Exception) -> None:
    _app()

    class Broken(PulledPort):
        def write(self, data: bytes) -> None:
            raise failure

    fake = Broken(0)
    worker = device.RemoteWorker("/dev/ttyUSB0", lambda path: fake)
    ended: list[str] = []
    worker.ended.connect(ended.append)
    worker.run()  # must return, not raise
    assert ended and fake.closed
    if isinstance(failure, OSError) and failure.errno == 5:
        assert ended[0] == UNPLUGGED
    else:
        assert ended[0] != UNPLUGGED


def test_live_page_shows_unplugged_and_frees_the_port() -> None:
    app = _app()
    page = device.RemotePage(lambda: "/dev/ttyUSB0", "#000", "#fff")
    page.opener = lambda path: PulledPort(6)
    page._toggle()
    deadline = time.monotonic() + 5
    while page.worker is not None and time.monotonic() < deadline:
        app.processEvents()  # type: ignore[attr-defined]
        time.sleep(0.02)
    assert page.worker is None
    assert page.mode.text() == UNPLUGGED
    assert all(not b.isEnabled() for b in page.keys)


def test_crash_handler_opens_no_window_off_the_gui_thread(monkeypatch: pytest.MonkeyPatch) -> None:
    from ws1040.ui import app as appmod

    shown: list[str] = []
    monkeypatch.setattr(QtWidgets.QMessageBox, "critical", lambda *a: shown.append(str(a[2])))
    hook = appmod.crash_hook(logging.getLogger("test-unplug"))
    err = CableUnplugged(5, UNPLUGGED)
    worker = threading.Thread(target=lambda: hook(CableUnplugged, err, None))
    worker.start()
    worker.join()
    assert shown == []
    hook(CableUnplugged, err, None)  # on the GUI thread it still tells the person
    assert len(shown) == 1
