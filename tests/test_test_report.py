"""Tests for the rest of the preregistered test results, written before scripts/test_report.py exists."""
import numpy as np

from generator.config import GeneratorConfig
from scripts.cost_alignment import named_cells_affected
from scripts.test_report import inferred_zones_affected

CONFIG = GeneratorConfig()
ASSEMBLY = CONFIG.n_cells - 1
HEAT_TREAT = ASSEMBLY - 1


def effects_at(*cells: list[int]) -> np.ndarray:
    """One row per stage, True at the cells given for it."""
    effects = np.zeros((len(cells), CONFIG.n_cells), dtype=bool)
    for row, named in enumerate(cells):
        effects[row, named] = True
    return effects


def test_each_named_cell_is_checked_against_its_own_stage() -> None:
    effects = effects_at([ASSEMBLY, HEAT_TREAT], [], [ASSEMBLY])
    disturbed = np.array([True, True, False])
    assert named_cells_affected(effects, disturbed) == [False, True, False]


def test_inferred_zones_only_count_caught_slips() -> None:
    advisories = [
        {"stage_id": "seed 1, SN-17, assembly", "zone_inferred_affected": "assembly"},
        {"stage_id": "seed 2, SN-17, assembly", "zone_inferred_affected": "heat treat"},
        {"stage_id": "seed 3, SN-17, assembly", "zone_inferred_affected": "assembly"},
        {"stage_id": "seed 4, SN-17, assembly", "zone_inferred_affected": "assembly"},
    ]
    slipped = np.array([True, True, False, True])
    disturbed = np.array([True, True, True, False])
    assert inferred_zones_affected(advisories, np.array([1, 2, 3, 4]), slipped, disturbed) == [True, False, False]
