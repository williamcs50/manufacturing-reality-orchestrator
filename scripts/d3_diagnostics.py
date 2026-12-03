"""Prints the numbers behind the ECO churn disturbance's size: slip rate and share under the screen for a
grid of sizes, and which channels cross the screen.

Run from the repo root: python -m scripts.d3_diagnostics
Uses val seeds (10,000 to 10,099), as the preregistration requires for tuning the disturbance.
"""
from dataclasses import replace

import numpy as np

from evaluation.limits import screen_limits
from generator.config import GeneratorConfig
from generator.dataset import WINDOW_DAYS, plan_disturbance, window_ending
from generator.simulate import Run, simulate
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
GRID = [(2.0, 60), (2.5, 60), (3.0, 30), (3.0, 45), (4.0, 30), (4.0, 45), (5.0, 30), (5.0, 45)]


def screen() -> tuple[np.ndarray, np.ndarray]:
    """Lower and upper limits per channel, calibrated exactly as the disturbance tests do."""
    calibration = []
    for seed in CALIBRATION_SEEDS:
        run = simulate(seed, CONFIG)
        for last_day in range(WINDOW_DAYS - 1, CONFIG.n_days, CALIBRATION_STRIDE_DAYS):
            calibration.append(window_ending(run, last_day, CONFIG))
    limits = screen_limits(np.stack(calibration), CHANNELS, FALSE_ALARM_CEILING)
    return limits["lower"].to_numpy(), limits["upper"].to_numpy()


def disturbed_runs(config: GeneratorConfig) -> list[Run]:
    return [simulate(seed, config, disturbance=plan_disturbance(seed, config)) for seed in VAL_SEEDS]


def print_size(label: str, runs: list[Run], lower: np.ndarray, upper: np.ndarray) -> None:
    w = windows(runs)
    crossed = (w < lower) | (w > upper)
    under = (~crossed.any(axis=(1, 2))).mean()
    slip = np.mean([stage_slipped(run) for run in runs])
    by_channel = ", ".join(f"{c} {p:.0%}" for c, p in zip(CHANNELS, crossed.any(axis=1).mean(axis=0)))
    print(f"{label}: slip {slip:.0%} | under every screen {under:.0%} | crossed by channel: {by_channel}")


if __name__ == "__main__":
    lower, upper = screen()
    nominal = [simulate(seed, CONFIG) for seed in VAL_SEEDS]
    print(f"nominal: slip {np.mean([stage_slipped(run) for run in nominal]):.0%}")
    for multiplier, days in GRID:
        config = replace(CONFIG, disturbance_rate_multiplier=multiplier, disturbance_days=days)
        print_size(f"{multiplier:.1f}x for {days} days", disturbed_runs(config), lower, upper)
