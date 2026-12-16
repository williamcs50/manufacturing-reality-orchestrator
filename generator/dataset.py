"""Turns a simulated run into model inputs: picks the run's stage and cuts its 60 day window."""
from typing import Any

import numpy as np
import pandas as pd

from contracts.config import load
from generator.config import EcoChurnDisturbance, GeneratorConfig, SupplierCapacityDisturbance
from generator.simulate import ONSET_STREAM, Run, random_stream, simulate
from generator.splits import require_test_unlocked

CHANNELS = load()["channels"]["model"]
SYSTEMS = load()["channels"]["systems"]
WINDOW_DAYS = load()["timing"]["input_window_days"]
PREDICTION_POINT = load()["timing"]["prediction_point_days_before_planned"]
SLIP_THRESHOLD = load()["timing"]["slip_threshold_days"]
DAYS_TO_SLIP = PREDICTION_POINT + SLIP_THRESHOLD + 1
FAMILY_CHANNELS = {name for name in CHANNELS if SYSTEMS[name] != "Opcenter"}
MILL_CHANNELS = {"dwell", "cycle_time"}
ROOT_SYSTEM = {EcoChurnDisturbance: SYSTEMS["eco_churn"], SupplierCapacityDisturbance: SYSTEMS["receipt_lateness"]}
CALIBRATION_SEEDS = range(6000, 6100)
CALIBRATION_STRIDE_DAYS = 20


def prediction_day(stage: pd.Series) -> int:
    """The day the model makes its prediction: PREDICTION_POINT working days before the stage's planned end."""
    return int(stage["planned_end"]) - PREDICTION_POINT


def pick_stage(run: Run, config: GeneratorConfig) -> pd.Series:
    """The one stage this run contributes: the middle one among stages whose window starts
    after the warmup and whose slip is known by the end of the run."""
    stages = run.stages
    window_fits = stages["planned_end"] - PREDICTION_POINT - (WINDOW_DAYS - 1) >= 0
    outcome_known = stages["planned_end"] + SLIP_THRESHOLD < config.n_days - 1
    candidates = stages[window_fits & outcome_known].sort_values("start_day")
    if candidates.empty:
        raise ValueError(
            "No stage has a window that fits after the warmup and an outcome known by the end of the run. "
            "Check n_days, warmup_days and the stage settings in GeneratorConfig."
        )
    return candidates.iloc[len(candidates) // 2]


def stage_window(run: Run, stage: pd.Series, config: GeneratorConfig) -> np.ndarray:
    """The stage's input: 60 days by 6 channels, in contract order, ending on the prediction day."""
    return window_ending(run, prediction_day(stage), config)


def window_ending(run: Run, last_day: int, config: GeneratorConfig, n_days: int = WINDOW_DAYS) -> np.ndarray:
    """The n_days days ending on last_day, shaped (n_days, channels), with the channels in contract order."""
    days = list(range(last_day - n_days + 1, last_day + 1))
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


def calibration_windows(config: GeneratorConfig, seeds: range = CALIBRATION_SEEDS) -> np.ndarray:
    """Nominal windows for fitting limits: one ending every 20 days of each undisturbed run, run by run.

    The default seeds sit inside train, but they share nothing with val, calibrate or test, where every method is
    compared, so limits fit here never see a stage that gets scored. Every run here is undisturbed, even for seeds
    that train disturbs. With the default 100 seeds that's 1,100 windows of normal behavior.
    """
    windows = []
    for seed in seeds:
        run = simulate(seed, config)
        for last_day in range(WINDOW_DAYS - 1, config.n_days, CALIBRATION_STRIDE_DAYS):
            windows.append(window_ending(run, last_day, config))
    return np.stack(windows)


def target_prediction_day(config: GeneratorConfig) -> int:
    """The prediction day of the stage pick_stage will choose, worked out from the release schedule
    without running a simulation. Stages are released on a fixed schedule with plans set at release,
    so every run picks the same serial number."""
    planned_days = config.units_per_stage // config.units_per_day_per_stage + config.planning_margin_days
    releases = range(0, config.warmup_days + config.n_days, config.release_interval_days)
    planned_ends = [release + planned_days - config.warmup_days for release in releases]
    candidates = [
        end for end in planned_ends
        if end - PREDICTION_POINT - (WINDOW_DAYS - 1) >= 0 and end + SLIP_THRESHOLD < config.n_days - 1
    ]
    return sorted(candidates)[len(candidates) // 2] - PREDICTION_POINT


def plan_disturbance(seed: int, config: GeneratorConfig) -> EcoChurnDisturbance:
    """The ECO churn disturbance for one seed: it starts a random 10 to 40 days before the picked
    stage's prediction day. The lead comes from a fifth random stream, so the four streams the
    simulation uses stay exactly the same."""
    return EcoChurnDisturbance(
        family=config.critical_family,
        onset_day=disturbance_onset(seed, config),
        n_days=config.disturbance_days,
        rate_multiplier=config.disturbance_rate_multiplier,
    )


def plan_supplier_disturbance(seed: int, config: GeneratorConfig) -> SupplierCapacityDisturbance:
    """The held out supplier capacity disturbance for one seed. It only exists in test copies, so it
    refuses unless the D9 flag is set."""
    require_test_unlocked()
    return build_supplier_disturbance(seed, config)


def build_supplier_disturbance(seed: int, config: GeneratorConfig) -> SupplierCapacityDisturbance:
    """The supplier capacity disturbance's recipe for one seed, without the D9 lock. Only the D3 checks call it
    directly, on seeds outside val, calibrate and test. Its onset follows the same rule as the ECO churn disturbance."""
    return SupplierCapacityDisturbance(
        family=config.critical_family,
        onset_day=disturbance_onset(seed, config),
        n_days=config.supplier_loss_days,
        capacity_floor=config.supplier_capacity_floor,
        requal_rate=config.backup_requal_rate,
    )


def disturbance_onset(seed: int, config: GeneratorConfig) -> int:
    """A random number of days from config.disturbance_lead_days before the picked stage's prediction day."""
    lead_rng = random_stream(seed, ONSET_STREAM)
    low, high = config.disturbance_lead_days
    return target_prediction_day(config) - int(lead_rng.integers(low, high + 1))


def stage_labels(
    run: Run,
    stage: pd.Series,
    config: GeneratorConfig,
    disturbance: EcoChurnDisturbance | SupplierCapacityDisturbance | None = None,
) -> dict[str, Any]:
    """The stage's labels. None is ever a model input, and slipped is what the models train on.

    slip_size is a lower bound for a stage still open at the end of the run. affected_cells is defined by
    the chain's design for v1: the slowed cells, plus assembly if the stage slipped.
    """
    actual_end = stage["actual_end"]
    planned_end = int(stage["planned_end"])
    finished = not pd.isna(actual_end)
    slip_size = int(actual_end) - planned_end if finished else (config.n_days - 1) - planned_end
    slipped = slip_size > SLIP_THRESHOLD
    if disturbance is None:
        return {"slipped": slipped, "slip_size": slip_size, "root": None, "onset": None, "affected_cells": []}
    assembly = config.n_cells - 1
    return {
        "slipped": slipped,
        "slip_size": slip_size,
        "root": f"{ROOT_SYSTEM[type(disturbance)]}, family {disturbance.family}",
        "onset": disturbance.onset_day,
        "affected_cells": list(config.slowed_cells) + ([assembly] if slipped else []),
    }
