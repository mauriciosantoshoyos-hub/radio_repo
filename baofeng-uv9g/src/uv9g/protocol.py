"""The Clone Protocol: how the app talks to the UV-9G over its cable.

The byte sequence follows CHIRP's ``baofeng_common.py`` (download and
upload) with the UV-9G's magic from ``baofeng_wp970i.py``:

* 9600 baud, 8N1. Send the 7-byte Magic, get 0x06, send 0x02, get an
  8-byte ident (starts 0xAA, ends 0xDD), send 0x06, get 0x06.
* Read: send ``"S" addr(2, big-endian) size``; get ``"X" addr size`` and
  the data; send 0x06. From the second read on, the radio sends one 0x06
  before each reply.
* Write: send ``"X" addr size`` and 16 bytes; get 0x06.

Functions here do I/O only through the Port they are given, so tests
run them against a fake radio. See spec: Clone Protocol.
"""

from __future__ import annotations

import enum
import struct
from dataclasses import dataclass
from typing import Callable, Optional, Protocol

from . import layout
from .image import Image
from .merge import merge_for_write, owned_mask
from .result import Err, Result

#: The UV-9G's "enter program mode" magic (CHIRP: MSTRING_UV9G).
MAGIC = b"\x50\xbb\xff\x20\x12\x05\x25"
ACK = b"\x06"
BAUD = 9600
TIMEOUT_S = 1.5
READ_BLOCK = 0x40
SMALL_BLOCK = 0x10
WRITE_BLOCK = 0x10
#: Pause after each block, as CHIRP does; the radio drops bytes without it.
BLOCK_PAUSE_S = 0.05
_AUX_BLOCKS = (0x1E80, 0x1EC0, 0x1F00, 0x1F40, 0x1F80, 0x1FC0)
_DROPPED_BYTE_START = 0x1FC0


class Port(Protocol):
    """What the protocol needs from a serial port (or a fake radio)."""

    def write(self, data: bytes) -> None:
        """Send bytes."""

    def read(self, size: int) -> bytes:
        """Return up to ``size`` bytes, fewer if the timeout passes."""

    def reset_input(self) -> None:
        """Throw away bytes waiting to be read."""


@dataclass(frozen=True, slots=True)
class Progress:
    """Where a radio job is.

    Attributes:
        stage: One of ``connect``, ``read``, ``backup``, ``write``, ``verify``.
        done: Blocks finished in this stage.
        total: Blocks in this stage (0 when unknown).
    """

    stage: str
    done: int
    total: int


class WriteMode(enum.Enum):
    """How a Write chooses its bytes."""

    #: Owned bits from the user's Image, every other bit from the radio.
    MERGED = "merged"
    #: All bytes from the Image (restoring a Backup of this same radio).
    EXACT = "exact"


@dataclass(frozen=True, slots=True)
class ReadResult:
    """What a Read got.

    Attributes:
        image: The radio's memory and ident.
        dropped_byte: True when the radio has the "dropped byte" quirk.
    """

    image: Image
    dropped_byte: bool


@dataclass(frozen=True, slots=True)
class WriteResult:
    """What a Write did.

    Attributes:
        backup: Where the Backup made before writing was saved.
        blocks_written: How many 16-byte blocks were sent.
        verified: True when a read-back matched what was written.
    """

    backup: str
    blocks_written: int
    verified: bool


@dataclass(frozen=True, slots=True)
class Job:
    """The outside world a radio job can touch, passed in so tests can fake it.

    Attributes:
        port: The open serial port.
        progress: Called with a Progress after each step.
        cancelled: Returns True once the user asked to stop.
        sleep: Waits a number of seconds.
    """

    port: Port
    progress: Callable[[Progress], None]
    cancelled: Callable[[], bool]
    sleep: Callable[[float], None]


def read_frame(addr: int, size: int) -> bytes:
    """Return the request for ``size`` bytes at ``addr``.

    Args:
        addr: Radio memory address.
        size: Bytes wanted.
    """
    return struct.pack(">BHB", ord("S"), addr, size)


def write_frame(addr: int, data: bytes) -> bytes:
    """Return the frame that writes ``data`` at ``addr``.

    Args:
        addr: Radio memory address.
        data: The bytes to store (16 in practice).
    """
    return struct.pack(">BHB", ord("X"), addr, len(data)) + data


def parse_reply_header(header: bytes, addr: int, size: int) -> Optional[Err]:
    """Check the 4-byte header the radio sends before a block.

    Args:
        header: The bytes received.
        addr: The address that was asked for.
        size: The size that was asked for.

    Returns:
        None when it matches, else an Err.
    """
    if len(header) != 4:
        return Err("no_response", f"The radio stopped answering at block {addr:04X}.")
    cmd, got_addr, got_size = struct.unpack(">BHB", header)
    if cmd != ord("X") or got_addr != addr or got_size != size:
        return Err("bad_reply", f"The radio sent an unexpected reply for block {addr:04X}.")
    return None


def _read_exact(port: Port, size: int) -> bytes:
    data = b""
    while len(data) < size:
        chunk = port.read(size - len(data))
        if not chunk:
            break
        data += chunk
    return data


def enter_clone_mode(job: Job) -> Result[bytes]:
    """Put the radio in Clone Mode and return its 8-byte ident.

    Args:
        job: The port and callbacks.

    Returns:
        The ident, or an Err: ``no_response`` when nothing answers,
        ``bad_reply`` when something else answers.
    """
    port = job.port
    port.reset_input()
    port.write(MAGIC)
    first = _read_exact(port, 1)
    if not first:
        return Err("no_response", "The radio didn't answer.")
    if first != ACK:
        return Err("bad_reply", "Something answered, but not like a UV-9G.")
    port.write(b"\x02")
    ident = _read_exact(port, layout.IDENT_SIZE)
    if len(ident) != layout.IDENT_SIZE or ident[:1] != b"\xaa" or ident[-1:] != b"\xdd":
        return Err("bad_reply", "The radio's ID reply wasn't what a UV-9G sends.")
    port.write(ACK)
    if _read_exact(port, 1) != ACK:
        return Err("refused", "The radio refused to start cloning.")
    return ident


def read_block(job: Job, addr: int, size: int, first: bool) -> Result[bytes]:
    """Read one block and acknowledge it.

    Args:
        job: The port and callbacks.
        addr: Radio memory address.
        size: Bytes to read.
        first: True for the first read after entering Clone Mode, which
            gets no leading 0x06.

    Returns:
        The block's bytes, or an Err.
    """
    port = job.port
    port.write(read_frame(addr, size))
    if not first and _read_exact(port, 1) != ACK:
        return Err("refused", f"The radio refused to send block {addr:04X}.")
    problem = parse_reply_header(_read_exact(port, 4), addr, size)
    if problem is not None:
        return problem
    data = _read_exact(port, size)
    if len(data) != size:
        return Err("no_response", f"The radio sent part of block {addr:04X}.")
    port.write(ACK)
    job.sleep(BLOCK_PAUSE_S)
    return data


def _read_aux(job: Job) -> Result[tuple[dict[int, bytes], bool]]:
    blocks: dict[int, bytes] = {}
    for n, addr in enumerate(_AUX_BLOCKS):
        data = read_block(job, addr, READ_BLOCK, first=(n == 0))
        if isinstance(data, Err):
            return data
        blocks[addr] = data
    # Some radios drop the byte at 0x1FCF in 0x40-byte reads (CHIRP's finding).
    dropped = blocks[0x1FC0][15:16] == b"\xff"
    return blocks, dropped


def _read_range(job: Job, start: int, end: int, size: int, stage: str,
                done: int, total: int) -> Result[tuple[bytes, int]]:
    data = b""
    for addr in range(start, end, size):
        if job.cancelled():
            return Err("cancelled", "Stopped before the read finished. Nothing was written.")
        block = read_block(job, addr, size, first=False)
        if isinstance(block, Err):
            return block
        data += block
        done += 1
        job.progress(Progress(stage, done, total))
    return data, done


def _read_whole(job: Job, stage: str) -> Result[ReadResult]:
    job.progress(Progress("connect", 0, 0))
    ident = enter_clone_mode(job)
    if isinstance(ident, Err):
        return ident
    aux = _read_aux(job)
    if isinstance(aux, Err):
        return aux
    blocks, dropped = aux
    main_blocks = 0x1E80 // READ_BLOCK
    total = main_blocks + len(_AUX_BLOCKS) + (4 if dropped else 0)
    job.progress(Progress(stage, len(_AUX_BLOCKS), total))
    main = _read_range(job, 0x0000, 0x1E80, READ_BLOCK, stage, len(_AUX_BLOCKS), total)
    if isinstance(main, Err):
        return main
    body, done = main
    aux_bytes = b"".join(blocks[a] for a in _AUX_BLOCKS)
    if dropped:
        tail = _read_range(job, _DROPPED_BYTE_START, layout.MEMORY_SIZE, SMALL_BLOCK,
                           stage, done, total)
        if isinstance(tail, Err):
            return tail
        aux_bytes = aux_bytes[:_DROPPED_BYTE_START - 0x1E80] + tail[0]
    return ReadResult(Image(body + aux_bytes, ident), dropped)


def read_radio(job: Job) -> Result[ReadResult]:
    """Read the whole radio (a Read).

    Args:
        job: The port and callbacks.

    Returns:
        The radio's Image, or an Err.
    """
    return _read_whole(job, "read")


def aux_matches(a: bytes, b: bytes) -> bool:
    """Return True when two memories agree in the Aux Area pieces CHIRP compares.

    Args:
        a: One 0x2000-byte memory.
        b: The other.
    """
    return all(a[s:e] == b[s:e] for s, e in layout.AUX_COMPARE_RANGES)


def changed_blocks(old: bytes, new: bytes,
                   ranges: tuple[tuple[int, int], ...]) -> tuple[int, ...]:
    """Return the 16-byte block addresses inside ``ranges`` that differ.

    Args:
        old: What the radio holds.
        new: What should be written.
        ranges: Address ranges that may be written, end exclusive.
    """
    return tuple(addr for start, end in ranges for addr in range(start, end, WRITE_BLOCK)
                 if old[addr:addr + WRITE_BLOCK] != new[addr:addr + WRITE_BLOCK])


def verify_reads(blocks: tuple[int, ...]) -> tuple[tuple[int, int], ...]:
    """Return the (address, size) reads that cover the written blocks.

    Below 0x1FC0 whole 0x40 blocks are read; from 0x1FC0 on 0x10 blocks,
    which avoids the dropped-byte quirk.

    Args:
        blocks: Written 16-byte block addresses, ascending.
    """
    reads: list[tuple[int, int]] = []
    for addr in blocks:
        size = SMALL_BLOCK if addr >= _DROPPED_BYTE_START else READ_BLOCK
        start = addr - addr % size
        if (start, size) not in reads:
            reads.append((start, size))
    return tuple(reads)


def plan_write(edited: Image, radio: Image, mode: WriteMode) -> Result[bytes]:
    """Return the full memory that should be on the radio after a Write.

    Args:
        edited: The user's Image.
        radio: What the radio holds now.
        mode: Merged or Exact.

    Returns:
        The target memory, or ``Err("aux_mismatch")`` when an Exact write
        would put another radio's calibration on this one.
    """
    if mode is WriteMode.EXACT:
        if not aux_matches(edited.memory, radio.memory):
            return Err("aux_mismatch",
                       "This backup came from a different radio (its calibration differs). "
                       "Nothing was written.")
        return edited.memory
    return merge_for_write(edited.memory, radio.memory, owned_mask())


def _write_blocks(job: Job, target: bytes, blocks: tuple[int, ...], backup: str) -> Optional[Err]:
    for n, addr in enumerate(blocks):
        if job.cancelled():
            return Err("cancelled_partial",
                       f"Stopped after {n} of {len(blocks)} blocks. The radio is partly written. "
                       f"Restore the backup {backup} to undo.")
        job.port.write(write_frame(addr, target[addr:addr + WRITE_BLOCK]))
        job.sleep(BLOCK_PAUSE_S)
        if _read_exact(job.port, 1) != ACK:
            return Err("write_failed",
                       f"The radio didn't accept block {addr:04X} ({n} of {len(blocks)} done). "
                       f"Restore the backup {backup} to undo.")
        job.progress(Progress("write", n + 1, len(blocks)))
    return None


def _verify(job: Job, target: bytes, blocks: tuple[int, ...], backup: str) -> Optional[Err]:
    reads = verify_reads(blocks)
    for n, (addr, size) in enumerate(reads):
        data = read_block(job, addr, size, first=False)
        if isinstance(data, Err):
            return Err("verify_failed", f"Writing finished, but checking it failed: {data.detail}")
        if data != target[addr:addr + size]:
            return Err("verify_failed",
                       f"The radio holds different bytes at {addr:04X} than were written. "
                       f"Restore the backup {backup} if it misbehaves.")
        job.progress(Progress("verify", n + 1, len(reads)))
    return None


def write_radio(job: Job, edited: Image, mode: WriteMode,
                save_backup: Callable[[Image], Result[str]], verify: bool) -> Result[WriteResult]:
    """Write an Image to the radio, after saving a Backup of the radio.

    Steps: enter Clone Mode, read the whole radio, save it with
    ``save_backup`` (stop if that fails), work out the target memory,
    write only the 16-byte blocks that differ, then read them back.

    Args:
        job: The port and callbacks.
        edited: The user's Image.
        mode: Merged (normal) or Exact (restoring a Backup).
        save_backup: Saves the radio's Image and returns the file name.
        verify: Read the written blocks back and compare.

    Returns:
        What was done, or an Err. Errs before writing say nothing was written.
    """
    before = _read_whole(job, "read")
    if isinstance(before, Err):
        return before
    job.progress(Progress("backup", 0, 1))
    saved = save_backup(before.image)
    if isinstance(saved, Err):
        return Err("backup_failed", f"Couldn't save a backup, so nothing was written: {saved.detail}")
    target = plan_write(edited, before.image, mode)
    if isinstance(target, Err):
        return target
    blocks = changed_blocks(before.image.memory, target, layout.FULL_WRITE_RANGES)
    problem = _write_blocks(job, target, blocks, saved)
    if problem is not None:
        return problem
    if verify and blocks:
        failed = _verify(job, target, blocks, saved)
        if failed is not None:
            return failed
    return WriteResult(saved, len(blocks), verify and bool(blocks))
