"""D7 tests for temperature scaling, written before model/calibration.py exists."""
import math

import numpy as np
import pytest

from model.calibration import (
    calibrated_probabilities,
    expected_calibration_error,
    fit_temperature,
    remove_pos_weight_shift,
)


def sigmoid(x: np.ndarray) -> np.ndarray:
    """The plain logistic function, written out so the tests don't depend on the code they check."""
    return 1 / (1 + np.exp(-x))


def calibrated_stages(n: int, seed: int) -> tuple[np.ndarray, np.ndarray]:
    """Logits that are honest by construction: each stage slips with exactly the probability its logit says."""
    rng = np.random.default_rng(seed)
    logits = rng.normal(0.0, 2.0, size=n)
    labels = (rng.random(n) < sigmoid(logits)).astype(np.float32)
    return logits, labels


def test_removing_the_shift_subtracts_log_pos_weight() -> None:
    shifted = remove_pos_weight_shift(np.array([0.0, 2.0]), pos_weight=10.0)
    assert shifted.tolist() == pytest.approx([-math.log(10.0), 2.0 - math.log(10.0)])


def test_fit_temperature_leaves_honest_logits_alone() -> None:
    logits, labels = calibrated_stages(20000, seed=0)
    assert fit_temperature(logits, labels) == pytest.approx(1.0, abs=0.1)


def test_fit_temperature_undoes_overconfidence() -> None:
    logits, labels = calibrated_stages(20000, seed=0)
    assert fit_temperature(3.0 * logits, labels) == pytest.approx(3.0, rel=0.1)


def test_calibration_error_is_zero_when_each_bin_matches_its_outcomes() -> None:
    probabilities = np.array([0.25] * 4 + [0.75] * 4)
    labels = np.array([1, 0, 0, 0, 1, 1, 1, 0])
    assert expected_calibration_error(probabilities, labels) == pytest.approx(0.0)


def test_calibration_error_on_a_hand_worked_example() -> None:
    probabilities = np.array([0.15] * 4 + [0.85] * 6)
    labels = np.array([0, 0, 0, 0, 1, 1, 1, 0, 0, 0])
    assert expected_calibration_error(probabilities, labels) == pytest.approx(0.4 * 0.15 + 0.6 * 0.35)


def test_calibrating_keeps_the_ranking_and_uses_the_formula() -> None:
    logits = np.array([-3.0, -1.0, 0.5, 2.0, 4.0])
    probabilities = calibrated_probabilities(logits, pos_weight=10.7, temperature=2.0)
    assert (np.diff(probabilities) > 0).all()
    np.testing.assert_allclose(probabilities, sigmoid((logits - math.log(10.7)) / 2.0), rtol=1e-6)
