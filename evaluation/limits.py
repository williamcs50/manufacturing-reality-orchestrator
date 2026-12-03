"""Control limits shared by the D2 starvation test, the D3 sub-threshold test and the D4 dashboard."""
import pandas as pd


def control_limits(frame: pd.DataFrame, columns: list[str], k: float = 3.0) -> pd.DataFrame:
    """Mean ± k sample standard deviations (ddof=1) per column, one row per column."""
    mean = frame[columns].mean()
    sd = frame[columns].std(ddof=1)
    return pd.DataFrame({"mean": mean, "sd": sd, "lower": mean - k * sd, "upper": mean + k * sd})