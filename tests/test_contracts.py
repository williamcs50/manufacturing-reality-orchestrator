"""Tests for the frozen contracts, the Advisory record, and the run folder helpers."""
import json
from pathlib import Path

import pytest
import torch

import evaluation.runs as runs
from contracts.advisory import Advisory
from contracts.config import load
from generator.dataset import CALIBRATION_SEEDS, ROOT_SYSTEM

ROOT = Path(__file__).resolve().parent.parent


def test_dummy_batch_has_contract_shape() -> None:
    c = load()
    x = torch.zeros(8, c["timing"]["input_window_days"], len(c["channels"]["model"]))
    assert x.shape == (8, 60, 6)


def test_gate_cost_and_labels_never_reach_the_model() -> None:
    c = load()
    model_inputs = set(c["channels"]["model"])
    assert not set(c["channels"]["gate_events"]) & model_inputs
    assert not set(c["channels"]["cost"]) & model_inputs
    assert not set(c["labels"]["fields"]) & model_inputs


def test_every_model_channel_has_a_system() -> None:
    c = load()
    assert set(c["channels"]["systems"]) == set(c["channels"]["model"])


def test_every_disturbance_root_is_a_system_the_contracts_name() -> None:
    systems = set(load()["channels"]["systems"].values())
    assert set(ROOT_SYSTEM.values()) <= systems


def test_split_seed_ranges_never_overlap() -> None:
    ranges = sorted(load()["splits"].values())
    for (_, end), (start, _) in zip(ranges, ranges[1:]):
        assert end < start


def test_calibration_seeds_never_touch_a_scored_split() -> None:
    calibration = set(CALIBRATION_SEEDS)
    for name, (low, high) in load()["splits"].items():
        if name != "train":
            assert not calibration & set(range(low, high + 1)), f"calibration seeds overlap {name}"


def test_advisory_round_trips_through_json() -> None:
    a = Advisory(
        stage_id="SN-9/stage-3", rank=1, p_calibrated=0.64,
        attribution_by_system={"integrated_gradients": {"Teamcenter": 0.5, "D365": 0.3, "Opcenter": 0.2}},
        gate_passed=True, gate_evidence=["requal 2026-11-02"],
        cost_effects=[{"cell": "mill", "sd": 2.4}],
        zones_read_from=["receiving"], zone_inferred_affected="mill",
        look_here="mill", description="ECO churn co-occurs with rising dwell at the mill",
        inferred_slip_window=(6, 12),
    )
    assert Advisory.from_json(a.to_json()) == a


def test_architecture_lists_every_frozen_contract() -> None:
    text = (ROOT / "docs" / "architecture.md").read_text()
    missing = [key for section in load().values() for key in section if f"`{key}`" not in text]
    assert not missing, f"architecture.md is missing: {missing}"


def test_the_gate_window_contract_matches_the_window_picked_on_val() -> None:
    picked = json.loads((ROOT / "runs" / "gate-window.json").read_text())["window_days"]
    assert load()["decisions"]["gate_window_days"] == picked


def test_save_run_records_config_seed_and_metrics(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(runs, "RUNS_DIR", tmp_path)
    record = json.loads((runs.save_run("smoke", 7, {"recall": 0.0}) / "run.json").read_text())
    assert record["seed"] == 7
    assert record["metrics"] == {"recall": 0.0}
    assert "splits" in record["contracts"]


def test_runs_with_the_same_setup_pass_the_check() -> None:
    setup = {"data_fingerprint": "abc", "settings": {"epochs": 20}}
    runs.require_same_setup({0: setup, 1: setup, 2: setup}, expected_fingerprint="abc")


def test_a_run_built_on_different_data_is_refused() -> None:
    old = {"data_fingerprint": "old", "settings": {"epochs": 20}}
    new = {"data_fingerprint": "abc", "settings": {"epochs": 20}}
    with pytest.raises(ValueError, match="fingerprint"):
        runs.require_same_setup({0: old, 1: new, 2: new}, expected_fingerprint="abc")


def test_runs_with_different_settings_are_refused() -> None:
    plain = {"data_fingerprint": "abc", "settings": {"epochs": 20}}
    changed = {"data_fingerprint": "abc", "settings": {"epochs": 20, "dropout": 0.1}}
    with pytest.raises(ValueError, match="settings"):
        runs.require_same_setup({0: changed, 1: plain, 2: plain}, expected_fingerprint="abc")


def test_a_run_saved_before_setups_were_recorded_is_refused() -> None:
    with pytest.raises(ValueError, match="fingerprint"):
        runs.require_same_setup({0: {}}, expected_fingerprint="abc")
