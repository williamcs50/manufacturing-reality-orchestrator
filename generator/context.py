"""What the gate and cost alignment read about each stage, beyond the model's 60 by 6 window.

Each stage gets its requalifications on the critical family, and every cell's daily cost and Opcenter channels, over
the same 60 days the model reads. None of it is a model input. A split's context is cached in runs/data next to the
split itself, so each split is only simulated for this once.
"""
from dataclasses import dataclass

import numpy as np

from contracts.config import load
from generator.config import GeneratorConfig
from generator.dataset import WINDOW_DAYS, pick_stage, prediction_day
from generator.loader import CACHE_DIR, cache_name, config_fingerprint, plan_for, require_copy_exists
from generator.simulate import Run, simulate
from generator.splits import split_seeds

FLOW_CHANNELS = [name for name in load()["channels"]["model"] if load()["channels"]["systems"][name] == "Opcenter"]
COST_CHANNELS = load()["channels"]["cost"]


@dataclass(frozen=True)
class StageContext:
    """One split's context, one row per seed, in the same order as the split's stages."""

    seeds: np.ndarray
    requalifications: np.ndarray
    cell_cost: np.ndarray
    cell_flow: np.ndarray


def window_days(run: Run, config: GeneratorConfig) -> np.ndarray:
    """The days of the picked stage's window, ending on its prediction day."""
    last = prediction_day(pick_stage(run, config))
    return np.arange(last - WINDOW_DAYS + 1, last + 1)


def requalification_counts(run: Run, days: np.ndarray, config: GeneratorConfig) -> np.ndarray:
    """How many requalifications on the critical family landed on each of the given days."""
    events = run.events
    hits = (events["kind"] == "requalification") & (events["family"] == config.critical_family)
    landed = events.loc[hits, "day"].to_numpy()
    return np.array([(landed == day).sum() for day in days])


def build_context(seeds: range, config: GeneratorConfig, disturbance: str = "eco_churn") -> StageContext:
    """Simulates each seed the way the loader does, then reads the picked stage's context over its window."""
    requalifications, cell_cost, cell_flow = [], [], []
    for seed in seeds:
        run = simulate(seed, config, disturbance=plan_for(seed, config, disturbance))
        days = window_days(run, config)
        cells = run.cell_daily.set_index(["cell", "day"])
        per_cell = [cells.loc[cell].loc[days] for cell in range(config.n_cells)]
        requalifications.append(requalification_counts(run, days, config))
        cell_cost.append(np.stack([rows[COST_CHANNELS].sum(axis=1).to_numpy() for rows in per_cell], axis=1))
        cell_flow.append(np.stack([rows[FLOW_CHANNELS].to_numpy() for rows in per_cell], axis=1))
    return StageContext(
        seeds=np.array(seeds),
        requalifications=np.stack(requalifications),
        cell_cost=np.stack(cell_cost),
        cell_flow=np.stack(cell_flow),
    )


def load_context(name: str, config: GeneratorConfig, disturbance: str = "eco_churn") -> StageContext:
    """A split's context, built once and then read from runs/data, named by the same fingerprint as the split."""
    require_copy_exists(name, disturbance)
    path = CACHE_DIR / f"{cache_name(name, disturbance)}-context-{config_fingerprint(config)}.npz"
    if path.exists():
        saved = np.load(path)
        return StageContext(saved["seeds"], saved["requalifications"], saved["cell_cost"], saved["cell_flow"])
    context = build_context(split_seeds(name), config, disturbance)
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    np.savez(
        path,
        seeds=context.seeds,
        requalifications=context.requalifications,
        cell_cost=context.cell_cost,
        cell_flow=context.cell_flow,
    )
    return context
