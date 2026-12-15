"""Tests for the replay page, written before the case study's interface was wired to the real advisories.

The page repeats a few contract values in JavaScript, since a browser can't read contracts.toml. These tests fail if
they ever drift apart, and check that the page keeps the advisory's promises: every field shown, the inferred zone
drawn dashed, no causal wording, and nothing left from the scripted scenario it started as.
"""
import json
import re
from dataclasses import fields
from pathlib import Path

import pytest

from contracts.advisory import Advisory
from contracts.config import load
from export.advisories import CELL_NAMES, uses_causal_words

UI = Path(__file__).resolve().parent.parent / "ui"
SCRIPTED = ["SN-9", "SN\\u20119", "barrel", "argon", "Fwd dome", "0.64", "2026-08-18"]


@pytest.fixture(scope="module")
def page() -> str:
    """The replay page's source."""
    return (UI / "index.html").read_text()


def constant(page: str, name: str) -> object:
    """The value of one JavaScript constant, written in the page as JSON."""
    return json.loads(re.search(rf"var {name}=(.+?);", page).group(1))


def rule(page: str, selector: str) -> str:
    """The body of one CSS rule."""
    return re.search(rf"^{re.escape(selector)}\{{(.+?)\}}", page, re.MULTILINE).group(1)


def test_the_page_repeats_the_contract_values_exactly(page: str) -> None:
    timing = load()["timing"]
    assert constant(page, "PREDICTION_DAYS") == timing["prediction_point_days_before_planned"]
    assert constant(page, "SLIP_DAYS") == timing["slip_threshold_days"]


def test_every_cell_in_the_export_has_a_zone_on_the_floor(page: str) -> None:
    copies = json.loads((UI / "advisories.json").read_text())["copies"]
    zones = constant(page, "ZONE_OF")
    assert set(zones) <= set(CELL_NAMES)
    assert all(f"{{id:'{zone}'," in page for zone in zones.values())
    for advisory in (item for items in copies.values() for item in items):
        assert {advisory["zone_inferred_affected"], *advisory["zones_read_from"]} <= set(zones)


def test_every_advisory_field_is_shown(page: str) -> None:
    missing = [field.name for field in fields(Advisory) if f".{field.name}" not in page]
    assert not missing


def test_the_inferred_zone_is_dashed_and_the_read_zones_are_solid(page: str) -> None:
    assert "dashed" in rule(page, ".imp.primary")
    assert "dashed" not in rule(page, ".imp.read")
    assert constant(page, "FLOOR_DASH") == {"primary": "8 6", "read": "none"}


def test_the_page_uses_no_causal_words(page: str) -> None:
    assert not uses_causal_words(page)


@pytest.mark.parametrize("text", SCRIPTED)
def test_nothing_is_left_from_the_scripted_scenario(page: str, text: str) -> None:
    assert text not in page
