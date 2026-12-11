"""D4 tests for the evaluation harness, written before evaluation/harness.py exists."""
import numpy as np
import pytest

from contracts.config import load
from evaluation.harness import (
    N_RESAMPLES,
    bootstrap_ci,
    flag_threshold,
    lead_times,
    paired_recall_difference_ci,
    recall_at_threshold,
)

CEILING = load()["evaluation"]["false_alarm_ceiling"]
LEVEL = load()["evaluation"]["bootstrap_ci"]


def test_threshold_uses_the_false_alarm_budget_exactly() -> None:
    negatives = np.arange(100, dtype=float)
    threshold = flag_threshold(negatives, ceiling=CEILING)
    assert (negatives >= threshold).mean() == pytest.approx(CEILING)


def test_threshold_never_goes_over_the_ceiling() -> None:
    negatives = np.random.default_rng(0).normal(size=997)
    threshold = flag_threshold(negatives, ceiling=CEILING)
    assert (negatives >= threshold).mean() <= CEILING


def test_recall_is_the_share_of_slips_flagged() -> None:
    scores = np.array([0.9, 0.8, 0.2, 0.1])
    labels = np.array([1, 1, 1, 0])
    assert recall_at_threshold(scores, labels, threshold=0.5) == pytest.approx(2 / 3)


def test_bootstrap_ci_brackets_a_known_mean() -> None:
    values = np.random.default_rng(1).normal(10.0, 1.0, size=500)
    low, high = bootstrap_ci(values, np.mean, n_resamples=N_RESAMPLES, level=LEVEL, seed=0)
    assert low < 10.0 < high
    assert high - low < 0.3


def test_paired_ci_is_above_zero_when_one_method_catches_more() -> None:
    labels = np.ones(200, dtype=int)
    a_flags = np.ones(200, dtype=bool)
    b_flags = np.arange(200) % 2 == 0
    low, high = paired_recall_difference_ci(a_flags, b_flags, labels, n_resamples=N_RESAMPLES, level=LEVEL, seed=0)
    assert low > 0
    assert low < 0.5 < high


def test_paired_ci_is_exactly_zero_for_identical_methods() -> None:
    labels = np.random.default_rng(2).integers(0, 2, size=200)
    flags = np.random.default_rng(3).random(200) < 0.5
    low, high = paired_recall_difference_ci(flags, flags, labels, n_resamples=N_RESAMPLES, level=LEVEL, seed=0)
    assert (low, high) == (0.0, 0.0)


def test_paired_ci_ignores_flags_on_stages_that_did_not_slip() -> None:
    labels = np.array([1] * 100 + [0] * 100)
    a_flags = np.array([True] * 50 + [False] * 50 + [True] * 100)
    b_flags = np.array([True] * 50 + [False] * 50 + [False] * 100)
    low, high = paired_recall_difference_ci(a_flags, b_flags, labels, n_resamples=N_RESAMPLES, level=LEVEL, seed=0)
    assert (low, high) == (0.0, 0.0)


def test_paired_ci_detects_a_small_real_gap() -> None:
    labels = np.ones(200, dtype=int)
    b_flags = np.arange(200) % 2 == 0
    a_flags = b_flags.copy()
    a_flags[[1, 3, 5, 7, 9, 11]] = True
    low, high = paired_recall_difference_ci(a_flags, b_flags, labels, n_resamples=N_RESAMPLES, level=LEVEL, seed=0)
    assert 0 < low < 0.03 < high


def test_paired_ci_refuses_a_resample_with_no_slips() -> None:
    labels = np.array([1, 0])
    flags = np.array([True, False])
    with pytest.raises(ValueError, match="no slipped stages"):
        paired_recall_difference_ci(flags, flags, labels, n_resamples=N_RESAMPLES, level=LEVEL, seed=0)


def test_lead_time_is_slip_day_minus_first_flag_day() -> None:
    flag_days = np.array([10.0, 20.0])
    slip_days = np.array([30.0, 50.0])
    assert lead_times(flag_days, slip_days).tolist() == [20.0, 30.0]


def test_lead_time_skips_stages_never_flagged() -> None:
    flag_days = np.array([10.0, np.nan, 20.0])
    slip_days = np.array([30.0, 40.0, 50.0])
    assert lead_times(flag_days, slip_days).tolist() == [20.0, 30.0]


def test_lead_time_refuses_a_flag_after_the_slip() -> None:
    with pytest.raises(ValueError):
        lead_times(np.array([45.0]), np.array([40.0]))
