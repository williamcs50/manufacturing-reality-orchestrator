"""D8 tests for cost alignment, written before gate/cost_alignment.py exists.

The interface these tests expect from gate/cost_alignment.py:
- CostBaseline holds each cell's nominal cost mean and standard deviation, shape (cells,), its Opcenter control
  limits flow_lower and flow_upper, shape (cells, 3), and crossing_share, shape (cells,): the share of nominal days
  on which any of the cell's Opcenter channels was outside its limits
- nominal_cost_baseline(runs, config) builds it from nominal runs, over every day, with sample statistics (ddof=1)
  and limits at the mean plus or minus 3 standard deviations
- cost_effect_cells(cell_cost, cell_flow, baseline, window_days, sd_above, min_day_share) takes the context's cost,
  shape (stages, 60, cells), and flow, shape (stages, 60, cells, 3), and returns a bool per stage and cell. A cell
  has a cost effect if, over the last window_days days, its cost is more than sd_above standard deviations above its
  nominal mean on at least min_day_share of the days, and the share of days its flow crosses a limit is no more than
  its nominal crossing_share. A window under 1 day or longer than 60 raises ValueError
"""
import numpy as np
import pandas as pd
import pytest

from evaluation.limits import control_limits
from gate.cost_alignment import CostBaseline, cost_effect_cells, nominal_cost_baseline
from generator.config import GeneratorConfig
from generator.context import COST_CHANNELS, FLOW_CHANNELS
from generator.dataset import WINDOW_DAYS
from generator.simulate import Run, simulate

CONFIG = GeneratorConfig()
N_CELLS = CONFIG.n_cells
N_FLOW = len(FLOW_CHANNELS)


def flat_baseline(crossing_share: float = 0.0) -> CostBaseline:
    """Every cell's nominal cost is 100 with a standard deviation of 10, and its flow limits are 0 to 10."""
    return CostBaseline(
        cost_mean=np.full(N_CELLS, 100.0),
        cost_sd=np.full(N_CELLS, 10.0),
        flow_lower=np.zeros((N_CELLS, N_FLOW)),
        flow_upper=np.full((N_CELLS, N_FLOW), 10.0),
        crossing_share=np.full(N_CELLS, crossing_share),
    )


def calm_stage() -> tuple[np.ndarray, np.ndarray]:
    """One stage with nominal cost and flow well inside its limits on every day and cell."""
    return np.full((1, WINDOW_DAYS, N_CELLS), 100.0), np.full((1, WINDOW_DAYS, N_CELLS, N_FLOW), 5.0)


def effects(cost: np.ndarray, flow: np.ndarray, baseline: CostBaseline | None = None) -> list[list[bool]]:
    """cost_effect_cells with the contract's 2 standard deviations, half the days, and a 5 day window."""
    found = cost_effect_cells(cost, flow, baseline or flat_baseline(), window_days=5, sd_above=2.0, min_day_share=0.5)
    return found.tolist()


def test_high_cost_on_3_of_the_last_5_days_with_calm_flow_is_an_effect_at_that_cell_only() -> None:
    cost, flow = calm_stage()
    cost[0, -3:, 2] = 130.0
    assert effects(cost, flow) == [[False, False, True, False]]


def test_high_cost_on_only_2_of_the_last_5_days_is_not_enough() -> None:
    cost, flow = calm_stage()
    cost[0, -2:, 2] = 130.0
    assert effects(cost, flow) == [[False, False, False, False]]


def test_cost_exactly_2_standard_deviations_up_does_not_count() -> None:
    cost, flow = calm_stage()
    cost[0, -5:, 1] = 120.0
    assert effects(cost, flow) == [[False, False, False, False]]


def test_high_cost_before_the_window_does_not_count() -> None:
    cost, flow = calm_stage()
    cost[0, :-5, 0] = 130.0
    assert effects(cost, flow) == [[False, False, False, False]]


def test_a_flow_crossing_in_the_window_rules_the_cell_out() -> None:
    cost, flow = calm_stage()
    cost[0, -5:, 3] = 130.0
    flow[0, -1, 3, 2] = 11.0
    assert effects(cost, flow) == [[False, False, False, False]]


def test_a_flow_crossing_as_rare_as_nominal_is_allowed() -> None:
    cost, flow = calm_stage()
    cost[0, -5:, 3] = 130.0
    flow[0, -1, 3, 0] = -1.0
    assert effects(cost, flow, flat_baseline(crossing_share=0.2)) == [[False, False, False, True]]


def test_each_stage_gets_its_own_answer() -> None:
    cost, flow = calm_stage()
    cost = np.concatenate([cost, cost.copy()])
    flow = np.concatenate([flow, flow.copy()])
    cost[1, -5:, 0] = 130.0
    assert effects(cost, flow) == [[False] * N_CELLS, [True, False, False, False]]


@pytest.mark.parametrize("window_days", [0, 61])
def test_a_window_outside_the_60_days_is_refused(window_days: int) -> None:
    cost, flow = calm_stage()
    with pytest.raises(ValueError, match="window"):
        cost_effect_cells(cost, flow, flat_baseline(), window_days, sd_above=2.0, min_day_share=0.5)


@pytest.fixture(scope="module")
def nominal_runs() -> list[Run]:
    """A few nominal runs, enough to check the baseline's arithmetic."""
    return [simulate(seed, CONFIG) for seed in range(6000, 6003)]


def test_the_baseline_uses_sample_statistics_over_every_nominal_day(nominal_runs: list[Run]) -> None:
    baseline = nominal_cost_baseline(nominal_runs, CONFIG)
    days = pd.concat([run.cell_daily for run in nominal_runs])
    for cell in range(CONFIG.n_cells):
        rows = days[days["cell"] == cell]
        cost = rows[COST_CHANNELS].sum(axis=1)
        limits = control_limits(rows, FLOW_CHANNELS)
        assert baseline.cost_mean[cell] == pytest.approx(cost.mean())
        assert baseline.cost_sd[cell] == pytest.approx(cost.std(ddof=1))
        np.testing.assert_allclose(baseline.flow_lower[cell], limits["lower"].to_numpy())
        np.testing.assert_allclose(baseline.flow_upper[cell], limits["upper"].to_numpy())


def test_the_baseline_crossing_share_counts_days_with_any_channel_outside(nominal_runs: list[Run]) -> None:
    baseline = nominal_cost_baseline(nominal_runs, CONFIG)
    days = pd.concat([run.cell_daily for run in nominal_runs])
    for cell in range(CONFIG.n_cells):
        rows = days[days["cell"] == cell]
        limits = control_limits(rows, FLOW_CHANNELS)
        flow = rows[FLOW_CHANNELS].to_numpy()
        outside = ((flow < limits["lower"].to_numpy()) | (flow > limits["upper"].to_numpy())).any(axis=1)
        assert baseline.crossing_share[cell] == pytest.approx(outside.mean())
