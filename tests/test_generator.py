"""D2 exit tests for the nominal generator, written before the generator exists."""
import numpy as np
import pandas as pd
import pytest

from contracts.config import load
from evaluation.limits import control_limits
from generator.config import GeneratorConfig, SupplyCut
from generator.simulate import Run, simulate

CONFIG = GeneratorConfig()
TEST_SEEDS = range(10)
ASSEMBLY = CONFIG.n_cells - 1
MAX_LAG = 30
LAG_TOLERANCE = 2
LITTLE_TOLERANCE = 0.10
FLOW = ["dwell", "cycle_time", "wip"]
COST = load()["channels"]["cost"]
TABLES = ["family_daily", "cell_daily", "events", "stages"]
CUT = SupplyCut(family=0, fraction=0.30, start_day=120, n_days=20, active_share=0.75)
EVENTS = {"eco_release", "requalification"}

PREDICTION_POINT = load()["timing"]["prediction_point_days_before_planned"]
SLIP_THRESHOLD = load()["timing"]["slip_threshold_days"]
MIN_PLANNED_DAYS = 35
NOMINAL_SLIP_RANGE = (0.03, 0.08)
SLIP_SEEDS = range(200, 250)
LAG_SEEDS = range(3000, 3050)
SHORTAGE_TRANSIT_DAYS = 3

@pytest.fixture(scope="module")
def nominal() -> list[Run]:
    return [simulate(seed, CONFIG) for seed in TEST_SEEDS]


@pytest.fixture(scope="module")
def starved() -> list[Run]:
    return [simulate(seed, CONFIG, supply_cut=CUT) for seed in TEST_SEEDS]


@pytest.fixture(scope="module")
def slip_runs() -> list[Run]:
    """More runs than the other tests use, since slips cluster: one bad run delays several overlapping stages."""
    return [simulate(seed, CONFIG) for seed in SLIP_SEEDS]


@pytest.fixture(scope="module")
def lag_runs() -> list[Run]:
    """More runs for the variance → dwell lag, which takes 50 runs to measure reliably."""
    return [simulate(seed, CONFIG) for seed in LAG_SEEDS]


def series(run: Run, name: str, family: int) -> np.ndarray:
    """One daily array for one run and family: event counts, a family channel, or the mill's dwell."""
    if name in EVENTS:
        hits = run.events[(run.events["kind"] == name) & (run.events["family"] == family)]
        out = np.bincount(hits["day"].to_numpy(), minlength=CONFIG.n_days).astype(float)
    elif name == "dwell":
        rows = run.cell_daily[run.cell_daily["cell"] == CONFIG.mill_cell]
        out = rows.sort_values("day")[name].to_numpy(dtype=float)
    else:
        rows = run.family_daily[run.family_daily["family"] == family]
        out = rows.sort_values("day")[name].to_numpy(dtype=float)
    assert len(out) == CONFIG.n_days, f"{name}: {len(out)} days, expected {CONFIG.n_days}"
    return out


def peak_lag(runs: list[Run], x_name: str, y_name: str, diff_x: bool, diff_y: bool) -> int:
    """Lag in working days at which x best lines up with y, pooled over every run and family.

    A level series is differenced so a step shows up as one spike at its onset.
    An event count is used as is.
    """
    def shape(s: np.ndarray, diff: bool) -> np.ndarray:
        return np.diff(s) if diff else s[1:]

    pairs = [
        (shape(series(r, x_name, f), diff_x), shape(series(r, y_name, f), diff_y))
        for r in runs
        for f in range(CONFIG.n_families)
    ]
    corrs = []
    for k in range(MAX_LAG + 1):
        xs = np.concatenate([x[: len(x) - k] for x, _ in pairs])
        ys = np.concatenate([y[k:] for _, y in pairs])
        corrs.append(np.corrcoef(xs, ys)[0, 1])
    return int(np.nanargmax(corrs))


def assembly_days(runs: list[Run]) -> pd.DataFrame:
    """Assembly's daily rows from every run, with a total daily cost column."""
    rows = pd.concat([r.cell_daily[r.cell_daily["cell"] == ASSEMBLY] for r in runs])
    return rows.assign(cost=rows[COST].sum(axis=1))


def in_cut_window(rows: pd.DataFrame) -> pd.DataFrame:
    """The days assembly is expected to feel the cut: the cut window, shifted by the transit lag.

    The cut is on for only about active_share of these days.
    """
    start = CUT.start_day + SHORTAGE_TRANSIT_DAYS
    return rows[(rows["day"] >= start) & (rows["day"] < start + CUT.n_days)]


def crossings(rows: pd.DataFrame, limits: pd.DataFrame) -> int:
    """Count of day-channel values outside their control limits, across the flow channels."""
    below = rows[FLOW].lt(limits.loc[FLOW, "lower"])
    above = rows[FLOW].gt(limits.loc[FLOW, "upper"])
    return int((below | above).to_numpy().sum())

def slipped(stages: pd.DataFrame) -> pd.Series:
    """True for a stage that finished too late, or is still open and already too late when the run ends."""
    finished_late = (stages["actual_end"] - stages["planned_end"]) > SLIP_THRESHOLD
    open_and_late = stages["actual_end"].isna() & (stages["planned_end"] + SLIP_THRESHOLD < CONFIG.n_days - 1)
    return finished_late | open_and_late


def all_stages(runs: list[Run]) -> pd.DataFrame:
    """Every stage that started after the warmup and was planned to end well before the run did."""
    stages = pd.concat([r.stages for r in runs])
    settled = (stages["start_day"] >= 0) & (stages["planned_end"] <= CONFIG.n_days - 30)
    return stages[settled]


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
    reason="Known finding (Dec 3): assembly's buffers absorb the cut, so its flow stays inside its limits, but its "
    "cost doesn't clear 2 standard deviations on half the days. Revisit on D6 with cost alignment",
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