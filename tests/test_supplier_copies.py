"""D9 tests for the supplier capacity disturbance's test copies, written before the loader supports them.

The interface these tests expect from generator/loader.py and generator/context.py:
- plan_for(seed, config, disturbance="eco_churn") returns the disturbance this seed gets in that copy: the ECO churn
  or supplier capacity disturbance on seeds where is_disturbed is True, and None on the rest. "supplier" needs the
  test flag, and any other name raises ValueError
- build_stages, build_context, load_split and load_context take disturbance="eco_churn" as a last argument and use
  plan_for, so the two copies share every nominal stage
- cache_name(name, disturbance="eco_churn") names a split's cached files: the split's name for ECO churn, so the files
  already on disk stay valid, and "<name>-supplier" for the supplier copy
- load_split and load_context refuse the supplier copy of any split but test, with ValueError
"""
import numpy as np
import pytest

from generator.config import EcoChurnDisturbance, GeneratorConfig, SupplierCapacityDisturbance
from generator.context import StageContext, build_context, load_context, requalification_counts, window_days
from generator.dataset import pick_stage, plan_disturbance, plan_supplier_disturbance, stage_labels
from generator.loader import Stages, build_stages, cache_name, is_disturbed, load_split, plan_for
from generator.simulate import simulate
from generator.splits import OPEN_TEST_ENV, LockedSplitError

CONFIG = GeneratorConfig()
SEEDS = range(20000, 20020)


@pytest.fixture
def test_flag(monkeypatch: pytest.MonkeyPatch) -> None:
    """Sets the D9 flag for one test only."""
    monkeypatch.setenv(OPEN_TEST_ENV, "1")


@pytest.fixture(scope="module")
def copies() -> tuple[Stages, Stages]:
    """The same seeds built as an ECO churn copy and a supplier copy."""
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv(OPEN_TEST_ENV, "1")
        return build_stages(SEEDS, CONFIG), build_stages(SEEDS, CONFIG, disturbance="supplier")


@pytest.fixture(scope="module")
def supplier_context() -> StageContext:
    """The supplier copy's context for the same seeds."""
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv(OPEN_TEST_ENV, "1")
        return build_context(SEEDS, CONFIG, disturbance="supplier")


def disturbed_seed() -> int:
    """The first seed in SEEDS that gets a disturbance."""
    return next(seed for seed in SEEDS if is_disturbed(seed))


def nominal_seed() -> int:
    """The first seed in SEEDS that doesn't."""
    return next(seed for seed in SEEDS if not is_disturbed(seed))


def test_plan_for_gives_the_eco_churn_disturbance_by_default() -> None:
    assert plan_for(disturbed_seed(), CONFIG) == plan_disturbance(disturbed_seed(), CONFIG)
    assert isinstance(plan_for(disturbed_seed(), CONFIG), EcoChurnDisturbance)
    assert plan_for(nominal_seed(), CONFIG) is None


def test_plan_for_gives_the_supplier_disturbance_on_the_same_seeds(test_flag: None) -> None:
    planned = plan_for(disturbed_seed(), CONFIG, "supplier")
    assert isinstance(planned, SupplierCapacityDisturbance)
    assert planned == plan_supplier_disturbance(disturbed_seed(), CONFIG)
    assert plan_for(nominal_seed(), CONFIG, "supplier") is None


def test_the_supplier_copy_needs_the_test_flag(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(OPEN_TEST_ENV, raising=False)
    with pytest.raises(LockedSplitError):
        plan_for(disturbed_seed(), CONFIG, "supplier")


def test_an_unknown_disturbance_is_refused() -> None:
    with pytest.raises(ValueError):
        plan_for(disturbed_seed(), CONFIG, "earthquake")


def test_both_copies_share_every_nominal_stage_and_differ_on_disturbed_ones(copies: tuple[Stages, Stages]) -> None:
    eco_churn, supplier = copies
    np.testing.assert_array_equal(eco_churn.seeds, supplier.seeds)
    np.testing.assert_array_equal(eco_churn.disturbed, supplier.disturbed)

    nominal = ~eco_churn.disturbed
    np.testing.assert_array_equal(eco_churn.windows[nominal], supplier.windows[nominal])
    np.testing.assert_array_equal(eco_churn.labels[nominal], supplier.labels[nominal])
    for i in np.flatnonzero(eco_churn.disturbed):
        assert not np.array_equal(eco_churn.windows[i], supplier.windows[i])


def test_supplier_labels_come_from_the_supplier_runs(copies: tuple[Stages, Stages], test_flag: None) -> None:
    _, supplier = copies
    for i, seed in enumerate(SEEDS):
        run = simulate(seed, CONFIG, disturbance=plan_for(seed, CONFIG, "supplier"))
        expected = stage_labels(run, pick_stage(run, CONFIG), CONFIG, plan_for(seed, CONFIG, "supplier"))
        assert supplier.labels[i] == float(expected["slipped"])


def test_the_supplier_context_reads_the_supplier_runs(supplier_context: StageContext, test_flag: None) -> None:
    seed = disturbed_seed()
    run = simulate(seed, CONFIG, disturbance=plan_for(seed, CONFIG, "supplier"))
    expected = requalification_counts(run, window_days(run, CONFIG), CONFIG)
    np.testing.assert_array_equal(supplier_context.requalifications[SEEDS.index(seed)], expected)


def test_the_eco_churn_copy_keeps_its_cache_name_and_the_supplier_copy_gets_its_own() -> None:
    assert cache_name("val") == "val"
    assert cache_name("test") == "test"
    assert cache_name("test", "supplier") == "test-supplier"


def test_only_test_gets_a_supplier_copy() -> None:
    with pytest.raises(ValueError):
        load_split("val", CONFIG, disturbance="supplier")
    with pytest.raises(ValueError):
        load_context("val", CONFIG, disturbance="supplier")
