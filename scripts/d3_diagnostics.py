"""Prints the numbers behind D3: the ECO churn disturbance's size grid and which channels cross the screen,
the supplier capacity disturbance's effect, and the picked stage's nominal slip rate on several seed sets.

Run from the repo root: python -m scripts.d3_diagnostics
The size grid uses val seeds (10,000 to 10,099), as the preregistration requires for tuning the disturbance.
The supplier capacity numbers use seeds 7,000 to 7,049, the same as its tests, and build the disturbance
directly instead of through plan_supplier_disturbance, so the D9 flag is never set.
"""
from dataclasses import replace

import numpy as np

from evaluation.limits import screen_limits
from generator.config import GeneratorConfig, SupplierCapacityDisturbance
from generator.dataset import WINDOW_DAYS, disturbance_onset, plan_disturbance, window_ending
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
from tests.test_supplier_disturbance import requalifications

VAL_SEEDS = range(10000, 10100)
SUPPLIER_SEEDS = range(7000, 7050)
SEED_SETS = [range(4000, 4050), range(7000, 7050), range(10000, 10100)]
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


def print_supplier_disturbance() -> None:
    """Slip rates with and without the supplier capacity disturbance, and its extra requalifications per seed."""
    nominal_slips, disturbed_slips, extra = [], [], 0
    for seed in SUPPLIER_SEEDS:
        d = SupplierCapacityDisturbance(
            family=CONFIG.critical_family,
            onset_day=disturbance_onset(seed, CONFIG),
            n_days=CONFIG.supplier_loss_days,
            capacity_floor=CONFIG.supplier_capacity_floor,
            requal_rate=CONFIG.backup_requal_rate,
        )
        nominal, disturbed = simulate(seed, CONFIG), simulate(seed, CONFIG, disturbance=d)
        nominal_slips.append(stage_slipped(nominal))
        disturbed_slips.append(stage_slipped(disturbed))
        end = d.onset_day + d.n_days
        extra += requalifications(disturbed, d.family, d.onset_day, end) - requalifications(nominal, d.family, d.onset_day, end)
    print(
        f"supplier capacity disturbance: slip {np.mean(disturbed_slips):.0%} vs {np.mean(nominal_slips):.0%} nominal"
        f" | extra requalifications per seed {extra / len(SUPPLIER_SEEDS):.1f}"
    )


def print_nominal_slip_by_seed_set() -> None:
    """The picked stage's nominal slip rate on each seed set the tests and tuning use."""
    for seeds in SEED_SETS:
        rate = np.mean([stage_slipped(simulate(seed, CONFIG)) for seed in seeds])
        print(f"nominal picked stage slip, seeds {seeds.start} to {seeds.stop - 1}: {rate:.0%}")


if __name__ == "__main__":
    lower, upper = screen()
    nominal = [simulate(seed, CONFIG) for seed in VAL_SEEDS]
    print(f"nominal: slip {np.mean([stage_slipped(run) for run in nominal]):.0%}")
    for multiplier, days in GRID:
        config = replace(CONFIG, disturbance_rate_multiplier=multiplier, disturbance_days=days)
        print_size(f"{multiplier:.1f}x for {days} days", disturbed_runs(config), lower, upper)
    print_supplier_disturbance()
    print_nominal_slip_by_seed_set()
