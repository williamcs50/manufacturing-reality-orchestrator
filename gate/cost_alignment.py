"""Cost alignment: cells whose cost runs high while their own flow looks healthy, in the same window as the gate."""
from dataclasses import dataclass

import numpy as np
import pandas as pd

from evaluation.limits import control_limits
from generator.config import GeneratorConfig
from generator.context import COST_CHANNELS, FLOW_CHANNELS
from generator.simulate import Run


@dataclass(frozen=True)
class CostBaseline:
    """Each cell's nominal cost mean and spread, its Opcenter control limits, and how often nominal flow crosses them."""

    cost_mean: np.ndarray
    cost_sd: np.ndarray
    flow_lower: np.ndarray
    flow_upper: np.ndarray
    crossing_share: np.ndarray


def nominal_cost_baseline(runs: list[Run], config: GeneratorConfig) -> CostBaseline:
    """The baseline from nominal runs over every day, with sample statistics and limits at 3 standard deviations."""
    days = pd.concat([run.cell_daily for run in runs])
    cost_mean, cost_sd, flow_lower, flow_upper, crossing_share = [], [], [], [], []
    for cell in range(config.n_cells):
        rows = days[days["cell"] == cell]
        cost = rows[COST_CHANNELS].sum(axis=1)
        limits = control_limits(rows, FLOW_CHANNELS)
        lower, upper = limits["lower"].to_numpy(), limits["upper"].to_numpy()
        flow = rows[FLOW_CHANNELS].to_numpy()
        cost_mean.append(cost.mean())
        cost_sd.append(cost.std(ddof=1))
        flow_lower.append(lower)
        flow_upper.append(upper)
        crossing_share.append(((flow < lower) | (flow > upper)).any(axis=1).mean())
    return CostBaseline(
        cost_mean=np.array(cost_mean),
        cost_sd=np.array(cost_sd),
        flow_lower=np.array(flow_lower),
        flow_upper=np.array(flow_upper),
        crossing_share=np.array(crossing_share),
    )


def cost_effect_cells(
    cell_cost: np.ndarray,
    cell_flow: np.ndarray,
    baseline: CostBaseline,
    window_days: int,
    sd_above: float,
    min_day_share: float,
) -> np.ndarray:
    """True for each stage and cell whose cost runs high on enough of the window's days while its flow stays calm."""
    if window_days < 1 or window_days > cell_cost.shape[1]:
        raise ValueError(f"window_days must be between 1 and {cell_cost.shape[1]} days")

    cost = cell_cost[:, -window_days:]
    flow = cell_flow[:, -window_days:]

    high_days = cost > baseline.cost_mean + sd_above * baseline.cost_sd
    runs_high = high_days.mean(axis=1) >= min_day_share

    crossing_days = ((flow < baseline.flow_lower) | (flow > baseline.flow_upper)).any(axis=3)
    stays_calm = crossing_days.mean(axis=1) <= baseline.crossing_share

    return runs_high & stays_calm
