"""D9 tests for building and checking advisories, written before export/advisories.py exists.

The interface these tests expect from export/advisories.py:
- CELL_NAMES names the 4 cells in line order: receiving, machining, heat treat, assembly
- slip_window(probability, calibrate_probabilities, calibrate_slip_sizes, k) takes calibrate stages that slipped,
  finds the k whose calibrated probability is closest to this stage's, and returns the floor of the 25th percentile
  and the ceiling of the 75th percentile of their slip sizes, as ints. k larger than the stages given, or
  probabilities and slip sizes of different lengths, raise ValueError
- high_cost_day_share(cell_cost, baseline, window_days, sd_above) returns, per stage and cell, the share of the last
  window_days days the cell's cost is more than sd_above standard deviations over its nominal mean
- cost_effect_entries(effects, high_day_share) turns one stage's cost effects into a list of
  {"cell": name, "high_cost_day_share": share}, highest share first, or one entry with cell "none" and share 0.0
- inferred_zone(effects, high_day_share) names the cell with a cost effect and the highest share, the later cell
  on a tie, or assembly when no cell has one
- gate_evidence(requalifications, window_days) turns one stage's daily requalification counts, prediction day last,
  into one sentence per day in the window that had any, newest first, or one sentence saying there were none
- look_here(channel) names the place to look for a model channel, starting with its system, and raises KeyError for
  a channel the model doesn't read
- top_channel_in(channel_attribution, system) takes one stage's absolute attribution per model channel, in contract
  order, and names the channel with the most attribution among that system's channels, so the place to look always
  agrees with the top system. A system the model doesn't read raises ValueError
- uses_causal_words(text) is True if the text uses a causal word or phrase, ignoring case
- describe(probability, top_system, top_share, gate_passed, cost_cell) writes the advisory's sentence. cost_cell is
  None when no cell had a cost effect
- missing_fields(advisory) lists every field that's None, an empty string, an empty list or dict, or NaN
- forms_before_limits(model_first, dashboard_first) is True for each stage the model flagged on an earlier day than
  the dashboard, or flagged when the dashboard never did
"""
from dataclasses import replace
from itertools import product

import numpy as np
import pytest

from contracts.advisory import Advisory
from contracts.config import load
from export.advisories import (
    CELL_NAMES,
    cost_effect_entries,
    describe,
    forms_before_limits,
    gate_evidence,
    high_cost_day_share,
    inferred_zone,
    look_here,
    missing_fields,
    slip_window,
    top_channel_in,
    uses_causal_words,
)
from gate.cost_alignment import CostBaseline
from generator.config import GeneratorConfig

CHANNELS = load()["channels"]["model"]
SYSTEMS = load()["channels"]["systems"]
WINDOW_DAYS = load()["timing"]["input_window_days"]
SD_ABOVE = load()["cost_effect"]["sd_above_baseline"]
FAMILY = GeneratorConfig().critical_family


def filled_advisory() -> Advisory:
    """An advisory with every field filled in."""
    return Advisory(
        stage_id="seed 14003, SN-14, assembly",
        rank=1,
        p_calibrated=0.64,
        attribution_by_system={"integrated_gradients": {"Teamcenter": 0.5, "D365": 0.1, "Opcenter": 0.4}},
        gate_passed=True,
        gate_evidence=[f"Epsilon3 requalification on family {FAMILY}, 2 working days before the prediction day"],
        cost_effects=[{"cell": "assembly", "high_cost_day_share": 0.8}],
        zones_read_from=["receiving", "machining", "assembly"],
        zone_inferred_affected="assembly",
        look_here="Opcenter at machining: dwell and cycle time",
        description="A stage with this pattern slipped about 64% of the time.",
        inferred_slip_window=(7, 12),
    )


def test_cells_are_named_in_line_order() -> None:
    assert CELL_NAMES == ("receiving", "machining", "heat treat", "assembly")


def test_slip_window_uses_the_closest_stages_by_probability() -> None:
    probabilities = np.array([0.1, 0.2, 0.3, 0.4, 0.5])
    slip_sizes = np.array([6, 8, 10, 20, 30])
    assert slip_window(0.22, probabilities, slip_sizes, k=3) == (7, 9)


def test_slip_window_refuses_more_neighbors_than_stages() -> None:
    with pytest.raises(ValueError):
        slip_window(0.5, np.array([0.1, 0.2]), np.array([6, 7]), k=3)


def test_slip_window_refuses_mismatched_lengths() -> None:
    with pytest.raises(ValueError):
        slip_window(0.5, np.array([0.1, 0.2, 0.3]), np.array([6, 7]), k=2)


def test_high_cost_day_share_counts_only_the_window_and_only_strictly_high_days() -> None:
    baseline = CostBaseline(
        cost_mean=np.array([10.0, 10.0]),
        cost_sd=np.array([1.0, 1.0]),
        flow_lower=np.zeros((2, 3)),
        flow_upper=np.ones((2, 3)),
        crossing_share=np.zeros(2),
    )
    cell_cost = np.full((1, WINDOW_DAYS, 2), 10.0)
    cell_cost[0, :-5, 0] = 50.0
    limit = 10.0 + SD_ABOVE * 1.0
    cell_cost[0, -5:, 0] = [limit + 1, limit + 1, limit + 1, 10.0, 10.0]
    cell_cost[0, -5:, 1] = limit
    share = high_cost_day_share(cell_cost, baseline, window_days=5, sd_above=SD_ABOVE)
    np.testing.assert_allclose(share, [[0.6, 0.0]])


def test_cost_effect_entries_list_cells_with_an_effect_highest_share_first() -> None:
    entries = cost_effect_entries(np.array([False, True, False, True]), np.array([0.2, 0.6, 0.0, 0.8]))
    assert entries == [
        {"cell": "assembly", "high_cost_day_share": 0.8},
        {"cell": "machining", "high_cost_day_share": 0.6},
    ]


def test_cost_effect_entries_say_none_when_no_cell_has_one() -> None:
    entries = cost_effect_entries(np.zeros(4, dtype=bool), np.array([0.2, 0.4, 0.0, 0.0]))
    assert entries == [{"cell": "none", "high_cost_day_share": 0.0}]


def test_inferred_zone_is_the_cost_effect_cell_with_the_most_high_days() -> None:
    assert inferred_zone(np.array([False, True, False, True]), np.array([0.2, 0.6, 0.0, 0.8])) == "assembly"
    assert inferred_zone(np.array([True, True, False, False]), np.array([0.6, 0.8, 0.0, 0.0])) == "machining"


def test_inferred_zone_picks_the_later_cell_on_a_tie() -> None:
    assert inferred_zone(np.array([True, True, False, False]), np.array([0.6, 0.6, 0.0, 0.0])) == "machining"


def test_inferred_zone_falls_back_to_assembly() -> None:
    assert inferred_zone(np.zeros(4, dtype=bool), np.array([0.9, 0.9, 0.9, 0.0])) == "assembly"


def test_gate_evidence_names_each_day_with_a_requalification_newest_first() -> None:
    requalifications = np.zeros(WINDOW_DAYS, dtype=int)
    requalifications[-1] = 1
    requalifications[-3] = 2
    requalifications[-10] = 1
    assert gate_evidence(requalifications, window_days=5) == [
        f"1 Epsilon3 requalification on family {FAMILY} on the prediction day",
        f"2 Epsilon3 requalifications on family {FAMILY}, 2 working days before the prediction day",
    ]


def test_gate_evidence_says_so_when_there_were_none() -> None:
    requalifications = np.zeros(WINDOW_DAYS, dtype=int)
    requalifications[-10] = 1
    assert gate_evidence(requalifications, window_days=5) == [
        f"No Epsilon3 requalification on family {FAMILY} in the last 5 working days"
    ]


def test_every_model_channel_has_a_place_to_look_that_starts_with_its_system() -> None:
    for channel in CHANNELS:
        assert look_here(channel).startswith(SYSTEMS[channel])


def test_top_channel_in_picks_within_the_system_even_when_another_system_has_a_bigger_channel() -> None:
    attribution = {"receipt_lateness": 0.10, "receipt_variance": 0.05, "dwell": 0.15, "cycle_time": 0.11, "wip": 0.25}
    attribution["eco_churn"] = 0.38
    per_channel = np.array([attribution[channel] for channel in CHANNELS])
    assert top_channel_in(per_channel, "Opcenter") == "wip"
    assert top_channel_in(per_channel, "D365") == "receipt_lateness"
    assert top_channel_in(per_channel, "Teamcenter") == "eco_churn"


def test_the_place_to_look_always_agrees_with_the_system() -> None:
    per_channel = np.random.default_rng(0).random(len(CHANNELS))
    for system in set(SYSTEMS.values()):
        assert look_here(top_channel_in(per_channel, system)).startswith(system)


def test_top_channel_in_refuses_a_system_the_model_does_not_read() -> None:
    with pytest.raises(ValueError):
        top_channel_in(np.ones(len(CHANNELS)), "Epsilon3")


def test_look_here_refuses_a_channel_the_model_does_not_read() -> None:
    with pytest.raises(KeyError):
        look_here("labor")


@pytest.mark.parametrize(
    "text",
    [
        "Churn caused the slip",
        "It slipped because of churn",
        "Late DUE TO receipts",
        "Receipts led to the delay",
        "Churn drove the slip",
    ],
)
def test_causal_wording_is_caught(text: str) -> None:
    assert uses_causal_words(text)


@pytest.mark.parametrize(
    "text",
    [
        "Engineering change churn moved together with rising dwell",
        "Stages with this pattern slipped about 40% of the time",
        "The receipts were due on Monday",
    ],
)
def test_correlational_wording_passes(text: str) -> None:
    assert not uses_causal_words(text)


def test_every_description_is_correlational_and_names_what_it_rests_on() -> None:
    systems = sorted(set(SYSTEMS.values()))
    for top_system, gate_passed, cost_cell in product(systems, [True, False], [None, *CELL_NAMES]):
        text = describe(0.42, top_system, 0.63, gate_passed, cost_cell)
        assert text
        assert not uses_causal_words(text)
        assert "42%" in text
        assert top_system in text
        if cost_cell is not None:
            assert cost_cell in text


def test_a_filled_advisory_has_nothing_missing() -> None:
    assert missing_fields(filled_advisory()) == []


def test_missing_fields_finds_blanks_empties_and_nan() -> None:
    advisory = replace(
        filled_advisory(), description="", gate_evidence=[], attribution_by_system={}, p_calibrated=float("nan")
    )
    assert sorted(missing_fields(advisory)) == ["attribution_by_system", "description", "gate_evidence", "p_calibrated"]


def test_a_false_gate_still_counts_as_filled() -> None:
    assert missing_fields(replace(filled_advisory(), gate_passed=False)) == []


def test_forms_before_limits_when_the_model_flags_first_or_the_dashboard_never_does() -> None:
    model_first = np.array([3.0, 5.0, np.nan, 2.0, 4.0])
    dashboard_first = np.array([5.0, 5.0, 1.0, np.nan, 2.0])
    np.testing.assert_array_equal(
        forms_before_limits(model_first, dashboard_first), [True, False, False, True, False]
    )
