"""Serial ports on Linux, using only the standard library (termios).

This is part of the shell: it opens real devices. See spec: Serial Port.
"""

from __future__ import annotations

import errno
import os
import select
import termios
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from .result import Err, Result

#: What the app says when the cable is pulled out during a transfer.
UNPLUGGED = "The cable was unplugged. Plug it back in, press Refresh, pick the port and try again."

# Errors the kernel gives once a USB serial device has gone away.
_GONE = frozenset({errno.EIO, errno.ENXIO, errno.ENODEV, errno.EBADF})


class CableUnplugged(OSError):
    """The USB cable was pulled out while the port was open (see spec: Serial Port)."""


def means_unplugged(exc: OSError) -> bool:
    """Return True when a port error means the device went away (cable pulled out).

    Args:
        exc: The error a port operation raised.
    """
    return isinstance(exc, CableUnplugged) or exc.errno in _GONE


def _port_error(exc: BaseException) -> OSError:
    """Return the OSError to raise for a failed port operation.

    Args:
        exc: What the operation raised; termios.error carries (errno, text), and a
            closed descriptor makes select raise ValueError.
    """
    if isinstance(exc, OSError):
        return CableUnplugged(exc.errno, UNPLUGGED) if exc.errno in _GONE else exc
    if isinstance(exc, termios.error) and exc.args and isinstance(exc.args[0], int):
        return _port_error(OSError(exc.args[0], str(exc.args[-1])))
    return CableUnplugged(errno.EBADF, UNPLUGGED)


@dataclass(frozen=True, slots=True)
class PortInfo:
    """A serial port the user can pick.

    Attributes:
        device: Path to open, such as ``/dev/ttyUSB0``.
        label: What to show, such as ``Prolific USB-Serial (ttyUSB0)``.
    """

    device: str
    label: str


def _usb_label(device: str, sys_root: Path) -> str:
    name = os.path.basename(device)
    node = sys_root / "class" / "tty" / name / "device"
    for up in (node / "..", node / ".." / ".."):
        product = up / "product"
        try:
            text = product.read_text().strip()
        except OSError:
            continue
        if text:
            return f"{text} ({name})"
    return name


def list_ports(dev_root: Path = Path("/dev"), sys_root: Path = Path("/sys")) -> tuple[PortInfo, ...]:
    """Return USB serial ports, the kind programming cables use.

    Args:
        dev_root: Where device nodes live (changed only by tests).
        sys_root: Where sysfs is mounted (changed only by tests).

    Returns:
        Ports sorted by device name; empty when none are plugged in.
    """
    try:
        names = sorted(os.listdir(dev_root))
    except OSError:
        return ()
    devices = [str(dev_root / n) for n in names if n.startswith(("ttyUSB", "ttyACM"))]
    return tuple(PortInfo(d, _usb_label(d, sys_root)) for d in devices)


class SerialPort:
    """An open serial port at 9600 baud, 8N1, raw, with a read timeout.

    Implements the `uv9g.protocol.Port` interface.
    """

    def __init__(self, fd: int, timeout_s: float) -> None:
        """Wrap an open file descriptor.

        Args:
            fd: The open device.
            timeout_s: How long `read` waits for the first byte.
        """
        self._fd = fd
        self._timeout_s = timeout_s

    def write(self, data: bytes) -> None:
        """Send all bytes and wait until they have left the port."""
        view = memoryview(data)
        try:
            while view:
                sent = os.write(self._fd, view)
                view = view[sent:]
            termios.tcdrain(self._fd)
        except (OSError, termios.error, ValueError) as exc:
            raise _port_error(exc) from exc

    def read(self, size: int) -> bytes:
        """Return up to ``size`` bytes, or fewer once the timeout passes."""
        deadline = time.monotonic() + self._timeout_s
        data = b""
        while len(data) < size:
            left = deadline - time.monotonic()
            if left <= 0:
                break
            try:
                ready, _, _ = select.select([self._fd], [], [], left)
                if not ready:
                    break
                chunk = os.read(self._fd, size - len(data))
            except (OSError, ValueError) as exc:
                raise _port_error(exc) from exc
            if not chunk:
                # Readable but empty: the device hung up (cable pulled out).
                raise CableUnplugged(errno.EIO, UNPLUGGED)
            data += chunk
        return data

    def reset_input(self) -> None:
        """Throw away bytes waiting to be read."""
        try:
            termios.tcflush(self._fd, termios.TCIFLUSH)
        except (termios.error, ValueError) as exc:
            raise _port_error(exc) from exc

    def close(self) -> None:
        """Close the device; safe to call twice, and after the cable was pulled out."""
        if self._fd >= 0:
            try:
                os.close(self._fd)
            except OSError:
                pass  # already gone with the device; nothing left to release
            self._fd = -1


def open_port(device: str, baud: int = 9600, timeout_s: float = 1.5) -> Result[SerialPort]:
    """Open a serial device for the Clone Protocol.

    Args:
        device: Path such as ``/dev/ttyUSB0``.
        baud: Speed; the UV-9G uses 9600.
        timeout_s: Read timeout.

    Returns:
        The open port, or an Err: ``no_port``, ``permission_denied``,
        ``port_busy`` or ``port_error``.
    """
    try:
        fd = os.open(device, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
    except FileNotFoundError:
        return Err("no_port", f"{device} isn't there. Is the cable plugged in?")
    except PermissionError:
        return Err("permission_denied", f"No permission to open {device}.")
    except OSError as exc:
        kind = "port_busy" if exc.errno == errno.EBUSY else "port_error"
        return Err(kind, f"Couldn't open {device}: {exc.strerror}.")
    problem = _configure(fd, baud)
    if problem is not None:
        os.close(fd)
        return problem
    return SerialPort(fd, timeout_s)


def _configure(fd: int, baud: int) -> Optional[Err]:
    speed = getattr(termios, f"B{baud}", None)
    if speed is None:
        return Err("port_error", f"{baud} baud isn't supported.")
    try:
        attrs = termios.tcgetattr(fd)
        attrs[0] = 0                                    # iflag: raw input
        attrs[1] = 0                                    # oflag: raw output
        attrs[2] = termios.CS8 | termios.CREAD | termios.CLOCAL
        attrs[3] = 0                                    # lflag: no echo, no signals
        attrs[4] = speed
        attrs[5] = speed
        cc = list(attrs[6])
        cc[termios.VMIN] = 0
        cc[termios.VTIME] = 0
        attrs[6] = cc
        termios.tcsetattr(fd, termios.TCSANOW, attrs)
        termios.tcflush(fd, termios.TCIOFLUSH)
        # Back to blocking mode now that CLOCAL is set; reads use select().
        os.set_blocking(fd, True)
    except (termios.error, OSError) as exc:
        return Err("port_error", f"Couldn't set up the port: {exc}.")
    return None
