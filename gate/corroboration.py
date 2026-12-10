"""The corroboration gate: a flag only passes if Epsilon3 recorded a requalification on family 0 in the window."""
import numpy as np


def gate_passes(requalifications: np.ndarray, window_days: int) -> np.ndarray:
    """True for each stage with at least one requalification in the last window_days days of its window."""
    if window_days < 1 or window_days > requalifications.shape[1]:
        raise ValueError(f"window_days must be between 1 and {requalifications.shape[1]}, got {window_days}")
    return requalifications[:, -window_days:].sum(axis=1) > 0
