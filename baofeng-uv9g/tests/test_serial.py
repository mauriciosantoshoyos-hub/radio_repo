"""End-to-end: the real termios SerialPort talking to the Fake Radio over a pty."""

from __future__ import annotations

import os
import pty
import select
import threading
from pathlib import Path

from uv9g.fake_radio import FakeRadio
from uv9g.image import Image
from uv9g.protocol import Job, ReadResult, read_radio
from uv9g.result import Err
import pytest

from uv9g.serialport import CableUnplugged, SerialPort, list_ports, open_port


def _serve(master: int, radio: FakeRadio, stop: threading.Event) -> None:
    while not stop.is_set():
        ready, _, _ = select.select([master], [], [], 0.05)
        if not ready:
            continue
        try:
            data = os.read(master, 1024)
        except OSError:
            return
        radio.write(data)
        out = radio.read(1 << 16)
        if out:
            os.write(master, out)


def test_read_over_a_real_tty(sample: Image) -> None:
    master, slave = pty.openpty()
    name = os.ttyname(slave)
    radio = FakeRadio(bytearray(sample.memory))
    stop = threading.Event()
    server = threading.Thread(target=_serve, args=(master, radio, stop), daemon=True)
    server.start()
    try:
        port = open_port(name, timeout_s=1.0)
        assert isinstance(port, SerialPort)
        result = read_radio(Job(port, lambda p: None, lambda: False, lambda s: None))
        port.close()
    finally:
        stop.set()
        server.join()
        os.close(slave)
        os.close(master)
    assert isinstance(result, ReadResult)
    assert result.image.memory == sample.memory


def test_open_port_errors(tmp_path: Path) -> None:
    missing = open_port(str(tmp_path / "ttyUSB9"))
    assert isinstance(missing, Err) and missing.kind == "no_port"


def test_list_ports(tmp_path: Path) -> None:
    dev = tmp_path / "dev"
    dev.mkdir()
    for name in ("ttyUSB0", "ttyS0", "ttyACM1"):
        (dev / name).touch()
    tty = tmp_path / "sys" / "class" / "tty" / "ttyUSB0"
    (tty / "device").mkdir(parents=True)
    (tty / "product").write_text("USB-Serial Controller\n")
    ports = list_ports(dev, tmp_path / "sys")
    assert [p.device for p in ports] == [str(dev / "ttyACM1"), str(dev / "ttyUSB0")]
    assert ports[1].label == "USB-Serial Controller (ttyUSB0)"


def _serve_then_pull(master: int, radio: FakeRadio, cut_after: int) -> None:
    """Answer like the radio until cut_after bytes went out, then pull the cable."""
    sent = 0
    while sent < cut_after:
        ready, _, _ = select.select([master], [], [], 2.0)
        if not ready:
            break
        try:
            data = os.read(master, 1024)
        except OSError:
            break
        radio.write(data)
        out = radio.read(1 << 16)[: max(0, cut_after - sent)]
        if out:
            os.write(master, out)
            sent += len(out)
    os.close(master)  # the device vanishes, as when the USB cable is pulled out


def test_cable_pulled_mid_read_is_reported(sample: Image) -> None:
    master, slave = pty.openpty()
    name = os.ttyname(slave)
    radio = FakeRadio(bytearray(sample.memory))
    server = threading.Thread(target=_serve_then_pull, args=(master, radio, 300), daemon=True)
    server.start()
    port = open_port(name, timeout_s=1.0)
    os.close(slave)  # only the app's own descriptor stays open, as with a real device
    assert isinstance(port, SerialPort)
    try:
        with pytest.raises(CableUnplugged):
            read_radio(Job(port, lambda p: None, lambda: False, lambda s: None))
    finally:
        server.join()
        port.close()
        port.close()  # closing twice, after the device vanished, stays safe


def test_cable_pulled_while_idle_then_used() -> None:
    master, slave = pty.openpty()
    port = open_port(os.ttyname(slave), timeout_s=0.2)
    os.close(slave)
    assert isinstance(port, SerialPort)
    os.close(master)  # pulled out while nothing was happening
    with pytest.raises(CableUnplugged):
        port.write(b"\x50\xbb\xff")
    with pytest.raises(CableUnplugged):
        port.read(8)
    port.close()
