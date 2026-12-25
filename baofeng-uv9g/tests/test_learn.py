"""Tests for the Learn tab's lessons, the GMRS Rules pages and the radio diagram data."""

from __future__ import annotations

from uv9g import hardware, rules, tutorial
from uv9g.storage import Prefs, parse_prefs, prefs_json
from uv9g.tutorial import Link, Rule, Show, Try
from uv9g.ui.lesson_view import _REGIONS, scaled_box

ALL_PAGES = tutorial.LESSONS + rules.PAGES


def test_lessons_are_complete() -> None:
    keys = [p.key for p in tutorial.LESSONS]
    assert len(keys) == len(set(keys))
    for page in ALL_PAGES:
        assert page.title and page.blocks
        assert page.section in tutorial.SECTIONS + ("GMRS Rules",)


def test_buttons_and_drawings_are_known() -> None:
    for page in ALL_PAGES:
        for block in page.blocks:
            if isinstance(block, Try):
                assert block.action in tutorial.ACTIONS
            if isinstance(block, Show):
                assert block.what in tutorial.SHOWS


def test_every_rule_names_a_source_and_links_are_https() -> None:
    for page in rules.PAGES:
        for block in page.blocks:
            if isinstance(block, Rule):
                assert block.source.startswith(("47 CFR", "47 U.S.C.", "18 U.S.C.", "Florida Statutes"))
            if isinstance(block, Link):
                assert block.url.startswith("https://")
    labels = {b.label for p in rules.PAGES for b in p.blocks if isinstance(b, Link)}
    assert any("843.16" in label for label in labels) and any("95.1751" in label for label in labels)


def test_rules_carry_the_disclaimer() -> None:
    first = rules.PAGES[0]
    assert any("not legal advice" in getattr(b, "text", "") for b in first.blocks)


def test_tutorial_mentions_real_ui_labels() -> None:
    from pathlib import Path
    source = "".join(p.read_text() for p in (Path(__file__).parents[1] / "src/uv9g/ui").glob("*.py"))
    for label in ("Read from radio", "Write to radio", "GMRS / weather…", "Copy TX tone to RX",
                  "Demo radio (no cable)", "Restore to radio", "Apply"):
        assert label in source, label


def test_glossary_sorted_and_unique() -> None:
    terms = [t for t, _ in tutorial.GLOSSARY]
    assert terms == sorted(terms, key=str.lower) and len(terms) == len(set(terms))


def test_navigation_stays_in_range() -> None:
    assert tutorial.step(0, -1) == 0
    assert tutorial.step(len(tutorial.LESSONS) - 1, 1) == len(tutorial.LESSONS) - 1
    assert tutorial.lesson_index("glossary") == len(tutorial.LESSONS) - 1
    assert tutorial.lesson_index("nope") == 0


def test_hardware_parts() -> None:
    numbers = [p.number for p in hardware.PARTS]
    assert sorted(numbers) == list(range(1, 20))
    for part in hardware.PARTS:
        assert part.view in _REGIONS and part.what
        x, y, w, h = part.box
        assert 0 <= x and 0 <= y and x + w <= 1.0001 and y + h <= 1.0001
        cx, cy = x + w / 2, y + h / 2
        assert hardware.part_at(part.view, cx, cy) == part.number
        x0, y0, x1, y1 = scaled_box(part.view, part.box, 2.0)
        assert x1 > x0 and y1 > y0
    assert hardware.part_at("front", 0.0, 0.0) == 0
    assert [n for n, _, _ in hardware.MENU] == list(range(0, 42))


def test_tutorial_offer_remembered() -> None:
    assert Prefs().tutorial_offered is False
    assert parse_prefs(prefs_json(Prefs(tutorial_offered=True))) == Prefs(tutorial_offered=True)


def test_overview_lesson_is_second_and_cites_its_rules() -> None:
    overview = tutorial.LESSONS[1]
    assert overview.key == "overview" and overview.section == "Start here"
    sources = {b.source for b in overview.blocks if isinstance(b, Rule)}
    assert sources == {"47 CFR 95.1763", "47 CFR 95.1767", "47 CFR 95.1773"}
    assert Show("repeater") in overview.blocks


def test_repeater_diagram_arrows_join_separate_boxes() -> None:
    from uv9g.ui.lesson_view import REPEATER_ARROWS, REPEATER_BOXES
    for first, second, label in REPEATER_ARROWS:
        a, b = REPEATER_BOXES[first], REPEATER_BOXES[second]
        assert a[4] < b[2] and label  # left box ends before the right one starts
    assert all(x1 > x0 and y1 > y0 for _, _, x0, y0, x1, y1 in REPEATER_BOXES)
