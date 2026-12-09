"""D3 tests for the splits and the locked test loader, written before generator/splits.py exists."""
from itertools import combinations

import pytest

from contracts.config import load
from generator.splits import OPEN_TEST_ENV, LockedSplitError, split_seeds

SPLITS = load()["splits"]


def test_split_ranges_never_overlap(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(OPEN_TEST_ENV, "1")
    seeds = {name: set(split_seeds(name)) for name in SPLITS}
    for a, b in combinations(SPLITS, 2):
        assert not seeds[a] & seeds[b], f"{a} and {b} share seeds"


def test_split_sizes_match_the_contract(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(OPEN_TEST_ENV, "1")
    for name, (low, high) in SPLITS.items():
        assert split_seeds(name) == range(low, high + 1)


def test_test_split_refuses_without_the_flag(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(OPEN_TEST_ENV, raising=False)
    with pytest.raises(LockedSplitError):
        split_seeds("test")


def test_other_splits_need_no_flag(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(OPEN_TEST_ENV, raising=False)
    for name in SPLITS:
        if name != "test":
            assert len(split_seeds(name)) > 0


def test_unknown_split_name_is_an_error() -> None:
    with pytest.raises(KeyError):
        split_seeds("validation")
