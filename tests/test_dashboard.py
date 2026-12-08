"""D4 tests for the dashboard baseline, written before evaluation/dashboard.py exists."""
import numpy as np
import pytest

from contracts.config import load
from evaluation.dashboard import Dashboard, chart, dashboard_flags, dashboard_scores, first_flag_day, fit_dashboard
from generator.config import GeneratorConfig
from generator.dataset import WINDOW_DAYS, pick_stage, plan_disturbance, stage_window, window_ending
from generator.simulate import simulate

CONFIG = GeneratorConfig()
FALSE_ALARM_CEILING = load()["evaluation"]["false_alarm_ceiling"]
CALIBRATION_SEEDS = range(6000, 6100)
VAL_SEEDS = range(10000, 10050)
KINDS = ["ewma", "cusum"]


@pytest.fixture(scope="module")
def calibration_windows() -> np.ndarray:
    """Nominal windows used only to fit the dashboard, from seeds used for nothing else."""
    result = []
    for seed in CALIBRATION_SEEDS:
        run = simulate(seed, CONFIG)
        for last_day in range(WINDOW_DAYS - 1, CONFIG.n_days, 20):
            result.append(window_ending(run, last_day, CONFIG))
    return np.stack(result)


@pytest.fixture(scope="module")
def val_windows() -> tuple[np.ndarray, np.ndarray]:
    """Stage windows for 50 val seeds: nominal, then with the ECO churn disturbance."""
    nominal, disturbed = [], []
    for seed in VAL_SEEDS:
        for runs, disturbance in [(nominal, None), (disturbed, plan_disturbance(seed, CONFIG))]:
            run = simulate(seed, CONFIG, disturbance=disturbance)
            runs.append(stage_window(run, pick_stage(run, CONFIG), CONFIG))
    return np.stack(nominal), np.stack(disturbed)


def test_ewma_of_a_steady_channel_stays_at_zero() -> None:
    x = np.full((1, 60, 1), 3.0)
    assert np.allclose(chart(x, np.array([3.0]), np.array([1.0]), "ewma"), 0.0)


def test_ewma_moves_part_way_after_a_step() -> None:
    x = np.zeros((1, 60, 1))
    x[0, 30:, 0] = 1.0
    out = chart(x, np.array([0.0]), np.array([1.0]), "ewma")
    assert out[0, 30, 0] == pytest.approx(0.2)
    assert out[0, 59, 0] == pytest.approx(1.0, abs=0.01)


def test_cusum_grows_with_a_sustained_shift() -> None:
    x = np.zeros((1, 60, 1))
    x[0, 30:, 0] = 1.0
    out = chart(x, np.array([0.0]), np.array([1.0]), "cusum")
    assert out[0, 29, 0] == 0.0
    assert out[0, 59, 0] == pytest.approx(15.0)


@pytest.mark.parametrize("kind", KINDS)
def test_dashboard_alarms_on_about_5_percent_of_nominal_val_stages(
    kind: str, calibration_windows: np.ndarray, val_windows: tuple[np.ndarray, np.ndarray]
) -> None:
    dashboard = fit_dashboard(calibration_windows, kind, FALSE_ALARM_CEILING)
    nominal, _ = val_windows
    assert dashboard_flags(dashboard, nominal).mean() <= 2 * FALSE_ALARM_CEILING


@pytest.mark.parametrize("kind", KINDS)
def test_dashboard_misses_most_disturbed_stages(
    kind: str, calibration_windows: np.ndarray, val_windows: tuple[np.ndarray, np.ndarray]
) -> None:
    dashboard = fit_dashboard(calibration_windows, kind, FALSE_ALARM_CEILING)
    _, disturbed = val_windows
    assert dashboard_flags(dashboard, disturbed).mean() < 0.5


def test_first_flag_day_is_the_first_day_a_channel_reaches_its_limit() -> None:
    dashboard = Dashboard("cusum", np.array([0.0]), np.array([1.0]), np.array([5.0]))
    x = np.zeros((1, 60, 1))
    x[0, 40:, 0] = 1.0
    assert first_flag_day(dashboard, x).tolist() == [49.0]


def test_first_flag_day_is_nan_when_nothing_fires() -> None:
    dashboard = Dashboard("cusum", np.array([0.0]), np.array([1.0]), np.array([5.0]))
    assert np.isnan(first_flag_day(dashboard, np.zeros((1, 60, 1)))).all()


@pytest.mark.parametrize("kind", KINDS)
def test_first_flag_day_agrees_with_flags(
    kind: str, calibration_windows: np.ndarray, val_windows: tuple[np.ndarray, np.ndarray]
) -> None:
    dashboard = fit_dashboard(calibration_windows, kind, FALSE_ALARM_CEILING)
    _, disturbed = val_windows
    flagged = dashboard_flags(dashboard, disturbed)
    assert (~np.isnan(first_flag_day(dashboard, disturbed)) == flagged).all()


def test_dashboard_score_is_the_largest_peak_over_its_limit() -> None:
    dashboard = Dashboard("cusum", np.zeros(2), np.ones(2), np.array([5.0, 10.0]))
    x = np.zeros((1, 60, 2))
    x[0, 40:, 0] = 1.0
    x[0, 30:, 1] = 1.0
    assert dashboard_scores(dashboard, x).tolist() == pytest.approx([max(10.0 / 5.0, 15.0 / 10.0)])


@pytest.mark.parametrize("kind", KINDS)
def test_a_score_of_one_or_more_means_the_dashboard_fires(
    kind: str, calibration_windows: np.ndarray, val_windows: tuple[np.ndarray, np.ndarray]
) -> None:
    dashboard = fit_dashboard(calibration_windows, kind, FALSE_ALARM_CEILING)
    nominal, disturbed = val_windows
    windows = np.concatenate([nominal, disturbed])
    assert ((dashboard_scores(dashboard, windows) >= 1.0) == dashboard_flags(dashboard, windows)).all()
