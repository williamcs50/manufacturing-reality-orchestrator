"""Measurements on simulated runs, shared by the tests and the diagnostics scripts so both measure the same way.

Before this module, the diagnostics scripts imported these helpers from test files, so editing a test could quietly
change a diagnostic.
"""
import numpy as np
import pandas as pd

from contracts.config import load
from generator.config import GeneratorConfig, SupplyCut
from generator.dataset import pick_stage, stage_window
from generator.simulate import Run

DEFAULT_CONFIG = GeneratorConfig()
SLIP_THRESHOLD = load()["timing"]["slip_threshold_days"]
COST = load()["channels"]["cost"]
EVENTS = {"eco_release", "requalification"}
MAX_LAG = 30
CHECK_SEEDS = range(10)
SLIP_SEEDS = range(200, 250)
LAG_SEEDS = range(3000, 3050)
DISTURBANCE_SEEDS = range(4000, 4050)
SUPPLIER_SEEDS = range(7000, 7050)
SUPPLY_CUT = SupplyCut(
    family=DEFAULT_CONFIG.critical_family, fraction=0.30, start_day=120, n_days=20, active_share=0.75
)
SHORTAGE_TRANSIT_DAYS = DEFAULT_CONFIG.n_cells - 1
SETTLE_DAYS = 30


def series(run: Run, name: str, family: int, config: GeneratorConfig = DEFAULT_CONFIG) -> np.ndarray:
    """One daily array for one run and family: event counts, a family channel, or the mill's dwell."""
    if name in EVENTS:
        hits = run.events[(run.events["kind"] == name) & (run.events["family"] == family)]
        out = np.bincount(hits["day"].to_numpy(), minlength=config.n_days).astype(float)
    elif name == "dwell":
        rows = run.cell_daily[run.cell_daily["cell"] == config.mill_cell]
        out = rows.sort_values("day")[name].to_numpy(dtype=float)
    else:
        rows = run.family_daily[run.family_daily["family"] == family]
        out = rows.sort_values("day")[name].to_numpy(dtype=float)
    if len(out) != config.n_days:
        raise ValueError(f"{name}: {len(out)} days, expected {config.n_days}")
    return out


def peak_lag(
    runs: list[Run], x_name: str, y_name: str, diff_x: bool, diff_y: bool, config: GeneratorConfig = DEFAULT_CONFIG
) -> int:
    """Lag in working days at which x best lines up with y, pooled over every run and family.

    A level series is differenced so a step shows up as one spike at its onset. An event count is used as is.
    """
    def shape(s: np.ndarray, diff: bool) -> np.ndarray:
        """The differenced series, or the series minus its first day so both come out the same length."""
        return np.diff(s) if diff else s[1:]

    pairs = [
        (shape(series(r, x_name, f, config), diff_x), shape(series(r, y_name, f, config), diff_y))
        for r in runs
        for f in range(config.n_families)
    ]
    corrs = []
    for k in range(MAX_LAG + 1):
        xs = np.concatenate([x[: len(x) - k] for x, _ in pairs])
        ys = np.concatenate([y[k:] for _, y in pairs])
        corrs.append(np.corrcoef(xs, ys)[0, 1])
    return int(np.nanargmax(corrs))


def assembly_days(runs: list[Run], config: GeneratorConfig = DEFAULT_CONFIG) -> pd.DataFrame:
    """Assembly's daily rows from every run, with a total daily cost column."""
    assembly = config.n_cells - 1
    rows = pd.concat([r.cell_daily[r.cell_daily["cell"] == assembly] for r in runs])
    return rows.assign(cost=rows[COST].sum(axis=1))


def in_cut_window(rows: pd.DataFrame, cut: SupplyCut = SUPPLY_CUT) -> pd.DataFrame:
    """The days assembly is expected to feel the cut: the cut window, shifted by the transit lag.

    The lag is one day per cell before assembly, since a part moves through at most one cell a day. The cut is on
    for only about active_share of these days.
    """
    start = cut.start_day + SHORTAGE_TRANSIT_DAYS
    return rows[(rows["day"] >= start) & (rows["day"] < start + cut.n_days)]


def slipped(stages: pd.DataFrame, config: GeneratorConfig = DEFAULT_CONFIG) -> pd.Series:
    """True for a stage that finished too late, or is still open and already too late when the run ends."""
    finished_late = (stages["actual_end"] - stages["planned_end"]) > SLIP_THRESHOLD
    open_and_late = stages["actual_end"].isna() & (stages["planned_end"] + SLIP_THRESHOLD < config.n_days - 1)
    return finished_late | open_and_late


def all_stages(runs: list[Run], config: GeneratorConfig = DEFAULT_CONFIG) -> pd.DataFrame:
    """Every stage that started after the warmup and was planned to end at least SETTLE_DAYS before the run did."""
    stages = pd.concat([r.stages for r in runs])
    settled = (stages["start_day"] >= 0) & (stages["planned_end"] <= config.n_days - SETTLE_DAYS)
    return stages[settled]


def stage_windows(runs: list[Run], config: GeneratorConfig = DEFAULT_CONFIG) -> np.ndarray:
    """Every run's picked stage window, stacked: shape (runs, WINDOW_DAYS, channels)."""
    return np.stack([stage_window(run, pick_stage(run, config), config) for run in runs])


def stage_slipped(run: Run, config: GeneratorConfig = DEFAULT_CONFIG) -> bool:
    """Whether the run's picked stage slipped. A stage still open at the end is already known to be late."""
    stage = pick_stage(run, config)
    if pd.isna(stage["actual_end"]):
        return True
    return stage["actual_end"] - stage["planned_end"] > SLIP_THRESHOLD


def requalifications(run: Run, family: int, start: int, end: int) -> int:
    """How many requalifications a family got from start up to, but not including, end."""
    events = run.events
    hits = (events["kind"] == "requalification") & (events["family"] == family)
    return int((hits & (events["day"] >= start) & (events["day"] < end)).sum())
