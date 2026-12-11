"""D9 tests for slip sizes, written before the loader keeps them.

The interface these tests expect from generator/loader.py:
- build_slip_sizes(seeds, config, disturbance="eco_churn") returns each stage's slip size in working days, from
  stage_labels, as ints shaped (stages,)
- load_slip_sizes(name, config, disturbance="eco_churn") caches them next to the split, and refuses a supplier copy
  of any split but test with ValueError
"""
import numpy as np
import pytest

from contracts.config import load
from generator.config import GeneratorConfig
from generator.dataset import pick_stage, stage_labels
from generator.loader import build_slip_sizes, build_stages, load_slip_sizes, plan_for
from generator.simulate import simulate

CONFIG = GeneratorConfig()
SEEDS = range(20000, 20010)
SLIP_THRESHOLD = load()["timing"]["slip_threshold_days"]


def test_slip_sizes_come_from_stage_labels() -> None:
    sizes = build_slip_sizes(SEEDS, CONFIG)
    assert sizes.shape == (len(SEEDS),)
    for i, seed in enumerate(SEEDS):
        run = simulate(seed, CONFIG, disturbance=plan_for(seed, CONFIG))
        expected = stage_labels(run, pick_stage(run, CONFIG), CONFIG, plan_for(seed, CONFIG))["slip_size"]
        assert sizes[i] == expected


def test_slip_sizes_agree_with_the_slip_labels() -> None:
    sizes = build_slip_sizes(SEEDS, CONFIG)
    labels = build_stages(SEEDS, CONFIG).labels
    np.testing.assert_array_equal(sizes > SLIP_THRESHOLD, labels == 1)


def test_only_test_gets_supplier_slip_sizes() -> None:
    with pytest.raises(ValueError):
        load_slip_sizes("calibrate", CONFIG, disturbance="supplier")
