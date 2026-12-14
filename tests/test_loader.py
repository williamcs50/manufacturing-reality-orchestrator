"""D5 tests for the data loader, written before generator/loader.py exists."""
from dataclasses import replace

import numpy as np
import pytest

from generator.config import GeneratorConfig
from generator.dataset import CHANNELS, WINDOW_DAYS, pick_stage, plan_disturbance, stage_labels, stage_window
from generator.loader import (
    Stages,
    build_stages,
    config_fingerprint,
    fit_normalizer,
    is_disturbed,
    load_split,
    normalize,
)
from generator.simulate import simulate
from generator.splits import OPEN_TEST_ENV, LockedSplitError

CONFIG = GeneratorConfig()
N_CHANNELS = len(CHANNELS)
SEEDS = range(20000, 20020)
SHARE_SEEDS = range(20000, 20200)


@pytest.fixture(scope="module")
def stages() -> Stages:
    """Twenty seeds built by the loader, from a range no split or other test uses."""
    return build_stages(SEEDS, CONFIG)


def test_windows_and_labels_have_the_contract_shape(stages: Stages) -> None:
    assert stages.windows.shape == (len(SEEDS), WINDOW_DAYS, N_CHANNELS)
    assert stages.windows.dtype == np.float32
    assert stages.labels.shape == (len(SEEDS),)
    assert set(np.unique(stages.labels)) <= {0.0, 1.0}


def test_the_same_seeds_build_the_same_data(stages: Stages) -> None:
    again = build_stages(SEEDS, CONFIG)
    np.testing.assert_array_equal(stages.windows, again.windows)
    np.testing.assert_array_equal(stages.labels, again.labels)


def test_about_half_the_seeds_are_disturbed_and_the_choice_is_fixed() -> None:
    first = [is_disturbed(seed) for seed in SHARE_SEEDS]
    second = [is_disturbed(seed) for seed in SHARE_SEEDS]
    assert first == second
    assert 0.4 <= np.mean(first) <= 0.6


def test_each_window_comes_from_the_right_run(stages: Stages) -> None:
    for i, seed in enumerate(SEEDS):
        disturbance = plan_disturbance(seed, CONFIG) if is_disturbed(seed) else None
        run = simulate(seed, CONFIG, disturbance=disturbance)
        expected = stage_window(run, pick_stage(run, CONFIG), CONFIG)
        np.testing.assert_allclose(stages.windows[i], expected, rtol=1e-6)
        assert stages.disturbed[i] == (disturbance is not None)


def test_labels_come_from_stage_labels(stages: Stages) -> None:
    for i, seed in enumerate(SEEDS):
        disturbance = plan_disturbance(seed, CONFIG) if is_disturbed(seed) else None
        run = simulate(seed, CONFIG, disturbance=disturbance)
        expected = stage_labels(run, pick_stage(run, CONFIG), CONFIG, disturbance)["slipped"]
        assert stages.labels[i] == float(expected)


def test_test_split_refuses_without_the_flag(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(OPEN_TEST_ENV, raising=False)
    with pytest.raises(LockedSplitError):
        load_split("test", CONFIG)


def test_normalizing_uses_the_numbers_it_was_given(stages: Stages) -> None:
    mean, sd = fit_normalizer(stages.windows)
    assert mean.shape == sd.shape == (N_CHANNELS,)
    scaled = normalize(stages.windows, mean, sd)
    flat = scaled.reshape(-1, N_CHANNELS)
    np.testing.assert_allclose(flat.mean(axis=0), 0.0, atol=1e-4)
    np.testing.assert_allclose(flat.std(axis=0, ddof=1), 1.0, atol=1e-4)
    shifted = normalize(stages.windows + 1.0, mean, sd)
    np.testing.assert_allclose(shifted.reshape(-1, N_CHANNELS).mean(axis=0), 1.0 / sd, atol=1e-4)


def test_the_fingerprint_is_stable_and_changes_with_the_generator_settings() -> None:
    assert config_fingerprint(CONFIG) == config_fingerprint(GeneratorConfig())
    changed = replace(CONFIG, supplier_capacity=2 * CONFIG.supplier_capacity)
    assert config_fingerprint(CONFIG) != config_fingerprint(changed)
