"""Live panel key sequences, against the documented key codes and the simulated scanner."""

from __future__ import annotations

from fake_scanner import FakeScanner

from ws1040.core import objects as o
from ws1040.core import panel as P
from ws1040.core.defaults import factory_image
from ws1040.core.remote import KEYS
from ws1040.core.result import Err
from ws1040.shell import transfer


def test_every_action_uses_real_keys() -> None:
    keys = [a.key for a in P.ACTIONS]
    assert len(keys) == len(set(keys))
    for a in P.ACTIONS:
        assert P.valid(a.keys), a.key
        assert a.keys[-1] != "FUNC"


def test_documented_shortcuts() -> None:
    assert P.action("skywarn").keys == ("FUNC", "WX")
    assert P.action("lockout_perm").keys == ("FUNC", "L/O")
    assert P.action("sweeper").keys == ("FUNC", "SCAN")


def test_list_keys() -> None:
    assert P.list_keys(1) == ("1",)
    assert P.list_keys(10) == ("0",)
    assert P.list_keys(13) == ("FUNC", "3")
    assert P.list_keys(20) == ("FUNC", "0")
    assert isinstance(P.list_keys(21), Err)


def test_tune_keys() -> None:
    assert P.tune_keys("154.430") == ("TUNE", "1", "5", "4", ".", "4", "3", "ENT")
    assert P.tune_keys("851.0125") == ("TUNE", "8", "5", "1", ".", "0", "1", "2", "5", "ENT")
    assert P.tune_keys("460") == ("TUNE", "4", "6", "0", "ENT")
    assert isinstance(P.tune_keys("880.0"), Err)


def test_press_sequence_on_fake_scanner() -> None:
    scanner = FakeScanner(factory_image())
    gaps: list[float] = []
    transfer.press_sequence(scanner, P.action("skywarn").keys, gaps.append)
    assert scanner.keys == [KEYS["FUNC"], KEYS["WX"]]
    assert gaps == [P.FUNC_GAP, P.KEY_GAP]


def test_channel_at_and_signal() -> None:
    made = o.new_channel(factory_image(), "Fire", 247_088)
    assert not isinstance(made, Err)
    found = P.channel_at(made[0], 247_088 * 625)
    assert found is not None and found.head == made[1]
    assert P.channel_at(made[0], 154_000_000) is None
    assert P.signal_percent(150) == 0 and P.signal_percent(500) == 100 and 0 < P.signal_percent(370) < 100
