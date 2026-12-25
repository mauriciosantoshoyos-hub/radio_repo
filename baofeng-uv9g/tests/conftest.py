"""Shared test helpers: the recorded CHIRP image of a real UV-9G."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from uv9g.image import Image, parse_image_file  # noqa: E402

SAMPLE = Path(__file__).parent / "data" / "chirp-Baofeng_UV-9G.img"


@pytest.fixture()
def sample() -> Image:
    """The recorded image from CHIRP's test suite."""
    image = parse_image_file(SAMPLE.read_bytes())
    assert isinstance(image, Image)
    return image
