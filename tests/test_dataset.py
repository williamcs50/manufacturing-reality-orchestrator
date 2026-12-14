"""D3 tests for turning a run into model inputs, written before generator/dataset.py exists."""
import numpy as np
import pandas as pd
import pytest

from contracts.config import load
from generator.config import GeneratorConfig
from generator.dataset import (
    CALIBRATION_SEEDS,
    CALIBRATION_STRIDE_DAYS,
    MILL_CHANNELS,
    calibration_windows,
    pick_stage,
    prediction_day,
    stage_window,
    window_ending,
)
from generator.simulate import Run, simulate

CONFIG = GeneratorConfig()
CHANNELS = load()["channels"]["model"]
WINDOW = load()["timing"]["input_window_days"]
ASSEMBLY = CONFIG.n_cells - 1
FAMILY_CHANNELS = {name for name in CHANNELS if load()["channels"]["systems"][name] != "Opcenter"}


@pytest.fixture(scope="module")
def run() -> Run:
    """One nominal run shared by every test in this file."""
    return simulate(3, CONFIG)


@pytest.fixture(scope="module")
def stage(run: Run) -> pd.Series:
    """The stage picked from that run."""
    return pick_stage(run, CONFIG)


def expected_row(run: Run, day: int) -> list[float]:
    """The 6 channel values for one day, read straight from the run's tables."""
    families = run.family_daily
    family_row = families[(families["day"] == day) & (families["family"] == CONFIG.critical_family)].iloc[0]
    cells = run.cell_daily[run.cell_daily["day"] == day].set_index("cell")
    row = []
    for channel in CHANNELS:
        if channel in FAMILY_CHANNELS:
            row.append(family_row[channel])
        elif channel in MILL_CHANNELS:
            row.append(cells.loc[CONFIG.mill_cell, channel])
        else:
            row.append(cells.loc[ASSEMBLY, channel])
    return row


def blank_after(table: pd.DataFrame, day: int) -> pd.DataFrame:
    """A copy of the table with every value after the given day replaced by NaN."""
    table = table.copy()
    value_columns = [c for c in table.columns if c not in ("day", "family", "cell")]
    table[value_columns] = table[value_columns].astype(float)
    table.loc[table["day"] > day, value_columns] = np.nan
    return table


def test_window_shape(run: Run, stage: pd.Series) -> None:
    assert stage_window(run, stage, CONFIG).shape == (WINDOW, len(CHANNELS))


def test_picked_stage_window_fits_after_warmup(stage: pd.Series) -> None:
    assert prediction_day(stage) - (WINDOW - 1) >= 0


def test_window_reads_the_right_family_and_cells(run: Run, stage: pd.Series) -> None:
    window = stage_window(run, stage, CONFIG)
    last_day = prediction_day(stage)
    np.testing.assert_allclose(window[-1], expected_row(run, last_day))
    np.testing.assert_allclose(window[0], expected_row(run, last_day - (WINDOW - 1)))


def test_window_ignores_days_after_prediction_point(run: Run, stage: pd.Series) -> None:
    last_day = prediction_day(stage)
    blanked = Run(
        family_daily=blank_after(run.family_daily, last_day),
        cell_daily=blank_after(run.cell_daily, last_day),
        events=run.events,
        stages=run.stages,
    )
    window = stage_window(blanked, stage, CONFIG)
    assert not np.isnan(window).any()
    np.testing.assert_array_equal(window, stage_window(run, stage, CONFIG))


def test_calibration_windows_are_spaced_evenly_through_each_nominal_run() -> None:
    seeds = CALIBRATION_SEEDS[:2]
    windows = calibration_windows(CONFIG, seeds)
    last_days = list(range(WINDOW - 1, CONFIG.n_days, CALIBRATION_STRIDE_DAYS))
    assert windows.shape == (len(seeds) * len(last_days), WINDOW, len(CHANNELS))
    first_run = simulate(seeds[0], CONFIG)
    np.testing.assert_array_equal(windows[0], window_ending(first_run, last_days[0], CONFIG))
    np.testing.assert_array_equal(windows[len(last_days) - 1], window_ending(first_run, last_days[-1], CONFIG))
