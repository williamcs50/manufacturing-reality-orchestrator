"""The dashboard baseline: a smoothed chart on each channel, and a stage is flagged if any channel's chart fires."""
from dataclasses import dataclass

import numpy as np

from evaluation.harness import flag_threshold

DASHBOARD_KINDS = ("ewma", "cusum")
DASHBOARD_KIND = "ewma"
MOVING_AVERAGE_WEIGHT = 0.2
CUMULATIVE_SUM_SLACK = 0.5


@dataclass(frozen=True)
class Dashboard:
    """A fitted dashboard: the chart kind, and each channel's nominal mean, standard deviation and limit."""

    kind: str
    mean: np.ndarray
    sd: np.ndarray
    limit: np.ndarray


def chart(
    windows: np.ndarray,
    mean: np.ndarray,
    sd: np.ndarray,
    kind: str,
    weight: float = MOVING_AVERAGE_WEIGHT,
    slack: float = CUMULATIVE_SUM_SLACK,
) -> np.ndarray:
    """Each channel's chart value on each day, shaped like windows (windows, days, channels).

    Channels are standardized first. "ewma" is an exponentially weighted moving average starting at 0.
    "cusum" is a two sided cumulative sum: the larger of the upward and downward sums, each floored at 0.
    """
    z = (np.asarray(windows, dtype=float) - mean) / sd
    out = np.zeros_like(z)

    if kind == "ewma":
        level = np.zeros_like(z[:, 0, :])
        for day in range(z.shape[1]):
            level = weight * z[:, day, :] + (1 - weight) * level
            out[:, day, :] = level
        return out

    if kind == "cusum":
        up = np.zeros_like(z[:, 0, :])
        down = np.zeros_like(z[:, 0, :])
        for day in range(z.shape[1]):
            up = np.maximum(0.0, up + z[:, day, :] - slack)
            down = np.maximum(0.0, down - z[:, day, :] - slack)
            out[:, day, :] = np.maximum(up, down)
        return out

    raise ValueError(f"unknown chart kind: {kind}")


def peaks(dashboard: Dashboard, windows: np.ndarray) -> np.ndarray:
    """Each window's largest chart value per channel, shaped (windows, channels)."""
    return np.abs(chart(windows, dashboard.mean, dashboard.sd, dashboard.kind)).max(axis=1)


def fit_dashboard(nominal_windows: np.ndarray, kind: str, false_alarm: float) -> Dashboard:
    """Fit on nominal windows only, so that any channel fires on at most false_alarm of them.

    Each channel gets false_alarm ÷ channels of the budget, the same split as the D3 screen.
    """
    nominal_windows = np.asarray(nominal_windows, dtype=float)
    n_channels = nominal_windows.shape[2]
    days = nominal_windows.reshape(-1, n_channels)
    mean = days.mean(axis=0)
    sd = days.std(axis=0, ddof=1)

    unfitted = Dashboard(kind, mean, sd, np.zeros(n_channels))
    nominal_peaks = peaks(unfitted, nominal_windows)
    limit = np.array([flag_threshold(nominal_peaks[:, c], false_alarm / n_channels) for c in range(n_channels)])
    return Dashboard(kind, mean, sd, limit)


def dashboard_flags(dashboard: Dashboard, windows: np.ndarray) -> np.ndarray:
    """Whether each window gets flagged: True if any channel's chart reaches its limit on any day."""
    return (peaks(dashboard, windows) >= dashboard.limit).any(axis=1)


def dashboard_scores(dashboard: Dashboard, windows: np.ndarray) -> np.ndarray:
    """One score per window: how far its worst channel got past that channel's limit, as a multiple of the limit.

    A score of 1 or more is exactly when dashboard_flags fires. Gate 1 uses the score so the dashboard's cutoff
    can be set on val negatives with the same flag_threshold as the transformer.
    """
    return (peaks(dashboard, windows) / dashboard.limit).max(axis=1)


def first_flag_day(dashboard: Dashboard, windows: np.ndarray) -> np.ndarray:
    """The first day in each window (0 to 59) when any channel reaches its limit, or NaN if none does."""
    chart_values = np.abs(chart(windows, dashboard.mean, dashboard.sd, dashboard.kind))
    fired = (chart_values >= dashboard.limit).any(axis=2)
    first = fired.argmax(axis=1).astype(float)
    first[~fired.any(axis=1)] = np.nan
    return first
