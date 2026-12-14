"""Prints the D2 numbers pytest only shows on failure: peak lags, Little's law error per cell, and the starved
cell check. The variance to dwell lag uses the same 50 runs as its test, since 10 runs are too noisy for it.

Run from the repo root: python -m scripts.d2_diagnostics
"""
import pandas as pd

from generator.config import GeneratorConfig
from generator.measure import (
    CHECK_SEEDS,
    LAG_SEEDS,
    SLIP_SEEDS,
    SUPPLY_CUT,
    all_stages,
    assembly_days,
    in_cut_window,
    peak_lag,
    slipped,
)
from generator.simulate import Run, simulate

CONFIG = GeneratorConfig()
TEST_SEEDS = CHECK_SEEDS
CUT = SUPPLY_CUT


def print_lags(runs: list[Run], lag_runs: list[Run]) -> None:
    """The three peak lags, in working days. The variance to dwell lag is measured on lag_runs."""
    eco_to_requal = peak_lag(runs, "eco_release", "requalification", False, False)
    requal_to_variance = peak_lag(runs, "requalification", "receipt_variance", False, True)
    variance_to_dwell = peak_lag(lag_runs, "receipt_variance", "dwell", True, True)
    print(f"lags: {eco_to_requal}, {requal_to_variance}, {variance_to_dwell}")


def print_littles_law(runs: list[Run]) -> None:
    """Little's law error for each cell."""
    for cell in range(CONFIG.n_cells):
        rows = pd.concat([r.cell_daily[r.cell_daily["cell"] == cell] for r in runs])
        wip = rows["wip"].mean()
        throughput = rows["completions"].mean()
        time_in_cell = (rows["time_in_cell"] * rows["completions"]).sum() / rows["completions"].sum()
        print(f"cell {cell}: Little's law error {abs(wip - throughput * time_in_cell) / wip:.1%}")


def print_starved_cell(nominal: list[Run], starved: list[Run]) -> None:
    """Assembly's output, expedite and work in progress during the cut, nominal vs starved."""
    for name, runs in [("nominal", nominal), ("starved", starved)]:
        rows = in_cut_window(assembly_days(runs))
        print(
            f"{name}: units built per day {rows['completions'].mean() / CONFIG.n_families:.2f}"
            f" | expedite per day {rows['expedite_freight'].mean():.0f}"
            f" | wip {rows['wip'].mean():.1f}"
        )


def print_slip_rate(runs: list[Run]) -> None:
    """The nominal slip rate over every stage the slip test uses."""
    stages = all_stages(runs)
    print(f"nominal slip rate {slipped(stages).mean():.1%} over {len(stages)} stages")


if __name__ == "__main__":
    nominal = [simulate(seed, CONFIG) for seed in TEST_SEEDS]
    starved = [simulate(seed, CONFIG, supply_cut=CUT) for seed in TEST_SEEDS]
    print_lags(nominal, [simulate(seed, CONFIG) for seed in LAG_SEEDS])
    print_littles_law(nominal)
    print_starved_cell(nominal, starved)
    print_slip_rate([simulate(seed, CONFIG) for seed in SLIP_SEEDS])
