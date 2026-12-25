"""The guide's content: every link goes somewhere, every key is explained."""

from __future__ import annotations

from ws1040.core.remote import KEYS
from ws1040.learn import hardware as hw
from ws1040.learn import lessons as L


OFFICIAL = {"www.flsenate.gov", "www.govinfo.gov"}


def test_laws_lesson() -> None:
    laws = L.lesson("laws")
    assert laws is not None
    text = laws.html
    for needle in ("843.16", "2511", "605", "15.121", "not legal advice", "GMRS", "amateur"):
        assert needle.lower() in text.lower(), needle
    linked = {h for x in L.LESSONS for h in L.links(x.html)}
    assert "lesson:laws" in linked


def test_lesson_keys_unique_and_titled() -> None:
    keys = [x.key for x in L.LESSONS]
    assert len(keys) == len(set(keys))
    assert all(x.title and x.html.strip() for x in L.LESSONS)


def test_every_link_resolves() -> None:
    for lesson in L.LESSONS:
        for href in L.links(lesson.html):
            scheme, target = href.split(":", 1)
            assert scheme in ("app", "lesson", "https"), href
            if scheme == "https":
                host = target.removeprefix("//").split("/")[0]
                assert host in OFFICIAL, href
            elif scheme == "app":
                assert target in L.PAGES, (lesson.key, href)
            else:
                assert L.lesson(target) is not None, (lesson.key, href)


def test_pages_match_navigation() -> None:
    from ws1040.ui.mainwindow import NAV

    assert {k for _, k in NAV} == L.PAGES


def test_required_topics_present() -> None:
    text = " ".join(x.html for x in L.LESSONS).lower()
    for topic in ("control channel", "talkgroup", "phase ii", "dmr", "encrypt", "site", "scan list",
                  "lockout", "same", "fips", "radioreference", "backup", "import csv", "012111"):
        assert topic in text, topic


def test_practice_and_reference_groups() -> None:
    groups = {x.group for x in L.LESSONS}
    assert {L.PRACTICE, L.REFERENCE, L.HARDWARE, L.ON_SCANNER, L.BASICS, L.APP} <= groups
    assert sum(1 for x in L.LESSONS if x.group == L.PRACTICE) >= 5


def test_keypad_keys_are_real_remote_keys() -> None:
    for p in hw.PARTS:
        if p.shape is hw.Shape.KEY:
            assert p.key in KEYS, p.key
            assert p.press


def test_parts_inside_drawing_and_not_overlapping() -> None:
    for p in hw.PARTS:
        assert 0 <= p.x and p.x + p.w <= 1 and 0 <= p.y and p.y + p.h <= 1, p.key
    for a in hw.PARTS:
        for b in hw.PARTS:
            if a is not b:
                apart = a.x + a.w <= b.x or b.x + b.w <= a.x or a.y + a.h <= b.y or b.y + b.h <= a.y
                assert apart, (a.key, b.key)


def test_part_at_finds_centres() -> None:
    for p in hw.PARTS:
        assert hw.part_at(p.x + p.w / 2, p.y + p.h / 2) == p
    assert hw.part_at(0.01, 0.5) is None


def test_keycard_lists_every_key() -> None:
    card = L.keycard_html()
    for p in hw.PARTS:
        assert p.label.split(" (")[0].replace("&", "&amp;") in card


def test_done_round_trip() -> None:
    done = L.parse_done("welcome,nonsense,keycard")
    assert done == frozenset({"welcome", "keycard"})
    assert L.format_done(done) == "welcome,keycard"


def test_neighbours() -> None:
    assert L.neighbours(L.LESSONS[0].key)[0] is None
    assert L.neighbours(L.LESSONS[-1].key)[1] is None
    assert L.neighbours("missing") == (None, None)
