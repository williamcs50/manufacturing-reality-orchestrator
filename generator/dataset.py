"""Turns a simulated run into model inputs: picks the run's stage and cuts its 60 day window."""
import numpy as np
import pandas as pd

from contracts.config import load
from generator.config import GeneratorConfig
from generator.simulate import Run

CHANNELS = load()["channels"]["model"]
WINDOW_DAYS = load()["timing"]["input_window_days"]
PREDICTION_POINT = load()["timing"]["prediction_point_days_before_planned"]
SLIP_THRESHOLD = load()["timing"]["slip_threshold_days"]
FAMILY_CHANNELS = {"receipt_lateness", "receipt_variance", "eco_churn"}
MILL_CHANNELS = {"dwell", "cycle_time"}


def prediction_day(stage: pd.Series) -> int:
    """The day the model makes its prediction: 21 working days before the stage's planned end."""
    return int(stage["planned_end"]) - PREDICTION_POINT


def pick_stage(run: Run, config: GeneratorConfig) -> pd.Series:
    """The one stage this run contributes: the middle one among stages whose window starts
    after the warmup and whose slip is known by the end of the run."""
    stages = run.stages
    window_fits = stages["planned_end"] - PREDICTION_POINT - (WINDOW_DAYS - 1) >= 0
    outcome_known = stages["planned_end"] + SLIP_THRESHOLD < config.n_days - 1
    candidates = stages[window_fits & outcome_known].sort_values("start_day")
    return candidates.iloc[len(candidates) // 2]


def stage_window(run: Run, stage: pd.Series, config: GeneratorConfig) -> np.ndarray:
    """The stage's input: 60 days by 6 channels, in contract order, ending on the prediction day."""
    last_day = prediction_day(stage)
    days = list(range(last_day - WINDOW_DAYS + 1, last_day + 1))
    families = run.family_daily
    family = families[families["family"] == config.critical_family].set_index("day")
    cells = run.cell_daily.set_index(["cell", "day"])
    assembly = config.n_cells - 1
    columns = []
    for channel in CHANNELS:
        if channel in FAMILY_CHANNELS:
            columns.append(family.loc[days, channel])
        elif channel in MILL_CHANNELS:
            columns.append(cells.loc[config.mill_cell].loc[days, channel])
        else:
            columns.append(cells.loc[assembly].loc[days, channel])
    return np.column_stack([column.to_numpy(dtype=float) for column in columns])
