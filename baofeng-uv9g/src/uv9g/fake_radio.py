"""A Fake Radio that speaks the Clone Protocol, for tests and Demo Mode.

It behaves the way CHIRP's code expects a UV-9G to behave. It is a
stateful shell object on purpose: it stands in for a device.
See spec: Demo Mode, and Tests.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass, field
from typing import Optional

from . import layout
from .protocol import ACK, MAGIC


@dataclass
class FakeRadio:
    """An in-memory radio. Implements the `uv9g.protocol.Port` interface.

    Attributes:
        memory: The radio's 0x2000 bytes; writes change it.
        ident: The 8-byte ident it sends.
        dropped_byte: Imitate radios that drop the byte at 0x1FCF in 0x40 reads.
        ack_each_request: Imitate the other way the leading 0x06 could work:
            sent per read request instead of in answer to the PC's 0x06.
        silent: Never answer, like a radio that is off.
        refuse_write_at: Refuse a write to this address.
        corrupt_write_at: Store wrong bytes for a write to this address.
        writes: Addresses written, in order.
        reads: (address, size) reads, in order.
    """

    memory: bytearray
    ident: bytes = b"\xaa\x44\x46\x04\x00\x04\x70\xdd"
    dropped_byte: bool = False
    ack_each_request: bool = False
    silent: bool = False
    refuse_write_at: Optional[int] = None
    corrupt_write_at: Optional[int] = None
    writes: list[int] = field(default_factory=list)
    reads: list[tuple[int, int]] = field(default_factory=list)
    _inbox: bytes = b""
    _outbox: bytes = b""
    _stage: str = "idle"
    _reads_done: int = 0

    def write(self, data: bytes) -> None:
        """Take bytes the PC sent and answer them."""
        if self.silent:
            return
        self._inbox += data
        self._process()

    def read(self, size: int) -> bytes:
        """Return up to ``size`` answer bytes; empty means a timeout."""
        out, self._outbox = self._outbox[:size], self._outbox[size:]
        return out

    def reset_input(self) -> None:
        """Throw away answers the PC hasn't read."""
        self._outbox = b""

    def _process(self) -> None:
        while self._step():
            pass

    def _step(self) -> bool:
        box = self._inbox
        if self._stage == "idle":
            if len(box) >= len(MAGIC):
                if box[:len(MAGIC)] == MAGIC:
                    self._stage, self._outbox = "magic", self._outbox + ACK
                self._inbox = box[len(MAGIC):]
                return True
            return False
        if self._stage == "magic":
            if box[:1] == b"\x02":
                self._stage, self._outbox, self._inbox = "ident", self._outbox + self.ident, box[1:]
                return True
            return False
        if self._stage == "ident":
            if box[:1] == ACK:
                self._stage, self._outbox, self._inbox = "clone", self._outbox + ACK, box[1:]
                return True
            return False
        return self._clone_step(box)

    def _clone_step(self, box: bytes) -> bool:
        if not box:
            return False
        if box.startswith(MAGIC):
            # A new session after a power cycle; the Demo Radio skips the power cycle.
            self._stage, self._reads_done = "idle", 0
            return True
        if box[:1] == ACK:
            self._inbox = box[1:]
            if not self.ack_each_request:
                self._outbox += ACK
            return True
        if box[:1] == b"S" and len(box) >= 4:
            _, addr, size = struct.unpack(">BHB", box[:4])
            self._inbox = box[4:]
            if self.ack_each_request and self._reads_done > 0:
                self._outbox += ACK
            self._reads_done += 1
            self.reads.append((addr, size))
            self._outbox += box[:0] + struct.pack(">BHB", ord("X"), addr, size) + self._block(addr, size)
            return True
        if box[:1] == b"X" and len(box) >= 4:
            _, addr, size = struct.unpack(">BHB", box[:4])
            if len(box) < 4 + size:
                return False
            data = box[4:4 + size]
            self._inbox = box[4 + size:]
            if addr == self.refuse_write_at:
                self._outbox += b"\x15"
                return True
            stored = bytes(b ^ 0xFF for b in data) if addr == self.corrupt_write_at else data
            self.memory[addr:addr + size] = stored
            self.writes.append(addr)
            self._outbox += ACK
            return True
        self._inbox = box[1:]
        return True

    def _block(self, addr: int, size: int) -> bytes:
        data = bytes(self.memory[addr:addr + size])
        if self.dropped_byte and size == 0x40 and addr <= 0x1FCF < addr + size:
            cut = 0x1FCF - addr
            data = (data[:cut] + b"\xff" + data[cut + 1:] + b"\x80")[:size]
        return data


def demo_radio(memory: bytes) -> FakeRadio:
    """Return a Fake Radio holding a copy of ``memory``.

    Args:
        memory: 0x2000 bytes to start with.
    """
    assert len(memory) == layout.MEMORY_SIZE
    return FakeRadio(bytearray(memory))
