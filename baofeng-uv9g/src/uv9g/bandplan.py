"""US GMRS, FRS and NOAA weather frequencies, and ready-made Channel sets.

See spec: Channel Templates, and Checks.
"""

from __future__ import annotations

from dataclasses import dataclass

from .channel import Channel, Power

#: GMRS channels 1–7 (462 MHz interstitial).
GMRS_462_LOW: tuple[int, ...] = (462_562_500, 462_587_500, 462_612_500, 462_637_500,
                                 462_662_500, 462_687_500, 462_712_500)
#: GMRS channels 8–14 (467 MHz interstitial): narrow FM, 0.5 W at most.
GMRS_467_INTERSTITIAL: tuple[int, ...] = (467_562_500, 467_587_500, 467_612_500, 467_637_500,
                                          467_662_500, 467_687_500, 467_712_500)
#: GMRS channels 15–22 (462 MHz main), also the repeater outputs.
GMRS_462_MAIN: tuple[int, ...] = (462_550_000, 462_575_000, 462_600_000, 462_625_000,
                                  462_650_000, 462_675_000, 462_700_000, 462_725_000)
#: Repeater input offset.
GMRS_REPEATER_OFFSET = 5_000_000
#: NOAA weather radio, in WX1–WX7 order.
NOAA_WEATHER: tuple[int, ...] = (162_550_000, 162_400_000, 162_475_000, 162_425_000,
                                 162_450_000, 162_500_000, 162_525_000)

GMRS_SIMPLEX: tuple[int, ...] = GMRS_462_LOW + GMRS_467_INTERSTITIAL + GMRS_462_MAIN
GMRS_TX: frozenset[int] = frozenset(
    GMRS_SIMPLEX + tuple(f + GMRS_REPEATER_OFFSET for f in GMRS_462_MAIN))


@dataclass(frozen=True, slots=True)
class TemplateChoice:
    """Which ready-made channel sets to add.

    Attributes:
        gmrs: GMRS 1–22, simplex.
        repeaters: GMRS repeater channels 15R–22R (+5 MHz).
        weather: NOAA WX1–WX7, receive only.
    """

    gmrs: bool = True
    repeaters: bool = True
    weather: bool = True


def gmrs_channel(number: int) -> Channel:
    """Return GMRS channel 1 to 22 with the FCC power and bandwidth limits.

    Args:
        number: The GMRS channel number.
    """
    rx = GMRS_SIMPLEX[number - 1]
    narrow_low = 8 <= number <= 14
    return Channel(rx_hz=rx, tx_hz=rx, name=f"GMRS{number}",
                   power=Power.LOW if narrow_low else Power.HIGH, wide=not narrow_low)


def repeater_channel(number: int) -> Channel:
    """Return GMRS repeater channel 15R to 22R.

    Args:
        number: 15 to 22.
    """
    rx = GMRS_462_MAIN[number - 15]
    return Channel(rx_hz=rx, tx_hz=rx + GMRS_REPEATER_OFFSET, name=f"RPT{number}")


def weather_channel(number: int) -> Channel:
    """Return NOAA weather channel WX1 to WX7, receive only.

    Args:
        number: 1 to 7.
    """
    return Channel(rx_hz=NOAA_WEATHER[number - 1], tx_hz=None, name=f"WX{number}", scan=False)


def template_channels(choice: TemplateChoice) -> tuple[Channel, ...]:
    """Return the channels of a template, in the radio's factory order.

    Args:
        choice: Which sets to include.
    """
    gmrs = tuple(gmrs_channel(n) for n in range(1, 23)) if choice.gmrs else ()
    rpt = tuple(repeater_channel(n) for n in range(15, 23)) if choice.repeaters else ()
    wx = tuple(weather_channel(n) for n in range(1, 8)) if choice.weather else ()
    return gmrs + rpt + wx


def service_of(hz: int) -> str:
    """Return a short service label for a frequency, or empty.

    Args:
        hz: Frequency in hertz.

    Returns:
        ``GMRS``, ``GMRS rpt in``, ``NOAA WX``, ``2 m ham``, ``70 cm ham``,
        ``MURS``, ``Marine`` or empty.
    """
    if hz in GMRS_SIMPLEX:
        return "GMRS"
    if hz in GMRS_TX:
        return "GMRS rpt in"
    if hz in NOAA_WEATHER:
        return "NOAA WX"
    if 144_000_000 <= hz <= 148_000_000:
        return "2 m ham"
    if 420_000_000 <= hz <= 450_000_000:
        return "70 cm ham"
    if hz in (151_820_000, 151_880_000, 151_940_000, 154_570_000, 154_600_000):
        return "MURS"
    if 156_000_000 <= hz <= 162_025_000:
        return "Marine"
    return ""
