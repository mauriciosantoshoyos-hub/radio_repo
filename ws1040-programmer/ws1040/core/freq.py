"""Frequencies: stored in 625 Hz steps, shown in MHz (see spec: Frequencies)."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation

from ws1040.core.result import Err, Result

STEP_HZ = 625
LOW_HZ = 25_000_000
HIGH_HZ = 1_300_000_000

# Cellular bands the scanner cannot tune (manual, Frequency coverage).
BLOCKED_HZ = ((824_000_000, 849_000_000), (869_000_000, 894_000_000))


def units_to_mhz(units: int) -> str:
    """Return a stored frequency as MHz text with 4 to 5 decimals.

    Args:
        units: The stored value in 625 Hz steps; 0 means "not set".

    Returns:
        Text such as "851.0125", or "" for 0.
    """
    if units == 0:
        return ""
    hz = units * STEP_HZ
    text = f"{hz / 1_000_000:.5f}"
    return text[:-1] if text.endswith("0") else text


def parse_mhz(text: str) -> Result[int]:
    """Parse MHz text into 625 Hz steps.

    Args:
        text: What the person typed, such as "154.430" or "851.0125".

    Returns:
        The step count, or an Err of kind ``bad_number``, ``off_step``,
        ``out_of_range`` or ``blocked``.
    """
    try:
        hz_exact = Decimal(text.strip()) * 1_000_000
    except InvalidOperation:
        return Err("bad_number", "Type the frequency in MHz, such as 154.430.")
    if hz_exact != hz_exact.to_integral_value() or int(hz_exact) % STEP_HZ:
        return Err("off_step", "The scanner stores frequencies in 625 Hz steps (0.000625 MHz).")
    hz = int(hz_exact)
    if not LOW_HZ <= hz <= HIGH_HZ:
        return Err("out_of_range", "The WS1040 covers 25 to 1300 MHz.")
    if any(lo <= hz < hi for lo, hi in BLOCKED_HZ):
        return Err("blocked", "That is in a cellular band, which the scanner cannot receive.")
    return hz // STEP_HZ


def parse_mhz_or_blank(text: str) -> Result[int]:
    """Parse MHz text, treating an empty box as "not set" (0).

    Args:
        text: What the person typed; blank clears the frequency.
    """
    return 0 if not text.strip() else parse_mhz(text)
