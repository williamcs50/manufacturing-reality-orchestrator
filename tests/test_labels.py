"""D3 tests for stage labels, written before stage_labels exists."""
import pytest

from contracts.config import load
from generator.config import GeneratorConfig
from generator.dataset import pick_stage, plan_disturbance, stage_labels
from generator.simulate import simulate

CONFIG = GeneratorConfig()
LABEL_FIELDS = load()["labels"]["fields"]
SLIP_THRESHOLD = load()["timing"]["slip_threshold_days"]
ASSEMBLY = CONFIG.n_cells - 1
SEED = 7


def test_labels_have_exactly_the_contract_fields() -> None:
    run = simulate(SEED, CONFIG)
    labels = stage_labels(run, pick_stage(run, CONFIG), CONFIG)
    assert sorted(labels) == sorted(LABEL_FIELDS)


def test_nominal_stage_has_no_root_onset_or_affected_cells() -> None:
    run = simulate(SEED, CONFIG)
    labels = stage_labels(run, pick_stage(run, CONFIG), CONFIG)
    assert labels["root"] is None
    assert labels["onset"] is None
    assert labels["affected_cells"] == []


def test_disturbed_stage_records_root_and_onset() -> None:
    disturbance = plan_disturbance(SEED, CONFIG)
    run = simulate(SEED, CONFIG, disturbance=disturbance)
    labels = stage_labels(run, pick_stage(run, CONFIG), CONFIG, disturbance)
    assert labels["root"] == "Teamcenter, family 0"
    assert labels["onset"] == disturbance.onset_day


@pytest.mark.parametrize("seed", range(20))
def test_slipped_matches_slip_size(seed: int) -> None:
    run = simulate(seed, CONFIG)
    labels = stage_labels(run, pick_stage(run, CONFIG), CONFIG)
    assert labels["slipped"] == (labels["slip_size"] > SLIP_THRESHOLD)


def test_affected_cells_follow_the_chain() -> None:
    disturbance = plan_disturbance(SEED, CONFIG)
    run = simulate(SEED, CONFIG, disturbance=disturbance)
    labels = stage_labels(run, pick_stage(run, CONFIG), CONFIG, disturbance)
    expected = list(CONFIG.slowed_cells) + ([ASSEMBLY] if labels["slipped"] else [])
    assert labels["affected_cells"] == expected
