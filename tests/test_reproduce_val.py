"""Tests for the one command that reproduces the val numbers, written before scripts/reproduce_val.py exists.

The interface these tests expect from scripts/reproduce_val.py:
- steps(with_ablations) returns one list per script, its module name and then its arguments, in running order
- run_all(commands) runs each one with this Python and stops at the first one that fails
"""
import importlib.util
import subprocess
import sys

import pytest

import scripts.reproduce_val as reproduce_val
from contracts.config import load

TEST_OPENERS = {"scripts.test_run", "scripts.export_advisories"}


def test_training_comes_first_with_every_contract_seed() -> None:
    seeds = [str(seed) for seed in load()["decisions"]["training_seeds"]]
    assert reproduce_val.steps(with_ablations=False)[0] == ["scripts.train_transformer", *seeds]


def test_cost_alignment_runs_after_the_window_it_reads() -> None:
    modules = [command[0] for command in reproduce_val.steps(with_ablations=False)]
    assert modules.index("scripts.gate_window") < modules.index("scripts.cost_alignment")


def test_ablations_only_run_when_asked() -> None:
    without = reproduce_val.steps(with_ablations=False)
    assert ["scripts.ablations"] not in without
    assert reproduce_val.steps(with_ablations=True) == without + [["scripts.ablations"]]


def test_every_step_exists_and_none_opens_test() -> None:
    modules = {command[0] for command in reproduce_val.steps(with_ablations=True)}
    assert all(importlib.util.find_spec(module) is not None for module in modules)
    assert not modules & TEST_OPENERS


def test_a_failing_step_stops_the_rest(monkeypatch: pytest.MonkeyPatch) -> None:
    ran = []

    def fake_run(command: list[str], check: bool) -> None:
        """Records the command, and fails on the second one the way subprocess.run does with check on."""
        ran.append(command)
        if check and len(ran) == 2:
            raise subprocess.CalledProcessError(1, command)

    monkeypatch.setattr(subprocess, "run", fake_run)
    with pytest.raises(subprocess.CalledProcessError):
        reproduce_val.run_all([["first", "0"], ["second"], ["third"]])
    assert ran == [[sys.executable, "-m", "first", "0"], [sys.executable, "-m", "second"]]
