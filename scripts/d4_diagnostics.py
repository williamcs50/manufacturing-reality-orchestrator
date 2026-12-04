"""Prints how much a requalification should cut supplier capacity, and how much headroom suppliers need.

For each pair of settings: the nominal slip rate (target about 5%), the ECO churn disturbance's slip rate at
3x for 30 days (target at least 2x nominal), and the share of disturbed stages under every screen (target at
least 80%). The screen is recalibrated for each pair, since each one changes what nominal looks like.

With the argument dashboard, it prints the dashboard baseline's flag rates on val instead.

Run from the repo root: python -m scripts.d4_diagnostics [dashboard]
"""
import sys
from dataclasses import replace

import numpy as np

from evaluation.dashboard import dashboard_flags, first_flag_day, fit_dashboard, peaks
from evaluation.harness import bootstrap_ci, lead_times
from evaluation.limits import screen_limits
from generator.config import GeneratorConfig
from generator.dataset import WINDOW_DAYS, pick_stage, plan_disturbance, prediction_day, window_ending
from generator.simulate import Run, simulate
from tests.test_disturbance import (
    CALIBRATION_SEEDS,
    CALIBRATION_STRIDE_DAYS,
    CHANNELS,
    CONFIG,
    FALSE_ALARM_CEILING,
    SLIP_THRESHOLD,
    stage_slipped,
    windows,
)

VAL_SEEDS = range(10000, 10100)
N_RESAMPLES = 2000
CI_LEVEL = 0.95
CAPACITY_EFFECTS = (0.10, 0.15, 0.20, 0.25)
SUPPLIER_CAPACITIES = (1.25, 1.35)


def screen(config: GeneratorConfig) -> tuple[np.ndarray, np.ndarray]:
    """Lower and upper limits per channel, calibrated on nominal runs of this config."""
    calibration = []
    for seed in CALIBRATION_SEEDS:
        run = simulate(seed, config)
        for last_day in range(WINDOW_DAYS - 1, config.n_days, CALIBRATION_STRIDE_DAYS):
            calibration.append(window_ending(run, last_day, config))
    limits = screen_limits(np.stack(calibration), CHANNELS, FALSE_ALARM_CEILING)
    return limits["lower"].to_numpy(), limits["upper"].to_numpy()


def print_setting(effect: float, capacity: float) -> None:
    """Nominal slip, disturbed slip and share under every screen for one pair of settings."""
    config = replace(CONFIG, disruption_capacity_effect=effect, supplier_capacity=capacity)
    lower, upper = screen(config)
    nominal = np.mean([stage_slipped(simulate(seed, config)) for seed in VAL_SEEDS])
    disturbed_runs = [simulate(seed, config, disturbance=plan_disturbance(seed, config)) for seed in VAL_SEEDS]
    disturbed = np.mean([stage_slipped(run) for run in disturbed_runs])
    w = windows(disturbed_runs)
    under = (~((w < lower) | (w > upper)).any(axis=(1, 2))).mean()
    ratio = disturbed / nominal if nominal else float("inf")
    print(
        f"capacity effect {effect:.2f}, supplier capacity {capacity:.2f}: nominal slip {nominal:.0%}"
        f" | disturbed slip {disturbed:.0%} ({ratio:.1f}x) | under every screen {under:.0%}"
    )


def stage_days(run: Run) -> tuple[int, int]:
    """The picked stage's first window day and its slip day (planned completion + slip threshold + 1)."""
    stage = pick_stage(run, CONFIG)
    return prediction_day(stage) - WINDOW_DAYS + 1, int(stage["planned_end"]) + SLIP_THRESHOLD + 1


def print_dashboard() -> None:
    """Each dashboard chart, fit on the calibration windows and checked on the val stages.

    Prints the share of nominal stages flagged (target at most 5%), the share of disturbed stages flagged
    (the exit test wants under half), recall on the stages that slipped with its bootstrap interval, the
    median lead time on slipped stages that got flagged, and which channels fire.
    """
    calibration = []
    for seed in CALIBRATION_SEEDS:
        run = simulate(seed, CONFIG)
        for last_day in range(WINDOW_DAYS - 1, CONFIG.n_days, CALIBRATION_STRIDE_DAYS):
            calibration.append(window_ending(run, last_day, CONFIG))
    calibration = np.stack(calibration)

    nominal_runs = [simulate(seed, CONFIG) for seed in VAL_SEEDS]
    disturbed_runs = [simulate(seed, CONFIG, disturbance=plan_disturbance(seed, CONFIG)) for seed in VAL_SEEDS]
    nominal, disturbed = windows(nominal_runs), windows(disturbed_runs)
    all_runs = nominal_runs + disturbed_runs
    slipped = np.array([stage_slipped(run) for run in all_runs])
    first_days, slip_days = np.array([stage_days(run) for run in all_runs], dtype=float).T
    pooled = np.concatenate([nominal, disturbed])

    print(f"val seeds {VAL_SEEDS.start} to {VAL_SEEDS.stop - 1}, {slipped.sum()} of {slipped.size} stages slipped")
    for kind in ("ewma", "cusum"):
        dashboard = fit_dashboard(calibration, kind, FALSE_ALARM_CEILING)
        caught = dashboard_flags(dashboard, pooled)[slipped].astype(float)
        low, high = bootstrap_ci(caught, np.mean, N_RESAMPLES, CI_LEVEL, seed=0)
        flag_days = first_days + first_flag_day(dashboard, pooled)
        leads = lead_times(flag_days[slipped], slip_days[slipped])
        fired = peaks(dashboard, disturbed) >= dashboard.limit
        by_channel = ", ".join(f"{channel} {share:.0%}" for channel, share in zip(CHANNELS, fired.mean(axis=0)))
        print(
            f"{kind}: nominal flagged {dashboard_flags(dashboard, nominal).mean():.0%}"
            f" | disturbed flagged {dashboard_flags(dashboard, disturbed).mean():.0%}"
            f" | recall on slipped stages {caught.mean():.0%} ({low:.0%} to {high:.0%})"
            f" | median lead time {np.median(leads):.0f} days over {leads.size} caught slips"
            f" (range {leads.min():.0f} to {leads.max():.0f})"
        )
        print(f"  disturbed stages where each channel fires: {by_channel}")


if __name__ == "__main__":
    if "dashboard" in sys.argv[1:]:
        print_dashboard()
    else:
        for capacity in SUPPLIER_CAPACITIES:
            for effect in CAPACITY_EFFECTS:
                print_setting(effect, capacity)
