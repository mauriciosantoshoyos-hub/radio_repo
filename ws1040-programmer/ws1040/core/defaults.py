"""A fresh WS1040 image built from the defaults in the published memory map (see spec: New file).

Use it to start programming without a scanner. A read from the scanner is
always the better starting point, because it carries the scanner's own values
for bytes nobody has mapped yet.
"""

from __future__ import annotations

from ws1040.core.image import IMAGE_SIZE, OBJECT_COUNT, TABLE_AT, le, with_checksum


def _centered(text: str) -> bytes:
    """Return text centered in 16 characters, odd space on the right, as the editor pads.

    Args:
        text: Up to 16 characters.
    """
    spare = 16 - len(text)
    return (" " * (spare // 2) + text + " " * (spare - spare // 2)).encode("ascii")


def _settings() -> dict[int, bytes]:
    """Return default bytes by offset for the General Configuration area."""
    bars = b"".join(le(v, 2) for v in (190, 230, 260, 290, 320))
    battery = b"".join(le(v, 2) for v in (511, 502, 497, 484, 471, 462, 444, 430, 502, 493, 480, 466))
    quick = (b" " * 16 + b"\x00") * 10
    leds = bytes.fromhex("000000 FF0000 FFFF00 00FF00 00FFFF 0000FF FF00FF FFFFFF")
    lists = b"".join(f"Scan List {n:02d}".ljust(16).encode() + b"\x00" + (b"\x01" if n == 1 else b"\x00")
                     for n in range(1, 21))
    zeromatic = b"".join(le(v, 2) for v in (252, 552, 210, 594, 210, 594, 174, 633))
    same = b"".join(
        b" " * 16 + b"\x00" + b"******" + b"\x00" + b"***" + b"\x00" + (b"\x12" if n == 0 else b"\x02")
        for n in range(10)
    )
    timers = bytes((10, 15)) + le(20, 2) + bytes((10, 5, 5, 10, 150, 50, 5, 0, 0, 20, 0x01, 0, 50, 150, 5, 50))
    timers += le(2000, 2) + le(500, 2) + le(75, 2) + le(500, 2) + le(100, 2) + bytes((60,)) + le(150, 2)
    timers += bytes((80, 10, 18, 35, 30, 50, 100, 99, 0x00, 0, 20)) + le(100, 2) + bytes((20, 30))
    timers += le(90, 2) + le(0x2B2B, 2)
    return {
        0x0000: b"\x01\x05\x2f\x00",
        0x0006: bytes((0, 0, 5, 16)),
        0x000A: _centered("Whistler") + _centered("WS1040") + _centered("") + _centered("Whistler Group"),
        0x004B: bytes((0, 0x04)),
        0x004D: bars,
        0x0057: b"\x01" + battery,
        0x0070: quick,
        0x011A: leds,
        0x0132: lists,
        0x029A: b"\x01",
        0x0589: zeromatic + bytes((5,)) + b"\x00\x20\x00\x30" + bytes((0, 0, 50)) + le(0, 2) + bytes((5, 20)),
        0x05A5: same,
        0x06C7: timers,
    }


def factory_image() -> bytes:
    """Return a new, empty WS1040 image with default settings and a valid checksum."""
    image = bytearray(IMAGE_SIZE)  # local scratch, returned as bytes
    for offset, value in _settings().items():
        image[offset : offset + len(value)] = value
    image[TABLE_AT : TABLE_AT + 2 * OBJECT_COUNT] = b"\xff" * (2 * OBJECT_COUNT)
    return with_checksum(bytes(image))
