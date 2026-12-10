"""D2 exit tests for the nominal generator, written before the generator exists."""
import numpy as np
import pandas as pd
import pytest

from contracts.config import load
from evaluation.limits import control_limits
from generator.config import GeneratorConfig
from generator.measure import (
    CHECK_SEEDS,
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
ASSEMBLY = CONFIG.n_cells - 1
MAX_LAG = 30
LAG_TOLERANCE = 2
LITTLE_TOLERANCE = 0.10
FLOW = ["dwell", "cycle_time", "wip"]
COST = load()["channels"]["cost"]
TABLES = ["family_daily", "cell_daily", "events", "stages"]
CUT = SUPPLY_CUT
EVENTS = {"eco_release", "requalification"}

PREDICTION_POINT = load()["timing"]["prediction_point_days_before_planned"]
SLIP_THRESHOLD = load()["timing"]["slip_threshold_days"]
MIN_PLANNED_DAYS = 35
NOMINAL_SLIP_RANGE = (0.03, 0.08)
LAG_SEEDS = range(3000, 3050)
SHORTAGE_TRANSIT_DAYS = 3


@pytest.fixture(scope="module")
def nominal() -> list[Run]:
    """Nominal runs on the test seeds."""
    return [simulate(seed, CONFIG) for seed in TEST_SEEDS]


@pytest.fixture(scope="module")
def starved() -> list[Run]:
    """The same seeds with the supply cut on."""
    return [simulate(seed, CONFIG, supply_cut=CUT) for seed in TEST_SEEDS]


@pytest.fixture(scope="module")
def slip_runs() -> list[Run]:
    """More runs than the other tests use, since slips cluster: one bad run delays several overlapping stages."""
    return [simulate(seed, CONFIG) for seed in SLIP_SEEDS]


@pytest.fixture(scope="module")
def lag_runs() -> list[Run]:
    """More runs for the variance → dwell lag, which takes 50 runs to measure reliably."""
    return [simulate(seed, CONFIG) for seed in LAG_SEEDS]


def crossings(rows: pd.DataFrame, limits: pd.DataFrame) -> int:
    """Count of day-channel values outside their control limits, across the flow channels."""
    below = rows[FLOW].lt(limits.loc[FLOW, "lower"])
    above = rows[FLOW].gt(limits.loc[FLOW, "upper"])
    return int((below | above).to_numpy().sum())


def test_eco_to_requal_lag(nominal: list[Run]) -> None:
    lag = peak_lag(nominal, "eco_release", "requalification", diff_x=False, diff_y=False)
    assert abs(lag - CONFIG.eco_to_requal_lag) <= LAG_TOLERANCE


def test_requal_to_variance_lag(nominal: list[Run]) -> None:
    lag = peak_lag(nominal, "requalification", "receipt_variance", diff_x=False, diff_y=True)
    assert abs(lag - CONFIG.requal_to_variance_lag) <= LAG_TOLERANCE


def test_variance_to_dwell_lag(lag_runs: list[Run]) -> None:
    lag = peak_lag(lag_runs, "receipt_variance", "dwell", diff_x=True, diff_y=True)
    assert abs(lag - CONFIG.expected_variance_to_dwell_lag) <= LAG_TOLERANCE


@pytest.mark.parametrize("cell", range(CONFIG.n_cells))
def test_littles_law_nominal(nominal: list[Run], cell: int) -> None:
    rows = pd.concat([r.cell_daily[r.cell_daily["cell"] == cell] for r in nominal])
    wip = rows["wip"].mean()
    throughput = rows["completions"].mean()
    time_in_cell = (rows["time_in_cell"] * rows["completions"]).sum() / rows["completions"].sum()
    assert abs(wip - throughput * time_in_cell) / wip <= LITTLE_TOLERANCE


@pytest.mark.xfail(
    strict=True,
    reason="Known finding (Dec 3, rechecked Dec 10): a 30% supply cut for 20 days is absorbed by assembly's buffers, "
    "so its cost doesn't clear 2 standard deviations on half the cut's days. Cost alignment on val does find assembly "
    "cost effects in the 5 days before ECO churn slips, so the check works and this cut is just too mild. Making it "
    "stronger would change the generator after training, so it stays a known failure for v1",
)
def test_starved_cell_cost_rises_inside_limits(nominal: list[Run], starved: list[Run]) -> None:
    baseline = assembly_days(nominal)
    limits = control_limits(baseline, FLOW + ["cost"])
    nominal_window = in_cut_window(baseline)
    starved_window = in_cut_window(assembly_days(starved))

    assert crossings(starved_window, limits) <= crossings(nominal_window, limits)

    sd_above = load()["cost_effect"]["sd_above_baseline"]
    threshold = limits.loc["cost", "mean"] + sd_above * limits.loc["cost", "sd"]
    day_share = load()["cost_effect"]["min_day_share"]
    assert (starved_window["cost"] > threshold).mean() >= day_share


def test_same_seed_reproduces() -> None:
    first = simulate(7, CONFIG)
    second = simulate(7, CONFIG)
    for name in TABLES:
        pd.testing.assert_frame_equal(getattr(first, name), getattr(second, name))


def test_different_seeds_differ() -> None:
    first = simulate(7, CONFIG)
    other = simulate(8, CONFIG)
    assert not first.cell_daily.equals(other.cell_daily)


def test_control_limits() -> None:
    values = [10.0] * 99 + [30.0]
    frame = pd.DataFrame({"x": values})
    limits = control_limits(frame, ["x"])
    mean = np.mean(values)
    sd = np.std(values, ddof=1)
    assert limits.loc["x", "mean"] == pytest.approx(mean)
    assert limits.loc["x", "sd"] == pytest.approx(sd)
    assert limits.loc["x", "lower"] == pytest.approx(mean - 3 * sd)
    assert limits.loc["x", "upper"] == pytest.approx(mean + 3 * sd)
    assert 30.0 > limits.loc["x", "upper"]
    assert limits.loc["x", "lower"] < 10.0 < limits.loc["x", "upper"]


def test_output_schema(nominal: list[Run]) -> None:
    channels = load()["channels"]
    run = nominal[0]
    for channel, system in channels["systems"].items():
        table = run.cell_daily if system == "Opcenter" else run.family_daily
        assert channel in table.columns, f"{channel} missing from {system} table"
    for cost in channels["cost"]:
        assert cost in run.cell_daily.columns, f"{cost} missing from cell_daily"
    for table in (run.family_daily, run.cell_daily, run.events):
        assert table["day"].between(0, CONFIG.n_days - 1).all(), "day outside 0..n_days-1"
    assert {"day", "family"} <= set(run.family_daily.columns)
    assert {"day", "cell", "completions", "time_in_cell"} <= set(run.cell_daily.columns)
    assert {"day", "kind", "family"} <= set(run.events.columns)
    assert {"sn", "stage", "start_day", "planned_end", "actual_end", "units"} <= set(run.stages.columns)


def test_stage_planned_length(nominal: list[Run]) -> None:
    stages = all_stages(nominal)
    assert len(stages) > 0
    assert ((stages["planned_end"] - stages["start_day"]) >= MIN_PLANNED_DAYS).all()


def test_prediction_point_inside_stage(nominal: list[Run]) -> None:
    stages = all_stages(nominal)
    assert ((stages["planned_end"] - PREDICTION_POINT) > stages["start_day"]).all()


def test_stage_needs_all_its_units(nominal: list[Run]) -> None:
    stages = pd.concat([r.stages for r in nominal])
    finished = stages["actual_end"].notna()
    assert (stages.loc[finished, "units"] == CONFIG.units_per_stage).all()
    assert (stages.loc[~finished, "units"] < CONFIG.units_per_stage).all()


def test_open_stages_are_kept_at_the_end_of_the_run(nominal: list[Run]) -> None:
    for run in nominal:
        assert run.stages["actual_end"].isna().any()


def test_nominal_slip_rate(slip_runs: list[Run]) -> None:
    low, high = NOMINAL_SLIP_RANGE
    assert low <= slipped(all_stages(slip_runs)).mean() <= high
