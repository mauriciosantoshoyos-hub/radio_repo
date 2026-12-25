"""Bytes on the wire: command frames and the 128-byte memory blocks (see spec: Protocol).

Everything here builds or parses bytes; the shell does the sending.
"""

from __future__ import annotations

from dataclasses import dataclass

from ws1040.core.image import IMAGE_SIZE, validate_image
from ws1040.core.result import Err, Result

STX = 0x02
ETX = 0x03
ENQ = 0x05
ACK = 0x06

BLOCK_DATA = 128
BLOCK_COUNT = IMAGE_SIZE // BLOCK_DATA  # 511
BLOCK_SIZE = BLOCK_DATA + 4  # 55 55 | data | check (BE)
STREAM_SIZE = BLOCK_COUNT * BLOCK_SIZE  # 67,452: also the PSREdit500 .bin size
BLOCK_SYNC = b"\x55\x55"

READY = b"E"  # the scanner's "ready to receive", and the PC's "start sending"


def frame(code: int, data: bytes = b"") -> bytes:
    """Return a command frame: STX code data ETX sum.

    Args:
        code: The command letter, such as ord("A") for Get Status.
        data: The command's data bytes.

    Returns:
        The frame. The sum covers code, data and ETX, not STX.
    """
    return bytes((STX, code)) + data + bytes((ETX, (code + sum(data) + ETX) & 0xFF))


def data_frame(data: bytes) -> bytes:
    """Return a bare data frame (no code byte), as V-Scanner writes use.

    Args:
        data: The payload.
    """
    return bytes((STX,)) + data + bytes((ETX, (sum(data) + ETX) & 0xFF))


def download_commands() -> tuple[bytes, bytes, bytes]:
    """Return the three sends that make the scanner send its memory.

    Returns:
        The C 00 frame, the P 01 frame and the raw E, in order; the shell waits
        about 110 ms between them.
    """
    return frame(ord("C"), b"\x00"), frame(ord("P"), b"\x01"), READY


def upload_commands() -> tuple[bytes, bytes]:
    """Return the two sends that make the scanner ready to receive memory.

    Returns:
        The C 00 frame and the P 03 frame; the scanner answers E when ready.
    """
    return frame(ord("C"), b"\x00"), frame(ord("P"), b"\x03")


def block_check(data: bytes) -> int:
    """Return the check word of one block's data.

    Args:
        data: 128 data bytes.
    """
    return (0xFFFF - sum(data)) & 0xFFFF


def encode_block(data: bytes) -> bytes:
    """Return one framed block: 55 55, the data, then the check big-endian.

    Args:
        data: Exactly 128 data bytes.
    """
    check = block_check(data)
    return BLOCK_SYNC + data + bytes((check >> 8, check & 0xFF))


def image_to_blocks(image: bytes) -> tuple[bytes, ...]:
    """Split an image into its 511 framed blocks, in sending order.

    Args:
        image: A whole memory image.
    """
    return tuple(
        encode_block(image[i * BLOCK_DATA : (i + 1) * BLOCK_DATA]) for i in range(BLOCK_COUNT)
    )


def image_to_stream(image: bytes) -> bytes:
    """Return the raw block stream (the PSREdit500 .bin layout) for an image.

    Args:
        image: A whole memory image.
    """
    return b"".join(image_to_blocks(image))


def stream_to_image(stream: bytes) -> Result[bytes]:
    """Rebuild an image from a raw block stream, checking every block.

    Args:
        stream: The bytes received during a download, or a .bin file. Bytes
            before the first block's 55 55 are skipped.

    Returns:
        The image, or an Err of kind ``short_stream``, ``bad_block`` or ``bad_check``.
    """
    start = stream.find(BLOCK_SYNC)
    body = stream[start:] if start >= 0 else b""
    if len(body) < STREAM_SIZE:
        return Err(
            "short_stream",
            f"Only {len(body) // BLOCK_SIZE} of {BLOCK_COUNT} memory blocks arrived.",
        )
    chunks: list[bytes] = []
    for n in range(BLOCK_COUNT):
        block = body[n * BLOCK_SIZE : (n + 1) * BLOCK_SIZE]
        if block[:2] != BLOCK_SYNC:
            return Err("bad_block", f"Block {n + 1} is not framed as expected.")
        data = block[2:-2]
        if (block[-2] << 8 | block[-1]) != block_check(data):
            return Err("bad_check", f"Block {n + 1} failed its check; the cable may be loose.")
        chunks.append(data)
    return validate_image(b"".join(chunks))


@dataclass(frozen=True, slots=True)
class Reply:
    """A parsed reply frame.

    Attributes:
        code: The reply's command letter.
        data: The bytes between the code and ETX.
    """

    code: int
    data: bytes


def find_reply(buffer: bytes, code: int, length: int) -> Reply | None:
    """Find the last well-formed reply of a given code and length in a buffer.

    Args:
        buffer: Bytes received, possibly with other traffic around them.
        code: The reply's command letter (for example ord("A")).
        length: How many data bytes the reply carries.

    Returns:
        The reply, or None when no complete, correctly summed one is there.
        The last one wins because it is the freshest.
    """
    size = length + 4
    found: Reply | None = None
    pos = buffer.find(bytes((STX, code)))
    while pos >= 0 and pos + size <= len(buffer):
        candidate = buffer[pos : pos + size]
        data = candidate[2 : 2 + length]
        if candidate[-2] == ETX and candidate[-1] == (code + sum(data) + ETX) & 0xFF:
            found = Reply(code, data)
        pos = buffer.find(bytes((STX, code)), pos + 1)
    return found


def parse_data_frame(buffer: bytes, length: int) -> Result[bytes]:
    """Parse ``02 <length bytes> 03 sum`` at the start of a buffer.

    Args:
        buffer: Received bytes, already past any ACK.
        length: The expected payload length.

    Returns:
        The payload, or an Err of kind ``short_reply`` or ``bad_reply``.
    """
    if len(buffer) < length + 3:
        return Err("short_reply", f"Expected {length} bytes, got {max(len(buffer) - 3, 0)}.")
    payload = buffer[1 : 1 + length]
    if buffer[0] != STX or buffer[1 + length] != ETX:
        return Err("bad_reply", "The scanner's reply was not framed as expected.")
    if buffer[2 + length] != (sum(payload) + ETX) & 0xFF:
        return Err("bad_reply", "The scanner's reply failed its check.")
    return payload
