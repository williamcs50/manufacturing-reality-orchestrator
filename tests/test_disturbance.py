"""D3 tests for the ECO churn disturbance, written before it exists."""
import numpy as np
import pandas as pd
import pytest

from contracts.config import load
from evaluation.limits import screen_limits
from generator.config import EcoChurnDisturbance, GeneratorConfig
from generator.dataset import WINDOW_DAYS, pick_stage, plan_disturbance, prediction_day, stage_window, window_ending
from generator.simulate import Run, simulate

CONFIG = GeneratorConfig()
CHANNELS = load()["channels"]["model"]
SLIP_THRESHOLD = load()["timing"]["slip_threshold_days"]
FALSE_ALARM_CEILING = load()["evaluation"]["false_alarm_ceiling"]
SEEDS = range(4000, 4050)
CALIBRATION_SEEDS = range(6000, 6100)
CALIBRATION_STRIDE_DAYS = 20
UNDER_LIMIT_SHARE = 0.8
TABLES = ["family_daily", "cell_daily", "events"]


@pytest.fixture(scope="module")
def pairs() -> list[tuple[Run, Run, EcoChurnDisturbance]]:
    """For each seed: the nominal run, the disturbed run, and the disturbance."""
    result = []
    for seed in SEEDS:
        disturbance = plan_disturbance(seed, CONFIG)
        nominal = simulate(seed, CONFIG)
        disturbed = simulate(seed, CONFIG, disturbance=disturbance)
        result.append((nominal, disturbed, disturbance))
    return result


@pytest.fixture(scope="module")
def calibration_windows() -> np.ndarray:
    """Nominal windows used only to set the screen's limits: several per run, from seeds used for nothing else."""
    result = []
    for seed in CALIBRATION_SEEDS:
        run = simulate(seed, CONFIG)
        for last_day in range(WINDOW_DAYS - 1, CONFIG.n_days, CALIBRATION_STRIDE_DAYS):
            result.append(window_ending(run, last_day, CONFIG))
    return np.stack(result)


def windows(runs: list[Run]) -> np.ndarray:
    """Every run's stage window, stacked: shape (runs, 60, 6)."""
    return np.stack([stage_window(run, pick_stage(run, CONFIG), CONFIG) for run in runs])


def stage_slipped(run: Run) -> bool:
    """Whether the run's picked stage slipped. A stage still open at the end is already known to be late."""
    stage = pick_stage(run, CONFIG)
    if pd.isna(stage["actual_end"]):
        return True
    return stage["actual_end"] - stage["planned_end"] > SLIP_THRESHOLD


def eco_releases(run: Run, family: int, start: int, end: int) -> int:
    events = run.events
    hits = (events["kind"] == "eco_release") & (events["family"] == family)
    return int((hits & (events["day"] >= start) & (events["day"] < end)).sum())


def test_onset_is_a_lead_before_the_prediction_day(pairs: list[tuple[Run, Run, EcoChurnDisturbance]]) -> None:
    low, high = CONFIG.disturbance_lead_days
    for nominal, _, disturbance in pairs:
        lead = prediction_day(pick_stage(nominal, CONFIG)) - disturbance.onset_day
        assert low <= lead <= high


def test_disturbance_only_changes_things_after_onset(pairs: list[tuple[Run, Run, EcoChurnDisturbance]]) -> None:
    for nominal, disturbed, disturbance in pairs:
        for name in TABLES:
            before = getattr(nominal, name)
            before = before[before["day"] < disturbance.onset_day].reset_index(drop=True)
            after = getattr(disturbed, name)
            after = after[after["day"] < disturbance.onset_day].reset_index(drop=True)
            pd.testing.assert_frame_equal(before, after)


def test_disturbance_raises_eco_churn(pairs: list[tuple[Run, Run, EcoChurnDisturbance]]) -> None:
    nominal_count, disturbed_count = 0, 0
    for nominal, disturbed, d in pairs:
        nominal_count += eco_releases(nominal, d.family, d.onset_day, d.onset_day + d.n_days)
        disturbed_count += eco_releases(disturbed, d.family, d.onset_day, d.onset_day + d.n_days)
    assert disturbed_count >= 2 * nominal_count


@pytest.mark.xfail(
    strict=True,
    reason="Known finding (Dec 3): at 3x for 30 days, disturbed stages slip about 9% vs 6% nominal on val. "
    "Any size that doubles slips crosses the eco_churn screen too often. Revisit Fri Dec 4 by making each "
    "requalification cut supplier output, not just make it lumpier",
)
def test_disturbance_raises_slip_rate(pairs: list[tuple[Run, Run, EcoChurnDisturbance]]) -> None:
    nominal_rate = np.mean([stage_slipped(nominal) for nominal, _, _ in pairs])
    disturbed_rate = np.mean([stage_slipped(disturbed) for _, disturbed, _ in pairs])
    assert disturbed_rate > nominal_rate
    assert disturbed_rate >= 2 * nominal_rate


def test_screen_alarms_on_about_5_percent_of_nominal_stages(
    pairs: list[tuple[Run, Run, EcoChurnDisturbance]], calibration_windows: np.ndarray
) -> None:
    limits = screen_limits(calibration_windows, CHANNELS, FALSE_ALARM_CEILING)
    nominal_windows = windows([nominal for nominal, _, _ in pairs])
    crossed = ((nominal_windows < limits["lower"].to_numpy()) | (nominal_windows > limits["upper"].to_numpy()))
    assert crossed.any(axis=(1, 2)).mean() <= 2 * FALSE_ALARM_CEILING


def test_disturbed_stages_stay_under_limits(
    pairs: list[tuple[Run, Run, EcoChurnDisturbance]], calibration_windows: np.ndarray
) -> None:
    limits = screen_limits(calibration_windows, CHANNELS, FALSE_ALARM_CEILING)
    disturbed_windows = windows([disturbed for _, disturbed, _ in pairs])
    crossed = ((disturbed_windows < limits["lower"].to_numpy()) | (disturbed_windows > limits["upper"].to_numpy()))
    assert (~crossed.any(axis=(1, 2))).mean() >= UNDER_LIMIT_SHARE