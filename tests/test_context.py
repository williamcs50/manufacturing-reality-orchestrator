"""D8 tests for the stage context, written before generator/context.py exists.

The stage context is what the gate and cost alignment read about each stage, beyond the model's 60 by 6 window.
The interface these tests expect from generator/context.py:
- build_context(seeds, config) simulates each seed the same way the loader does, picks the same stage, and returns a
  StageContext with:
  - seeds, shape (stages,)
  - requalifications, shape (stages, 60): requalifications on the critical family on each day of the stage's window,
    with the prediction day last
  - cell_cost, shape (stages, 60, cells): labor plus idle time plus expedite freight for each cell and day
  - cell_flow, shape (stages, 60, cells, 3): dwell, cycle_time and wip for each cell and day
"""
import numpy as np
import pytest

from generator.config import GeneratorConfig
from generator.context import FLOW_CHANNELS, StageContext, build_context
from generator.dataset import WINDOW_DAYS, pick_stage, plan_disturbance, prediction_day
from generator.loader import is_disturbed
from generator.simulate import Run, simulate
from generator.splits import split_seeds

CONFIG = GeneratorConfig()
SEEDS = split_seeds("val")[:4]


def run_for(seed: int) -> Run:
    """The run the loader would build for this seed, disturbed or not."""
    disturbance = plan_disturbance(seed, CONFIG) if is_disturbed(seed) else None
    return simulate(seed, CONFIG, disturbance=disturbance)


@pytest.fixture(scope="module")
def context() -> StageContext:
    """The context for a few val seeds, shared by every test in this file."""
    return build_context(SEEDS, CONFIG)


def test_shapes(context: StageContext) -> None:
    n = len(SEEDS)
    assert context.seeds.tolist() == list(SEEDS)
    assert context.requalifications.shape == (n, WINDOW_DAYS)
    assert context.cell_cost.shape == (n, WINDOW_DAYS, CONFIG.n_cells)
    assert context.cell_flow.shape == (n, WINDOW_DAYS, CONFIG.n_cells, len(FLOW_CHANNELS))


def test_requalifications_match_the_events_in_the_window(context: StageContext) -> None:
    for row, seed in enumerate(SEEDS):
        run = run_for(seed)
        last = prediction_day(pick_stage(run, CONFIG))
        events = run.events
        on_family = events[(events["kind"] == "requalification") & (events["family"] == CONFIG.critical_family)]
        days = on_family["day"].to_numpy()
        expected = np.array([(days == day).sum() for day in range(last - WINDOW_DAYS + 1, last + 1)])
        np.testing.assert_array_equal(context.requalifications[row], expected)


def test_cell_cost_adds_up_labor_idle_time_and_expedite_freight(context: StageContext) -> None:
    run = run_for(SEEDS[0])
    last = prediction_day(pick_stage(run, CONFIG))
    cells = run.cell_daily.set_index(["cell", "day"])
    for cell in range(CONFIG.n_cells):
        rows = cells.loc[cell].loc[last - WINDOW_DAYS + 1 : last]
        expected = (rows["labor"] + rows["idle_time"] + rows["expedite_freight"]).to_numpy()
        np.testing.assert_allclose(context.cell_cost[0, :, cell], expected)


def test_cell_flow_reads_each_cell_s_opcenter_channels(context: StageContext) -> None:
    run = run_for(SEEDS[1])
    last = prediction_day(pick_stage(run, CONFIG))
    cells = run.cell_daily.set_index(["cell", "day"])
    for cell in range(CONFIG.n_cells):
        rows = cells.loc[cell].loc[last - WINDOW_DAYS + 1 : last]
        np.testing.assert_allclose(context.cell_flow[1, :, cell, :], rows[FLOW_CHANNELS].to_numpy())
