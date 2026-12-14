"""Control limits shared by the D2 starvation test, the D3 sub-threshold test and the D4 dashboard."""
import numpy as np
import pandas as pd

CONTROL_LIMIT_SD = 3.0


def control_limits(frame: pd.DataFrame, columns: list[str], k: float = CONTROL_LIMIT_SD) -> pd.DataFrame:
    """Mean ± k sample standard deviations (ddof=1) per column, one row per column."""
    mean = frame[columns].mean()
    sd = frame[columns].std(ddof=1)
    return pd.DataFrame({"mean": mean, "sd": sd, "lower": mean - k * sd, "upper": mean + k * sd})


def screen_limits(windows: np.ndarray, columns: list[str], false_alarm: float) -> pd.DataFrame:
    """A ±k standard deviation screen per channel, one row per channel.

    windows is nominal data shaped (windows, days, channels). Each channel gets its own k, set so that
    channel alone crosses on false_alarm ÷ channels of the windows. Splitting the rate across channels
    keeps the share of windows where any channel crosses at or below false_alarm.
    """
    days = pd.DataFrame(windows.reshape(-1, len(columns)), columns=columns)
    spread = control_limits(days, columns, k=1.0)
    mean, sd = spread["mean"].to_numpy(), spread["sd"].to_numpy()
    worst = (np.abs(windows - mean) / sd).max(axis=1)
    k = np.quantile(worst, 1 - false_alarm / len(columns), axis=0)
    return pd.DataFrame({"mean": mean, "sd": sd, "k": k, "lower": mean - k * sd, "upper": mean + k * sd}, index=columns)
