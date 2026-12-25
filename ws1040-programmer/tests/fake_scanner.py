"""A fake WS1040 on the end of a serial port, speaking the documented protocol.

It is built from the protocol notes, not from a real scanner, so passing tests
show the app follows the documented protocol, not that a real WS1040 agrees.
"""

from __future__ import annotations

from ws1040.core import vscanner, wire
from ws1040.core.vscanner import FOLDER_COUNT, HEADER_LEN


class FakeScanner:
    """Implements the shell's Port protocol."""

    def __init__(self, image: bytes, silent: bool = False, corrupt_write: bool = False) -> None:
        """Start with a memory image.

        Args:
            image: The scanner's memory.
            silent: True to never answer (a missing cable).
            corrupt_write: True to store one wrong byte on upload (a bad write).
        """
        self.memory = image
        self.silent = silent
        self.corrupt_write = corrupt_write
        self.folders: dict[int, bytes] = {}
        self.out = bytearray()
        self.pending = bytearray()
        self.mode = ""
        self.vs = False
        self.receive: bytearray | None = None
        self.vs_write: tuple[int, int] | None = None
        self.keys: list[int] = []
        self.uploads = 0
        self.downloads = 0

    # Port protocol ---------------------------------------------------------
    def write(self, data: bytes) -> None:
        self.pending += data
        self._process()

    def read(self, size: int, timeout: float) -> bytes:
        chunk = bytes(self.out[:size])
        del self.out[:size]
        return chunk

    def flush_input(self) -> None:
        self.out.clear()

    # Behaviour --------------------------------------------------------------
    def _send(self, data: bytes) -> None:
        if not self.silent:
            self.out += data

    def _process(self) -> None:
        while self.pending:
            if self.receive is not None:
                self._take_upload()
                return
            if self.vs_write is not None:
                if not self._take_folder():
                    return
                continue
            first = self.pending[0]
            if first == wire.STX:
                if not self._take_frame():
                    return
            elif first == 0x45 and self.mode == "send":
                del self.pending[0]
                self.downloads += 1
                self._send(wire.image_to_stream(self.memory))
                self.mode = ""
            elif first == wire.ENQ and self.vs:
                del self.pending[0]
                self._send(bytes((wire.ACK,)))
            else:
                del self.pending[0]

    def _take_frame(self) -> bool:
        if len(self.pending) < 2:
            return False
        code = self.pending[1]
        sizes = {0x41: 4, 0x4C: 4, 0x4B: 5, 0x43: 5, 0x50: 5, 0x5A: 5, 0x52: 9, 0x57: 7, 0x45: 5}
        size = sizes.get(code, 1)
        if len(self.pending) < size:
            return False
        raw = bytes(self.pending[:size])
        del self.pending[:size]
        data = raw[2:-2]
        if code == 0x41:
            status = bytes((1, 0x03, 0x10, 0x02, 0x72, 0x01, 0, 0, 0, 255, 15)) + (154_430_000).to_bytes(4, "little") + b"\x01"
            self._send(wire.frame(0x41, status))
        elif code == 0x4C:
            text = b"  Scanning... ".ljust(16) + b"Fire Dispatch".ljust(16) + b"154.4300".ljust(16) + b"Hold  Pri   Menu"
            self._send(wire.frame(0x4C, text + bytes((0x13, 0x41))))
        elif code == 0x4B:
            self.keys.append(data[0])
        elif code == 0x50:
            self.mode = "send" if data == b"\x01" else ""
            if data == b"\x03":
                self.receive = bytearray()
                self._send(wire.READY)
        elif code == 0x5A:
            self.vs = data == b"\x01"
        elif code == 0x52 and self.vs:
            self._folder_read(data[0] - 0x30, int.from_bytes(data[1:3], "big"), int.from_bytes(data[3:5], "big"))
        elif code == 0x57 and self.vs:
            self.vs_write = (data[0] - 0x30, int.from_bytes(data[1:3], "big"))
            self._send(bytes((wire.ACK,)))
        elif code == 0x45 and self.vs:
            self.folders.pop(data[0] - 0x30, None)
            self._send(bytes((wire.ACK,)))
        return True

    def _folder_read(self, n: int, address: int, length: int) -> None:
        if not 0 <= n < FOLDER_COUNT:
            return
        stored = self.folders.get(n, b"\xff" * vscanner.FOLDER_LEN)
        chunk = stored[address : address + length].ljust(length, b"\xff")
        self._send(bytes((wire.ACK,)) + wire.data_frame(chunk))

    def _take_folder(self) -> bool:
        assert self.vs_write is not None
        n, length = self.vs_write
        if len(self.pending) < length + 3:
            return False
        payload = wire.parse_data_frame(bytes(self.pending[: length + 3]), length)
        del self.pending[: length + 3]
        self.vs_write = None
        if isinstance(payload, bytes) and len(payload) >= HEADER_LEN:
            self.folders[n] = payload
            self._send(bytes((wire.ACK,)))
        return True

    def _take_upload(self) -> None:
        assert self.receive is not None
        self.receive += self.pending
        self.pending.clear()
        if len(self.receive) >= wire.STREAM_SIZE:
            image = wire.stream_to_image(bytes(self.receive))
            self.receive = None
            if isinstance(image, bytes):
                if self.corrupt_write:
                    image = image[:0x2000] + bytes(((image[0x2000] + 1) & 0xFF,)) + image[0x2001:]
                self.memory = image
                self.uploads += 1
