"""D3 tests for the splits and the locked test loader, written before generator/splits.py exists.

D9 added a guard that only the two D9 scripts can open the test split.
"""
from itertools import combinations
from pathlib import Path

import pytest

from contracts.config import load
from generator.splits import OPEN_TEST_ENV, LockedSplitError, split_seeds

SPLITS = load()["splits"]
REPO = Path(__file__).resolve().parent.parent
SKIPPED_FOLDERS = {".venv", "tests", "__pycache__", ".git"}
DEFINES_THE_FLAG = Path("generator/splits.py")
OPENS_THE_FLAG = {Path("scripts/test_run.py"), Path("scripts/export_advisories.py")}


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


def test_only_the_d9_scripts_open_the_test_split() -> None:
    mentions = {
        path.relative_to(REPO)
        for path in REPO.rglob("*.py")
        if not SKIPPED_FOLDERS & set(path.relative_to(REPO).parts)
        and (OPEN_TEST_ENV in path.read_text() or "OPEN_TEST_ENV" in path.read_text())
    }
    assert mentions == {DEFINES_THE_FLAG, *OPENS_THE_FLAG}
    for path in OPENS_THE_FLAG:
        assert "os.environ[OPEN_TEST_ENV] = \"1\"" in (REPO / path).read_text()
