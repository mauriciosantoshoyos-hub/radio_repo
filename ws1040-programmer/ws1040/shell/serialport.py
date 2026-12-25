"""The USB serial port on Linux, through termios (no extra libraries; see spec: Connection).

The scanner talks 115200 baud, 8N1, no flow control, with DTR and RTS raised.
"""

from __future__ import annotations

import errno
import fcntl
import glob
import os
import select
import struct
import termios
from dataclasses import dataclass
from typing import Protocol

from ws1040.core.result import Err, Result

#: What the window says when the cable is pulled out while the port is open.
UNPLUGGED = "The cable was unplugged. Plug it back in, pick the port in the toolbar and try again."

# Errors the kernel gives once a USB serial device has gone away.
_GONE = frozenset({errno.EIO, errno.ENXIO, errno.ENODEV, errno.EBADF})


class CableUnplugged(OSError):
    """The USB cable was pulled out while the port was open (see spec: Connection)."""


def means_unplugged(exc: OSError) -> bool:
    """Return True when a port error means the device went away (cable pulled out).

    Args:
        exc: The error a port operation raised.
    """
    return isinstance(exc, CableUnplugged) or exc.errno in _GONE


def _gone(exc: OSError) -> OSError:
    """Return CableUnplugged for an error that means the device vanished, else the error itself.

    Args:
        exc: The error a port operation raised.
    """
    return CableUnplugged(exc.errno, UNPLUGGED) if exc.errno in _GONE else exc


class Port(Protocol):
    """What the transfers need from a serial port. Tests pass a fake scanner."""

    def write(self, data: bytes) -> None:
        """Send bytes, blocking until they are handed to the driver."""

    def read(self, size: int, timeout: float) -> bytes:
        """Return up to size bytes, waiting at most timeout seconds for the first."""

    def flush_input(self) -> None:
        """Drop anything received but not read yet."""


class OpenPort(Port, Protocol):
    """A Port the caller opened and must close."""

    def close(self) -> None:
        """Close the port; safe to call twice."""


@dataclass(frozen=True, slots=True)
class PortInfo:
    """A serial port the person can pick.

    Attributes:
        path: The device path to open, such as /dev/ttyUSB0.
        label: What the picker shows, including the adapter's name when known.
    """

    path: str
    label: str


def list_ports() -> tuple[PortInfo, ...]:
    """Return USB serial ports, named by their /dev/serial/by-id links when there are any."""
    names: dict[str, str] = {}
    for link in sorted(glob.glob("/dev/serial/by-id/*")):
        target = os.path.realpath(link)
        names[target] = os.path.basename(link).removeprefix("usb-").split("-if")[0].replace("_", " ")
    paths = sorted(set(glob.glob("/dev/ttyUSB*") + glob.glob("/dev/ttyACM*")) | set(names))
    return tuple(PortInfo(p, f"{p}  ({names[p]})" if p in names else p) for p in paths)


class SerialPort:
    """An open serial port. Small and stateful on purpose: it owns one file descriptor."""

    def __init__(self, fd: int, path: str) -> None:
        """Wrap an already configured descriptor.

        Args:
            fd: The open descriptor.
            path: The device path, for messages.
        """
        self._fd = fd
        self.path = path

    @staticmethod
    def open(path: str) -> Result["SerialPort"]:
        """Open and configure a port for the scanner.

        Args:
            path: Device path such as /dev/ttyUSB0.

        Returns:
            The port, or an Err of kind ``permission``, ``busy`` or ``open_failed``.
        """
        try:
            fd = os.open(path, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
        except PermissionError:
            return Err(
                "permission",
                f"No permission to open {path}. Add your user to the dialout group "
                "(on Guix: supplementary-groups in your system configuration), then log in again.",
            )
        except OSError as exc:
            return Err("open_failed", f"Could not open {path}: {exc.strerror}.")
        try:
            fcntl.ioctl(fd, termios.TIOCEXCL)  # keep other programs from sharing the port
            attrs = termios.tcgetattr(fd)
            attrs[0] = 0  # iflag: raw
            attrs[1] = 0  # oflag: raw
            attrs[2] = termios.CS8 | termios.CREAD | termios.CLOCAL
            attrs[3] = 0  # lflag: no echo, no canonical mode
            attrs[4] = attrs[5] = termios.B115200
            attrs[6][termios.VMIN] = 0
            attrs[6][termios.VTIME] = 0
            termios.tcsetattr(fd, termios.TCSANOW, attrs)
            bits = struct.pack("I", termios.TIOCM_DTR | termios.TIOCM_RTS)
            fcntl.ioctl(fd, termios.TIOCMBIS, bits)
            termios.tcflush(fd, termios.TCIOFLUSH)
        except OSError as exc:
            os.close(fd)
            kind = "busy" if exc.errno == errno.EBUSY else "open_failed"
            return Err(kind, f"Could not set up {path}: {exc.strerror}.")
        return SerialPort(fd, path)

    def write(self, data: bytes) -> None:
        """Send bytes, waiting while the driver's buffer is full.

        Args:
            data: Bytes to send.
        """
        view = memoryview(data)
        try:
            while view:
                select.select([], [self._fd], [], 1.0)
                try:
                    sent = os.write(self._fd, view)
                except BlockingIOError:
                    continue
                view = view[sent:]
            termios.tcdrain(self._fd)
        except (OSError, termios.error, ValueError) as exc:
            raise self._as_os_error(exc) from exc

    def read(self, size: int, timeout: float) -> bytes:
        """Return up to size bytes, waiting at most timeout seconds for the first.

        Args:
            size: The most bytes wanted.
            timeout: Seconds to wait; an empty result means nothing arrived.
        """
        try:
            ready, _, _ = select.select([self._fd], [], [], timeout)
            if not ready:
                return b""
            data = os.read(self._fd, size)
        except BlockingIOError:
            return b""
        except (OSError, ValueError) as exc:
            raise self._as_os_error(exc) from exc
        if not data:
            # select says readable but nothing comes: the device hung up (unplugged).
            raise CableUnplugged(errno.EIO, UNPLUGGED)
        return data

    def flush_input(self) -> None:
        """Drop unread input."""
        try:
            termios.tcflush(self._fd, termios.TCIFLUSH)
        except (termios.error, ValueError) as exc:
            raise self._as_os_error(exc) from exc

    @staticmethod
    def _as_os_error(exc: BaseException) -> OSError:
        """Return the OSError to raise for a failed port operation.

        Args:
            exc: What the operation raised; termios.error carries (errno, text), and a
                closed descriptor (-1) makes select raise ValueError.
        """
        if isinstance(exc, OSError):
            return _gone(exc)
        if isinstance(exc, termios.error) and exc.args and isinstance(exc.args[0], int):
            return _gone(OSError(exc.args[0], str(exc.args[-1])))
        return CableUnplugged(errno.EBADF, UNPLUGGED)

    def close(self) -> None:
        """Close the port; safe to call twice."""
        if self._fd >= 0:
            os.close(self._fd)
            self._fd = -1
