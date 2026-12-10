"""Cost alignment's evidence on val: how often a caught slip has a cost effect, and whether it's in the right cell.

For each training seed it takes the slips the transformer caught at the 5% false alarm ceiling, and reports the share
with a cost effect at any cell, with a 95% bootstrap interval, next to the same share on stages that didn't slip. It
also reports which cells get named, and how often a named cell is in the stage's affected_cells label: the slowed
cells, plus assembly if the stage slipped, for stages that had the ECO churn disturbance. The window comes from
runs/gate-window.json and the nominal baseline from the same nominal seeds the dashboard's limits use.

Run from the repo root, after scripts.gate_window: python -m scripts.cost_alignment
"""
import json

import numpy as np

from contracts.config import load
from evaluation.harness import bootstrap_ci, flag_threshold
from evaluation.runs import RUNS_DIR, latest_run
from gate.cost_alignment import cost_effect_cells, nominal_cost_baseline
from generator.config import GeneratorConfig
from generator.context import load_context
from generator.dataset import CALIBRATION_SEEDS
from generator.loader import load_split
from generator.simulate import simulate

CONFIG = GeneratorConfig()
CEILING = load()["evaluation"]["false_alarm_ceiling"]
LEVEL = load()["evaluation"]["bootstrap_ci"]
SD_ABOVE = load()["cost_effect"]["sd_above_baseline"]
MIN_DAY_SHARE = load()["cost_effect"]["min_day_share"]
TRAINING_SEEDS = load()["decisions"]["training_seeds"]
N_RESAMPLES = 2000


def affected_cells(disturbed: bool, slipped: bool) -> set[int]:
    """The stage's affected_cells label: the slowed cells, plus assembly if it slipped, for disturbed stages only."""
    if not disturbed:
        return set()
    return set(CONFIG.slowed_cells) | ({CONFIG.n_cells - 1} if slipped else set())


def main() -> None:
    """Finds cost effects on every val stage once, then reports them against each seed's caught slips."""
    window_days = json.loads((RUNS_DIR / "gate-window.json").read_text())["window_days"]
    val = load_split("val", CONFIG)
    context = load_context("val", CONFIG)
    if not np.array_equal(context.seeds, val.seeds):
        raise ValueError("the val context and the val split cover different stages")
    labels = val.labels.astype(bool)

    baseline = nominal_cost_baseline([simulate(seed, CONFIG) for seed in CALIBRATION_SEEDS], CONFIG)
    effects = cost_effect_cells(context.cell_cost, context.cell_flow, baseline, window_days, SD_ABOVE, MIN_DAY_SHARE)
    any_effect = effects.any(axis=1).astype(float)

    not_slipped = any_effect[~labels]
    print(
        f"window {window_days} days, cost over {SD_ABOVE:g} standard deviations on at least {MIN_DAY_SHARE:.0%} of days"
    )
    print(f"  nominal crossing share per cell: {', '.join(f'{share:.1%}' for share in baseline.crossing_share)}")
    print(f"stages that didn't slip with a cost effect: {not_slipped.mean():.1%} of {len(not_slipped)}")

    for seed in TRAINING_SEEDS:
        scores = np.load(latest_run(seed) / "val_scores.npz")["scores"]
        caught = (scores >= flag_threshold(scores[~labels], CEILING)) & labels
        share = any_effect[caught]
        low, high = bootstrap_ci(share, np.mean, N_RESAMPLES, LEVEL, seed=0)
        named = [
            (cell, cell in affected_cells(bool(val.disturbed[row]), True))
            for row in np.flatnonzero(caught)
            for cell in np.flatnonzero(effects[row])
        ]
        per_cell = {cell: sum(1 for named_cell, _ in named if named_cell == cell) for cell in range(CONFIG.n_cells)}
        print(f"seed {seed}: {int(caught.sum())} caught slips")
        print(f"  with a cost effect: {share.mean():.1%} ({low:.1%} to {high:.1%})")
        print(f"  cells named: {', '.join(f'cell {cell} {count}' for cell, count in per_cell.items())}")
        if named:
            print(f"  named cells in affected_cells: {np.mean([hit for _, hit in named]):.1%} of {len(named)}")


if __name__ == "__main__":
    main()
