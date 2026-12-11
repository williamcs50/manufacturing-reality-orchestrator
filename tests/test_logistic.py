"""D9 tests for the logistic regression baseline, written before evaluation/logistic.py exists.

The interface these tests expect from evaluation/logistic.py:
- summary_features(windows) takes windows shaped (stages, 60, 6) and returns (stages, 24): for each of the 6
  channels its mean over the window, its standard deviation (ddof 0), its mean over the last RECENT_DAYS days (a
  constant the module defines), and the slope of a least squares line through the window, per day. The columns go
  all 6 means, then all 6 standard deviations, then all 6 recent means, then all 6 slopes
- fit_logistic(features, labels, l2) standardizes each feature with its mean and standard deviation (a feature with
  a standard deviation of 0 gets divided by 1), then fits weights and a bias that minimize the summed log loss plus
  l2 / 2 times the squared weights. The bias is not penalized. It returns a LogisticBaseline holding feature_mean,
  feature_sd, weights and bias. Labels must be 0 or 1, include both, and match the features' length, or it raises
  ValueError
- logistic_scores(baseline, features) returns each stage's logit, standardized with the saved mean and standard
  deviation
"""
import numpy as np
import pytest

from contracts.config import load
from evaluation.logistic import RECENT_DAYS, LogisticBaseline, fit_logistic, logistic_scores, summary_features

N_DAYS = load()["timing"]["input_window_days"]
N_CHANNELS = len(load()["channels"]["model"])


def random_problem(n: int, seed: int) -> tuple[np.ndarray, np.ndarray]:
    """Features where the chance of a slip rises with the first feature and falls with the second."""
    rng = np.random.default_rng(seed)
    features = rng.normal(size=(n, 3))
    logits = 2.0 * features[:, 0] - 1.0 * features[:, 1] - 1.0
    labels = (rng.random(n) < 1 / (1 + np.exp(-logits))).astype(float)
    return features, labels


def standardized(baseline: LogisticBaseline, features: np.ndarray) -> np.ndarray:
    """The features as the baseline sees them after standardizing."""
    return (features - baseline.feature_mean) / baseline.feature_sd


def test_summary_features_have_4_per_channel() -> None:
    assert summary_features(np.zeros((5, N_DAYS, N_CHANNELS))).shape == (5, 4 * N_CHANNELS)


def test_summary_features_on_a_hand_worked_window() -> None:
    window = np.zeros((1, N_DAYS, N_CHANNELS))
    window[0, :, 0] = 3.0
    window[0, :, 1] = np.arange(N_DAYS)
    features = summary_features(window)[0].reshape(4, N_CHANNELS)
    means, sds, recent, slopes = features

    assert means[0] == pytest.approx(3.0)
    assert sds[0] == pytest.approx(0.0)
    assert recent[0] == pytest.approx(3.0)
    assert slopes[0] == pytest.approx(0.0)

    assert means[1] == pytest.approx((N_DAYS - 1) / 2)
    assert sds[1] == pytest.approx(np.sqrt((N_DAYS**2 - 1) / 12))
    assert recent[1] == pytest.approx(np.mean(np.arange(N_DAYS - RECENT_DAYS, N_DAYS)))
    assert slopes[1] == pytest.approx(1.0)


def test_the_fit_is_where_the_penalized_loss_is_flat() -> None:
    features, labels = random_problem(500, seed=0)
    l2 = 1.0
    baseline = fit_logistic(features, labels, l2=l2)

    x = standardized(baseline, features)
    p = 1 / (1 + np.exp(-(x @ baseline.weights + baseline.bias)))
    weight_gradient = x.T @ (p - labels) + l2 * baseline.weights
    bias_gradient = np.sum(p - labels)

    assert np.abs(weight_gradient).max() < 1e-6
    assert abs(bias_gradient) < 1e-6


def test_the_fit_finds_a_known_relationship() -> None:
    features, labels = random_problem(20000, seed=1)
    baseline = fit_logistic(features, labels, l2=1e-3)
    weights_per_raw_unit = baseline.weights / baseline.feature_sd

    assert weights_per_raw_unit == pytest.approx([2.0, -1.0, 0.0], abs=0.1)


def test_scores_are_logits_with_the_saved_standardizing() -> None:
    features, labels = random_problem(200, seed=2)
    baseline = fit_logistic(features, labels, l2=1.0)
    new_features = np.random.default_rng(3).normal(size=(7, 3))

    expected = standardized(baseline, new_features) @ baseline.weights + baseline.bias
    assert logistic_scores(baseline, new_features) == pytest.approx(expected)


def test_standardizing_uses_the_features_it_was_fit_on() -> None:
    features, labels = random_problem(200, seed=4)
    baseline = fit_logistic(features, labels, l2=1.0)

    assert baseline.feature_mean == pytest.approx(features.mean(axis=0))
    assert baseline.feature_sd == pytest.approx(features.std(axis=0))


def test_a_constant_feature_does_not_break_the_fit() -> None:
    features, labels = random_problem(200, seed=5)
    features[:, 2] = 4.0
    baseline = fit_logistic(features, labels, l2=1.0)

    assert baseline.feature_sd[2] == 1.0
    assert np.all(np.isfinite(baseline.weights))
    assert np.all(np.isfinite(logistic_scores(baseline, features)))


def test_the_same_data_fits_the_same_model() -> None:
    features, labels = random_problem(300, seed=6)
    first = fit_logistic(features, labels, l2=1.0)
    second = fit_logistic(features, labels, l2=1.0)

    assert np.array_equal(first.weights, second.weights)
    assert first.bias == second.bias


@pytest.mark.parametrize(
    "labels",
    [np.array([0.0, 1.0, 2.0, 0.0]), np.zeros(4), np.ones(4), np.array([0.0, 1.0, 0.0])],
    ids=["not 0 or 1", "no slips", "only slips", "wrong length"],
)
def test_bad_labels_are_refused(labels: np.ndarray) -> None:
    features = np.random.default_rng(7).normal(size=(4, 3))
    with pytest.raises(ValueError):
        fit_logistic(features, labels, l2=1.0)
