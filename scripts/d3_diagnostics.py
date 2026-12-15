"""Prints the numbers behind D3: the disturbance size grid, screen crossings by channel, the supplier
capacity disturbance's effect and how far it moves each channel, and the nominal slip rate by seed set.

Run from the repo root: python -m scripts.d3_diagnostics
"""
from dataclasses import replace

import numpy as np

from contracts.config import load
from evaluation.limits import screen_limits
from generator.config import GeneratorConfig
from generator.dataset import build_supplier_disturbance, calibration_windows, plan_disturbance
from generator.measure import (
    DISTURBANCE_SEEDS,
    SUPPLIER_SEEDS,
    requalifications,
    stage_slipped,
    stage_windows,
)
from generator.simulate import Run, simulate
from generator.splits import split_seeds

CONFIG = GeneratorConfig()
CHANNELS = load()["channels"]["model"]
FALSE_ALARM_CEILING = load()["evaluation"]["false_alarm_ceiling"]

VAL_SEEDS = split_seeds("val")[:100]
SEED_SETS = [DISTURBANCE_SEEDS, SUPPLIER_SEEDS, VAL_SEEDS]
RECENT_DAYS = 20
GRID = [(2.0, 60), (2.5, 60), (3.0, 30), (3.0, 45), (4.0, 30), (4.0, 45), (5.0, 30), (5.0, 45)]


def screen() -> tuple[np.ndarray, np.ndarray]:
    """Lower and upper limits per channel, calibrated exactly as the disturbance tests do."""
    limits = screen_limits(calibration_windows(CONFIG), CHANNELS, FALSE_ALARM_CEILING)
    return limits["lower"].to_numpy(), limits["upper"].to_numpy()


def disturbed_runs(config: GeneratorConfig) -> list[Run]:
    """One ECO churn disturbed run per val seed."""
    return [simulate(seed, config, disturbance=plan_disturbance(seed, config)) for seed in VAL_SEEDS]


def print_size(label: str, runs: list[Run], lower: np.ndarray, upper: np.ndarray) -> None:
    """Slip rate, share under every screen, and crossings by channel for one disturbance size."""
    w = stage_windows(runs)
    crossed = (w < lower) | (w > upper)
    under = (~crossed.any(axis=(1, 2))).mean()
    slip = np.mean([stage_slipped(run) for run in runs])
    by_channel = ", ".join(f"{c} {p:.0%}" for c, p in zip(CHANNELS, crossed.any(axis=1).mean(axis=0)))
    print(f"{label}: slip {slip:.0%} | under every screen {under:.0%} | crossed by channel: {by_channel}")


def print_supplier_disturbance() -> None:
    """Slip rates with and without the supplier capacity disturbance, from its unlocked recipe so the D9 flag stays
    unset."""
    nominal_slips, disturbed_slips, extra = [], [], 0
    for seed in SUPPLIER_SEEDS:
        d = build_supplier_disturbance(seed, CONFIG)
        nominal, disturbed = simulate(seed, CONFIG), simulate(seed, CONFIG, disturbance=d)
        nominal_slips.append(stage_slipped(nominal))
        disturbed_slips.append(stage_slipped(disturbed))
        end = d.onset_day + d.n_days
        extra += requalifications(disturbed, d.family, d.onset_day, end)
        extra -= requalifications(nominal, d.family, d.onset_day, end)
    print(
        f"supplier capacity disturbance: slip {np.mean(disturbed_slips):.0%} vs {np.mean(nominal_slips):.0%} nominal"
        f" | extra requalifications per seed {extra / len(SUPPLIER_SEEDS):.1f}"
    )


def print_supplier_visibility() -> None:
    """How far the supplier capacity disturbance moves each channel, with and without its backup requalifications.

    Each shift is against the same seed's nominal run, over the window's last RECENT_DAYS days, in nominal standard
    deviations. Without the requalifications, only the lost capacity itself is left.
    """
    nominal = stage_windows([simulate(seed, CONFIG) for seed in SUPPLIER_SEEDS])
    sd = nominal.std(axis=(0, 1))
    planned = [build_supplier_disturbance(seed, CONFIG) for seed in SUPPLIER_SEEDS]
    for label, disturbances in [
        ("with backup requalifications", planned),
        ("capacity loss only", [replace(disturbance, requal_rate=0.0) for disturbance in planned]),
    ]:
        runs = [simulate(seed, CONFIG, disturbance=d) for seed, d in zip(SUPPLIER_SEEDS, disturbances)]
        shift = (stage_windows(runs) - nominal)[:, -RECENT_DAYS:].mean(axis=(0, 1)) / sd
        by_channel = ", ".join(f"{channel} {value:+.2f}" for channel, value in zip(CHANNELS, shift))
        slip = np.mean([stage_slipped(run) for run in runs])
        print(f"supplier capacity disturbance, {label}: slip {slip:.0%} | channel shift in sd: {by_channel}")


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
    print_supplier_visibility()
    print_nominal_slip_by_seed_set()
