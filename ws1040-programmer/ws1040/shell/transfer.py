"""Talking to the scanner: read memory, write memory, remote control, V-Scanner folders.

The steps and pauses are fixed by the scanner (see spec: Protocol). Every
function takes the port, a sleep function and a progress callback as
parameters, so tests run them against a fake scanner with no waiting.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable

from ws1040.core import panel, remote, vscanner, wire
from ws1040.core.files import stamped_name
from ws1040.core.image import checksum_ok, validate_image
from ws1040.core.objects import real_differences
from ws1040.core.result import Err, Result
from ws1040.shell.serialport import Port

Sleep = Callable[[float], None]
Progress = Callable[[int, int], None]
Stage = Callable[[str], None]

COMMAND_GAP = 0.11  # seconds between the C, P and E steps
BLOCK_GAP = 0.05  # seconds between upload blocks (the scanner writes flash)
SETTLE = 8.0  # seconds the scanner needs after a transfer before the next one
READY_WAIT = 2.5  # seconds to wait for E before giving up on an upload
IDLE_LIMIT = 3.0  # seconds of silence that end a download


def _ignore(_done: int, _total: int) -> None:
    """Progress callback that shows nothing."""


def read_stream(port: Port, total: int, progress: Progress, idle: float = IDLE_LIMIT) -> bytes:
    """Read a block stream until it is complete or the scanner goes quiet.

    Args:
        port: The open port.
        total: Bytes expected after the first 55 55.
        progress: Called with (blocks received, blocks expected).
        idle: Seconds of silence that end the read.
    """
    buffer = b""
    while True:
        chunk = port.read(4096, idle)
        if not chunk:
            return buffer
        buffer += chunk
        start = buffer.find(wire.BLOCK_SYNC)
        got = len(buffer) - start if start >= 0 else 0
        progress(min(got // wire.BLOCK_SIZE, wire.BLOCK_COUNT), wire.BLOCK_COUNT)
        if got >= total:
            return buffer


def download(port: Port, sleep: Sleep, progress: Progress = _ignore) -> Result[bytes]:
    """Read the scanner's whole memory. Reading never changes the scanner.

    Args:
        port: The open port.
        sleep: Pauses between steps (time.sleep in the app).
        progress: Called with (blocks received, 511).

    Returns:
        The image, or an Err (``no_data`` when nothing arrived).
    """
    port.flush_input()
    c, p, e = wire.download_commands()
    port.write(c)
    sleep(COMMAND_GAP)
    port.write(p)
    sleep(COMMAND_GAP)
    port.write(e)
    stream = read_stream(port, wire.STREAM_SIZE, progress)
    if not stream:
        return Err(
            "no_data",
            "The scanner sent nothing. Check that it is on its normal scan or hold screen "
            "(not the Clone menu), and wait 10 seconds after an earlier transfer.",
        )
    return wire.stream_to_image(stream)


def upload(port: Port, image: bytes, sleep: Sleep, progress: Progress = _ignore) -> Result[None]:
    """Write a whole image into the scanner's memory. Use safe_write(), which backs up first.

    Args:
        port: The open port.
        image: The image to write.
        sleep: Pauses between blocks.
        progress: Called with (blocks sent, 511).
    """
    port.flush_input()
    c, p = wire.upload_commands()
    port.write(c)
    sleep(COMMAND_GAP)
    port.write(p)
    seen = b""
    deadline = time.monotonic() + READY_WAIT
    while wire.READY not in seen and time.monotonic() < deadline:
        seen += port.read(16, 0.2)
    if wire.READY not in seen:
        return Err("not_ready", "The scanner did not get ready to receive. Nothing was written.")
    blocks = wire.image_to_blocks(image)
    for n, block in enumerate(blocks, start=1):
        port.write(block)
        sleep(BLOCK_GAP)
        progress(n, len(blocks))
    return None


@dataclass(frozen=True, slots=True)
class WriteReport:
    """How a safe write ended.

    Attributes:
        backup: Where the scanner's previous memory was saved.
        verified: True when the read-back matched byte for byte.
    """

    backup: Path
    verified: bool


def save_backup(folder: Path, image: bytes, now: Callable[[], datetime]) -> Result[Path]:
    """Save an image into the backup folder under a timestamp-first name.

    Args:
        folder: The backup folder (created when missing).
        image: The image to keep.
        now: Returns the local time (a datetime) for the name.
    """
    moment = now()
    try:
        folder.mkdir(parents=True, exist_ok=True)
        taken = frozenset(p.name for p in folder.iterdir())
        path = folder / stamped_name(moment, "ws1040-backup.img", taken)
        tmp = path.with_suffix(".part")
        tmp.write_bytes(image)
        tmp.replace(path)  # atomic: a crash never leaves half a backup under the real name
    except OSError as exc:
        return Err("backup_failed", f"Could not save the backup in {folder}: {exc.strerror}.")
    return path


def safe_write(
    port: Port,
    image: bytes,
    backup_folder: Path,
    sleep: Sleep,
    stage: Stage,
    progress: Progress,
    now: Callable[[], datetime],
) -> Result[WriteReport]:
    """Back up the scanner, write the image, then read it back and compare.

    Nothing is written unless the backup was read and saved first (see spec: Safe write).

    Args:
        port: The open port.
        image: The image to write; it must be valid with a correct checksum.
        backup_folder: Where the backup goes.
        sleep: Pauses (time.sleep in the app).
        stage: Called with a short sentence as each step starts.
        progress: Called with (blocks done, 511) within each step.
        now: Returns the local time, for the backup's name.
    """
    checked = validate_image(image)
    if isinstance(checked, Err):
        return checked
    if not checksum_ok(image):
        return Err("bad_checksum", "The image's settings checksum is wrong, so it was not written.")
    stage("Reading the scanner for a backup")
    before = download(port, sleep, progress)
    if isinstance(before, Err):
        return Err(before.kind, f"Backup failed, so nothing was written. {before.msg}")
    backup = save_backup(backup_folder, before, now)
    if isinstance(backup, Err):
        return backup
    stage("Waiting for the scanner")
    sleep(SETTLE)
    stage("Writing to the scanner")
    sent = upload(port, image, sleep, progress)
    if isinstance(sent, Err):
        return sent
    stage("Waiting for the scanner to save")
    sleep(SETTLE)
    stage("Reading back to check")
    after = download(port, sleep, progress)
    if isinstance(after, Err):
        return Err("unverified", f"The write finished but could not be checked. {after.msg} Backup: {backup}")
    differ = real_differences(image, after)
    if differ:
        return Err(
            "verify_failed",
            f"{len(differ)} bytes read back differently (first at 0x{differ[0]:04X}). "
            f"Write your backup back before going on: {backup}",
        )
    return WriteReport(backup, True)


# ---- remote control -------------------------------------------------------------


def poll(port: Port) -> tuple[remote.Status | None, remote.Screen | None]:
    """Ask for status and screen once.

    Args:
        port: The open port.

    Returns:
        Whatever answered in time; None for a part that did not.
    """
    port.write(remote.status_request())
    status = remote.find_status(_collect(port, remote.STATUS_LEN + 4, 0.3))
    port.write(remote.screen_request())
    screen = remote.find_screen(_collect(port, remote.SCREEN_LEN + 4, 0.3))
    return status, screen


def _collect(port: Port, size: int, timeout: float) -> bytes:
    """Read until size bytes arrived or timeout passed.

    Args:
        port: The open port.
        size: Bytes wanted.
        timeout: Seconds in all.
    """
    buffer = b""
    deadline = time.monotonic() + timeout
    while len(buffer) < size and time.monotonic() < deadline:
        buffer += port.read(size - len(buffer), max(0.0, deadline - time.monotonic()))
    return buffer


def ping(port: Port) -> Result[remote.Status]:
    """Check that the scanner answers, without changing anything.

    Args:
        port: The open port.
    """
    status, _ = poll(port)
    if status is None:
        return Err("no_reply", "The scanner did not answer. Is it on, and is the cable a crossover?")
    return status


def press(port: Port, key: str) -> None:
    """Press one of the scanner's keys.

    Args:
        port: The open port.
        key: A name from remote.KEYS.
    """
    port.write(remote.key_command(remote.KEYS[key]))


def press_sequence(port: Port, keys: tuple[str, ...], sleep: Sleep) -> None:
    """Press several keys in order, with the gaps the scanner needs.

    Args:
        port: The open port.
        keys: Names from remote.KEYS, such as ("FUNC", "WX").
        sleep: Pauses between keys (time.sleep in the app).
    """
    for key in keys:
        press(port, key)
        sleep(panel.gap_after(key))


# ---- V-Scanner folders --------------------------------------------------------------


def _expect_ack(port: Port, timeout: float) -> bool:
    """Return True when an ACK arrives in time.

    Args:
        port: The open port.
        timeout: Seconds to wait.
    """
    return bytes((wire.ACK,)) in _collect(port, 1, timeout)


def vs_enter(port: Port, sleep: Sleep) -> Result[None]:
    """Open V-Scanner mode, retrying while the scanner is still busy.

    Args:
        port: The open port.
        sleep: Pauses between tries.
    """
    c, z, enq = vscanner.enter_commands()
    port.flush_input()
    port.write(c)
    sleep(COMMAND_GAP)
    for _ in range(12):
        port.write(z)
        sleep(COMMAND_GAP)
        port.write(enq)
        if _expect_ack(port, 1.0):
            return None
        sleep(0.2)
    return Err("no_reply", "The scanner did not open its V-Scanner folders.")


def vs_leave(port: Port) -> None:
    """Leave V-Scanner mode.

    Args:
        port: The open port.
    """
    port.write(vscanner.leave_command())


def vs_read(port: Port, n: int, address: int, length: int, timeout: float) -> Result[bytes]:
    """Read bytes from a folder (V-Scanner mode must be open).

    Args:
        port: The open port.
        n: Folder 0..20.
        address: Where to start.
        length: How many bytes.
        timeout: Seconds allowed for the whole reply.
    """
    port.write(vscanner.read_command(n, address, length))
    reply = _collect(port, length + 4, timeout)
    start = reply.find(bytes((wire.ACK, wire.STX)))
    if start < 0:
        return Err("no_reply", f"Folder {n:02d} did not answer.")
    data = wire.parse_data_frame(reply[start + 1 :], length)
    if not isinstance(data, Err):
        port.write(bytes((wire.ACK,)))
    return data


def vs_list(port: Port, sleep: Sleep, progress: Progress = _ignore) -> Result[tuple[vscanner.FolderInfo, ...]]:
    """Return what each of the 21 folders holds.

    Args:
        port: The open port.
        sleep: Pauses.
        progress: Called with (folders read, 21).
    """
    opened = vs_enter(port, sleep)
    if isinstance(opened, Err):
        return opened
    found: list[vscanner.FolderInfo] = []
    for n in range(vscanner.FOLDER_COUNT):
        header = vs_read(port, n, 0, vscanner.HEADER_LEN, 1.0)
        if isinstance(header, Err):
            vs_leave(port)
            return header
        found.append(vscanner.parse_header(n, header))
        progress(n + 1, vscanner.FOLDER_COUNT)
    vs_leave(port)
    return tuple(found)


def vs_download(port: Port, n: int, sleep: Sleep) -> Result[bytes]:
    """Read one folder and rebuild an image from it.

    Args:
        port: The open port.
        n: Folder 0..20.
        sleep: Pauses.
    """
    opened = vs_enter(port, sleep)
    if isinstance(opened, Err):
        return opened
    data = vs_read(port, n, 0, vscanner.FOLDER_LEN, 15.0)
    vs_leave(port)
    return data if isinstance(data, Err) else vscanner.folder_to_image(data)


def vs_upload(port: Port, n: int, image: bytes, name: str, sleep: Sleep) -> Result[None]:
    """Write an image into a folder. Main memory is not touched.

    Args:
        port: The open port.
        n: Folder 0..20.
        image: The image to store.
        name: The folder's name.
        sleep: Pauses.
    """
    payload = vscanner.image_to_folder(image, name)
    if isinstance(payload, Err):
        return payload
    opened = vs_enter(port, sleep)
    if isinstance(opened, Err):
        return opened
    port.write(vscanner.write_command(n, len(payload)))
    if not _expect_ack(port, 2.0):
        vs_leave(port)
        return Err("no_reply", f"Folder {n:02d} did not accept the write.")
    port.write(wire.data_frame(payload))
    ok = _expect_ack(port, 10.0)
    vs_leave(port)
    return None if ok else Err("unverified", f"Folder {n:02d} did not confirm the write.")


def vs_erase(port: Port, n: int, sleep: Sleep) -> Result[None]:
    """Erase one folder.

    Args:
        port: The open port.
        n: Folder 0..20.
        sleep: Pauses.
    """
    opened = vs_enter(port, sleep)
    if isinstance(opened, Err):
        return opened
    port.write(vscanner.erase_command(n))
    ok = _expect_ack(port, 3.0)
    vs_leave(port)
    return None if ok else Err("no_reply", f"Folder {n:02d} did not confirm the erase.")
