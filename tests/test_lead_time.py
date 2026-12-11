"""D9 tests for lead time from sliding windows, written before any of it exists.

The interface these tests expect:
- first_flag_index(scores, threshold) in evaluation/harness.py takes scores shaped (stages, days) and returns, for
  each stage, the index of the first day its score is at or above the threshold, as a float, or NaN if it never is.
  Scores that aren't 2D raise ValueError
- window_ending(run, last_day, config, n_days) in generator/dataset.py cuts n_days days instead of the usual 60
- HISTORY_DAYS in generator/loader.py is 2 windows minus 1 day (119), so sliding one 60 day window across it gives
  60 windows, ending 59 days before the prediction day up to the prediction day itself
- build_histories(seeds, config, disturbance="eco_churn") returns each stage's last HISTORY_DAYS days, shaped
  (stages, HISTORY_DAYS, 6), ending on the prediction day. load_histories(name, config, disturbance="eco_churn")
  caches it, and refuses a supplier copy of any split but test with ValueError
- sliding_windows(histories, window_days) returns every window_days window in each history, oldest first, shaped
  (stages, windows, window_days, channels)
"""
import numpy as np
import pytest

from contracts.config import load
from evaluation.harness import first_flag_index
from generator.config import GeneratorConfig
from generator.dataset import pick_stage, prediction_day, window_ending
from generator.loader import HISTORY_DAYS, build_histories, build_stages, load_histories, sliding_windows
from generator.simulate import simulate
from generator.splits import OPEN_TEST_ENV

CONFIG = GeneratorConfig()
SEEDS = range(20000, 20010)
WINDOW_DAYS = load()["timing"]["input_window_days"]
N_CHANNELS = len(load()["channels"]["model"])


def test_first_flag_index_finds_the_first_day_at_or_above_the_threshold() -> None:
    scores = np.array([[0.0, 1.0, 3.0, 2.0], [0.0, 0.0, 0.0, 0.0], [5.0, 0.0, 0.0, 0.0], [0.0, 2.0, 0.0, 0.0]])
    first = first_flag_index(scores, threshold=2.0)
    np.testing.assert_array_equal(first, [2.0, np.nan, 0.0, 1.0])


def test_first_flag_index_refuses_scores_that_are_not_2d() -> None:
    with pytest.raises(ValueError):
        first_flag_index(np.zeros(4), threshold=1.0)


def test_history_days_fits_two_windows_sharing_a_day() -> None:
    assert HISTORY_DAYS == 2 * WINDOW_DAYS - 1


def test_a_longer_window_ends_with_the_usual_one() -> None:
    run = simulate(SEEDS[0], CONFIG)
    last_day = prediction_day(pick_stage(run, CONFIG))
    longer = window_ending(run, last_day, CONFIG, n_days=HISTORY_DAYS)
    assert longer.shape == (HISTORY_DAYS, N_CHANNELS)
    np.testing.assert_array_equal(longer[-WINDOW_DAYS:], window_ending(run, last_day, CONFIG))


def test_sliding_windows_steps_one_day_at_a_time() -> None:
    histories = np.random.default_rng(0).normal(size=(3, HISTORY_DAYS, N_CHANNELS))
    windows = sliding_windows(histories, WINDOW_DAYS)
    assert windows.shape == (3, HISTORY_DAYS - WINDOW_DAYS + 1, WINDOW_DAYS, N_CHANNELS)
    for k in (0, 17, HISTORY_DAYS - WINDOW_DAYS):
        np.testing.assert_array_equal(windows[:, k], histories[:, k : k + WINDOW_DAYS])


def test_each_history_ends_with_the_stage_window_the_model_reads() -> None:
    histories = build_histories(SEEDS, CONFIG)
    assert histories.shape == (len(SEEDS), HISTORY_DAYS, N_CHANNELS)
    np.testing.assert_allclose(histories[:, -WINDOW_DAYS:], build_stages(SEEDS, CONFIG).windows, rtol=1e-6)


def test_the_supplier_history_ends_with_the_supplier_window(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(OPEN_TEST_ENV, "1")
    histories = build_histories(SEEDS, CONFIG, disturbance="supplier")
    windows = build_stages(SEEDS, CONFIG, disturbance="supplier").windows
    np.testing.assert_allclose(histories[:, -WINDOW_DAYS:], windows, rtol=1e-6)


def test_only_test_gets_a_supplier_history() -> None:
    with pytest.raises(ValueError):
        load_histories("val", CONFIG, disturbance="supplier")
