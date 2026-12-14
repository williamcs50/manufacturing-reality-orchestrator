"""The evaluation harness: recall at the false alarm ceiling, and bootstrap confidence intervals for it."""
from collections.abc import Callable

import numpy as np

N_RESAMPLES = 2000
ROUNDING_GUARD = 1e-9


def flag_threshold(negative_scores: np.ndarray, ceiling: float) -> float:
    """The score cutoff that flags as many non-slipping stages as the ceiling allows, and never more.

    A stage is flagged when its score is at or above the threshold.
    """
    negative_scores = np.asanyarray(negative_scores, dtype=float)

    if negative_scores.ndim != 1:
        raise ValueError("negative_scores must be 1D")

    if negative_scores.size == 0:
        raise ValueError("negative_scores must be non empty")

    if not np.all(np.isfinite(negative_scores)):
        raise ValueError("negative_scores must contain only finite values")

    if not 0 <= ceiling <= 1:
        raise ValueError("ceiling must be between 0 and 1")

    k = int(np.floor(ceiling * negative_scores.size + ROUNDING_GUARD))

    if k == 0:
        return float(np.nextafter(negative_scores.max(), np.inf))

    sorted_scores = np.sort(negative_scores)[::-1]
    threshold = sorted_scores[k - 1]

    if np.count_nonzero(negative_scores >= threshold) > k:
        threshold = np.nextafter(threshold, np.inf)

    return float(threshold)


def recall_at_threshold(scores: np.ndarray, labels: np.ndarray, threshold: float) -> float:
    """The share of slipped stages (label 1) whose score is at or above the threshold."""
    scores = np.asanyarray(scores, dtype=float)
    labels = np.asanyarray(labels)

    if scores.shape != labels.shape:
        raise ValueError("scores and labels must be the same length")

    slipped = labels == 1

    if not slipped.any():
        raise ValueError("recall is undefined when no stage slipped")

    return float((scores[slipped] >= threshold).mean())


def bootstrap_ci(
    values: np.ndarray,
    statistic: Callable[[np.ndarray], float],
    n_resamples: int,
    level: float,
    seed: int,
) -> tuple[float, float]:
    """A confidence interval for statistic(values), from resampling the values with replacement."""
    values = np.asarray(values)

    if values.size == 0:
        raise ValueError("values must be non empty")

    if not 0 < level < 1:
        raise ValueError("level must be between 0 and 1")

    rng = np.random.default_rng(seed)
    n = len(values)
    estimates = np.empty(n_resamples)

    for i in range(n_resamples):
        resample = values[rng.integers(0, n, size=n)]
        estimates[i] = statistic(resample)

    tail = (1 - level) / 2 * 100
    low, high = np.percentile(estimates, [tail, 100 - tail])
    return float(low), float(high)


def paired_recall_difference_ci(
    a_flags: np.ndarray,
    b_flags: np.ndarray,
    labels: np.ndarray,
    n_resamples: int,
    level: float,
    seed: int,
) -> tuple[float, float]:
    """A confidence interval for method A's recall minus method B's.

    Each resample draws one set of stages and scores both methods on it, so they're always compared on
    the same stages.
    """
    a_flags = np.asarray(a_flags, dtype=bool)
    b_flags = np.asarray(b_flags, dtype=bool)
    labels = np.asarray(labels)

    if not a_flags.shape == b_flags.shape == labels.shape:
        raise ValueError("a_flags, b_flags and labels must be the same length")

    if not (labels == 1).any():
        raise ValueError("recall is undefined when no stage slipped")

    rng = np.random.default_rng(seed)
    n = len(labels)
    differences = np.empty(n_resamples)

    for i in range(n_resamples):
        pick = rng.integers(0, n, size=n)
        slipped = labels[pick] == 1
        if not slipped.any():
            raise ValueError("a resample drew no slipped stages, so the sample is too small for this interval")
        differences[i] = a_flags[pick][slipped].mean() - b_flags[pick][slipped].mean()

    tail = (1 - level) / 2 * 100
    low, high = np.percentile(differences, [tail, 100 - tail])
    return float(low), float(high)


def lead_times(flag_days: np.ndarray, slip_days: np.ndarray) -> np.ndarray:
    """Working days from each slipped stage's first flag to its slip day, for the stages that got flagged.

    A stage never flagged has flag day NaN and is left out. The slip day is planned completion + 6.
    """
    flag_days = np.asarray(flag_days, dtype=float)
    slip_days = np.asarray(slip_days, dtype=float)

    if flag_days.shape != slip_days.shape:
        raise ValueError("flag_days and slip_days must be the same length")

    flagged = ~np.isnan(flag_days)
    leads = slip_days[flagged] - flag_days[flagged]

    if (leads < 0).any():
        raise ValueError("a flag lands after its stage's slip day")

    return leads


def first_flag_index(scores: np.ndarray, threshold: float) -> np.ndarray:
    """For scores shaped (stages, days), the first day each stage's score is at or above the threshold, or NaN.

    Days are indexed from 0, oldest first. A stage whose score never reaches the threshold gets NaN.
    """
    scores = np.asarray(scores, dtype=float)

    if scores.ndim != 2:
        raise ValueError(f"scores must be 2D, shaped (stages, days), got {scores.ndim}D")

    fired = scores >= threshold
    first = fired.argmax(axis=1).astype(float)
    first[~fired.any(axis=1)] = np.nan
    return first
