"""D8 tests for the corroboration gate, written before gate/corroboration.py exists.

The interface these tests expect from gate/corroboration.py:
- gate_passes(requalifications, window_days) takes requalification counts shaped (stages, 60), one column per day
  of the window with the prediction day last, and returns one bool per stage: True if at least one requalification
  landed in the last window_days days. A window under 1 day or longer than the 60 days given raises ValueError
"""
import numpy as np
import pytest

from gate.corroboration import gate_passes
from generator.dataset import WINDOW_DAYS


def one_requalification(days_before: int) -> np.ndarray:
    """One stage with a single requalification the given number of days before the prediction day."""
    counts = np.zeros((1, WINDOW_DAYS), dtype=int)
    counts[0, WINDOW_DAYS - 1 - days_before] = 1
    return counts


def test_a_requalification_on_the_prediction_day_passes_every_window() -> None:
    for window_days in (1, 5, 20, WINDOW_DAYS):
        assert gate_passes(one_requalification(0), window_days).tolist() == [True]


def test_the_window_covers_exactly_the_last_window_days_days() -> None:
    assert gate_passes(one_requalification(9), window_days=10).tolist() == [True]
    assert gate_passes(one_requalification(10), window_days=10).tolist() == [False]


def test_no_requalification_never_passes() -> None:
    assert gate_passes(np.zeros((3, WINDOW_DAYS), dtype=int), window_days=WINDOW_DAYS).tolist() == [False, False, False]


def test_each_stage_gets_its_own_answer() -> None:
    counts = np.concatenate([one_requalification(2), one_requalification(30), np.zeros((1, WINDOW_DAYS), dtype=int)])
    assert gate_passes(counts, window_days=20).tolist() == [True, False, False]


def test_several_requalifications_count_the_same_as_one() -> None:
    counts = one_requalification(3) * 4
    assert gate_passes(counts, window_days=5).tolist() == [True]


@pytest.mark.parametrize("window_days", [0, WINDOW_DAYS + 1])
def test_a_window_outside_the_days_given_is_refused(window_days: int) -> None:
    with pytest.raises(ValueError, match="window"):
        gate_passes(one_requalification(0), window_days)
