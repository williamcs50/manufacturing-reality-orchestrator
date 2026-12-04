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

from evaluation.dashboard import dashboard_flags, fit_dashboard, peaks
from evaluation.limits import screen_limits
from generator.config import GeneratorConfig
from generator.dataset import WINDOW_DAYS, plan_disturbance, window_ending
from generator.simulate import simulate
from tests.test_disturbance import (
    CALIBRATION_SEEDS,
    CALIBRATION_STRIDE_DAYS,
    CHANNELS,
    CONFIG,
    FALSE_ALARM_CEILING,
    stage_slipped,
    windows,
)

VAL_SEEDS = range(10000, 10100)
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


def print_dashboard() -> None:
    """Each dashboard chart, fit on the calibration windows and checked on the val stages.

    Prints the share of nominal stages flagged (target at most 5%), the share of disturbed stages flagged
    (the exit test wants under half), recall on the stages that slipped, and which channels fire.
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
    slipped = np.array([stage_slipped(run) for run in nominal_runs + disturbed_runs])
    pooled = np.concatenate([nominal, disturbed])

    print(f"val seeds {VAL_SEEDS.start} to {VAL_SEEDS.stop - 1}, {slipped.sum()} of {slipped.size} stages slipped")
    for kind in ("ewma", "cusum"):
        dashboard = fit_dashboard(calibration, kind, FALSE_ALARM_CEILING)
        fired = peaks(dashboard, disturbed) >= dashboard.limit
        by_channel = ", ".join(f"{channel} {share:.0%}" for channel, share in zip(CHANNELS, fired.mean(axis=0)))
        print(
            f"{kind}: nominal flagged {dashboard_flags(dashboard, nominal).mean():.0%}"
            f" | disturbed flagged {dashboard_flags(dashboard, disturbed).mean():.0%}"
            f" | recall on slipped stages {dashboard_flags(dashboard, pooled)[slipped].mean():.0%}"
        )
        print(f"  disturbed stages where each channel fires: {by_channel}")


if __name__ == "__main__":
    if "dashboard" in sys.argv[1:]:
        print_dashboard()
    else:
        for capacity in SUPPLIER_CAPACITIES:
            for effect in CAPACITY_EFFECTS:
                print_setting(effect, capacity)
