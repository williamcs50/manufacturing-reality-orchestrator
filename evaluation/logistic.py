"""The logistic regression baseline: one linear model across all systems, on summary features of the same 6 channels."""
from dataclasses import dataclass

import numpy as np

RECENT_DAYS = 10
MAX_ITERATIONS = 100
TOLERANCE = 1e-10


@dataclass(frozen=True)
class LogisticBaseline:
    """A fitted model: the train features' mean and standard deviation, then one weight per feature and a bias."""

    feature_mean: np.ndarray
    feature_sd: np.ndarray
    weights: np.ndarray
    bias: float


def summary_features(windows: np.ndarray) -> np.ndarray:
    """Four numbers per channel: its mean, its spread, its level over the last RECENT_DAYS days, and its slope.

    windows is (stages, days, channels). The result is (stages, 4 * channels), with all the means first, then all the
    standard deviations, then all the recent means, then all the slopes per day.
    """
    windows = np.asarray(windows, dtype=float)
    days = np.arange(windows.shape[1]) - (windows.shape[1] - 1) / 2
    slopes = np.einsum("d,ndc->nc", days, windows) / np.sum(days**2)
    return np.concatenate(
        [windows.mean(axis=1), windows.std(axis=1), windows[:, -RECENT_DAYS:].mean(axis=1), slopes], axis=1
    )


def fit_logistic(features: np.ndarray, labels: np.ndarray, l2: float) -> LogisticBaseline:
    """Fits weights and a bias by Newton's method, minimizing the summed log loss plus l2 / 2 times the squared weights.

    Each feature is standardized first, so one l2 treats every feature the same. The bias is not penalized.
    """
    features = np.asarray(features, dtype=float)
    labels = np.asarray(labels, dtype=float)

    if labels.shape != (features.shape[0],):
        raise ValueError(f"labels must have one value per stage, got {labels.shape} for {features.shape[0]} stages")

    if not np.isin(labels, [0, 1]).all():
        raise ValueError("labels must be 0 or 1")

    if labels.min() == labels.max():
        raise ValueError("labels must include both stages that slipped and stages that didn't")

    feature_mean = features.mean(axis=0)
    feature_sd = features.std(axis=0)
    feature_sd = np.where(feature_sd == 0, 1.0, feature_sd)

    x = np.column_stack([(features - feature_mean) / feature_sd, np.ones(len(features))])
    penalty = np.full(x.shape[1], l2)
    penalty[-1] = 0.0
    theta = np.zeros(x.shape[1])

    for _ in range(MAX_ITERATIONS):
        p = 1 / (1 + np.exp(-(x @ theta)))
        gradient = x.T @ (p - labels) + penalty * theta
        hessian = (x * (p * (1 - p))[:, None]).T @ x + np.diag(penalty)
        step = np.linalg.solve(hessian, gradient)
        theta = theta - step
        if np.abs(step).max() < TOLERANCE:
            break

    return LogisticBaseline(feature_mean=feature_mean, feature_sd=feature_sd, weights=theta[:-1], bias=float(theta[-1]))


def logistic_scores(baseline: LogisticBaseline, features: np.ndarray) -> np.ndarray:
    """Each stage's logit, with its features standardized by the train mean and standard deviation."""
    standardized = (np.asarray(features, dtype=float) - baseline.feature_mean) / baseline.feature_sd
    return standardized @ baseline.weights + baseline.bias
