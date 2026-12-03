"""D3 tests for the held out supplier capacity disturbance, written before it exists."""
import numpy as np
import pandas as pd
import pytest

from generator.config import GeneratorConfig, SupplierCapacityDisturbance
from generator.dataset import pick_stage, plan_supplier_disturbance, stage_labels
from generator.simulate import Run, simulate
from generator.splits import OPEN_TEST_ENV, LockedSplitError
from tests.test_disturbance import stage_slipped

CONFIG = GeneratorConfig()
SEEDS = range(7000, 7050)
TABLES = ["family_daily", "cell_daily", "events"]


@pytest.fixture(scope="module")
def triples() -> list[tuple[Run, Run, SupplierCapacityDisturbance]]:
    """For each seed: the nominal run, the supplier disturbed run, and the disturbance."""
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv(OPEN_TEST_ENV, "1")
        disturbances = [plan_supplier_disturbance(seed, CONFIG) for seed in SEEDS]
    return [
        (simulate(seed, CONFIG), simulate(seed, CONFIG, disturbance=d), d)
        for seed, d in zip(SEEDS, disturbances)
    ]


def requalifications(run: Run, family: int, start: int, end: int) -> int:
    events = run.events
    hits = (events["kind"] == "requalification") & (events["family"] == family)
    return int((hits & (events["day"] >= start) & (events["day"] < end)).sum())


def test_planner_refuses_without_the_test_flag(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(OPEN_TEST_ENV, raising=False)
    with pytest.raises(LockedSplitError):
        plan_supplier_disturbance(SEEDS[0], CONFIG)


def test_nothing_changes_before_onset(triples: list[tuple[Run, Run, SupplierCapacityDisturbance]]) -> None:
    for nominal, disturbed, d in triples:
        for name in TABLES:
            before = getattr(nominal, name)
            after = getattr(disturbed, name)
            pd.testing.assert_frame_equal(
                before[before["day"] < d.onset_day].reset_index(drop=True),
                after[after["day"] < d.onset_day].reset_index(drop=True),
            )


def test_engineering_changes_are_untouched(triples: list[tuple[Run, Run, SupplierCapacityDisturbance]]) -> None:
    for nominal, disturbed, _ in triples:
        nominal_ecos = nominal.events[nominal.events["kind"] == "eco_release"].reset_index(drop=True)
        disturbed_ecos = disturbed.events[disturbed.events["kind"] == "eco_release"].reset_index(drop=True)
        pd.testing.assert_frame_equal(nominal_ecos, disturbed_ecos)


def test_requalifications_rise_but_less_than_eco_churn(
    triples: list[tuple[Run, Run, SupplierCapacityDisturbance]],
) -> None:
    extra = sum(
        requalifications(disturbed, d.family, d.onset_day, d.onset_day + d.n_days)
        - requalifications(nominal, d.family, d.onset_day, d.onset_day + d.n_days)
        for nominal, disturbed, d in triples
    )
    eco_churn_extra = (CONFIG.disturbance_rate_multiplier - 1) * CONFIG.eco_rate * CONFIG.disturbance_days * len(SEEDS)
    assert 0 < extra < eco_churn_extra


def test_supplier_disturbance_raises_slip_rate(triples: list[tuple[Run, Run, SupplierCapacityDisturbance]]) -> None:
    nominal_rate = np.mean([stage_slipped(nominal) for nominal, _, _ in triples])
    disturbed_rate = np.mean([stage_slipped(disturbed) for _, disturbed, _ in triples])
    assert disturbed_rate > nominal_rate


def test_labels_name_dynamics_365_as_root(triples: list[tuple[Run, Run, SupplierCapacityDisturbance]]) -> None:
    _, disturbed, d = triples[0]
    labels = stage_labels(disturbed, pick_stage(disturbed, CONFIG), CONFIG, d)
    assert labels["root"] == "Dynamics 365, family 0"
    assert labels["onset"] == d.onset_day