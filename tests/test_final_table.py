"""D9 tests for the final test table, written before evaluation/final_table.py exists.

The interface these tests expect from evaluation/final_table.py:
- final_tables(results) takes the "results" a test run saved in its run.json and returns the build log's markdown:
  for each copy, a heading line "<copy name>, <n> slipped:" and a table with one row for the dashboard, one for
  logistic regression and one per transformer seed, then one gate table covering every copy and seed
- copies are named "ECO churn" and "Supplier capacity". Percentages have one decimal, calibration error three,
  and lead time is "<median> days"
"""
import json
from pathlib import Path
from typing import Any

from evaluation.final_table import final_tables

REPO = Path(__file__).resolve().parent.parent
TEST_RUN = sorted((REPO / "runs").glob("*-test-run-s0"))[-1] / "run.json"
BUILD_LOG = REPO / "docs" / "build-log.md"


def interval(value: float, low: float, high: float) -> dict[str, float]:
    """A result with its interval, the way the test run saves it."""
    return {"value": value, "low": low, "high": high}


def fake_results(passes: bool = True) -> dict[str, Any]:
    """One copy, one seed, with round numbers."""
    lead = {"value": 41.0, "low": 35.0, "high": 44.0, "flagged_early": 0.9}
    minus_dashboard = {"value": 0.116, "low": 0.041 if passes else -0.01, "high": 0.192, "passes": passes}
    return {
        "eco_churn": {
            "stages": 2000,
            "slipped": 172,
            "cost_effect_on_stages_that_did_not_slip": 0.017,
            "dashboard": {"recall": interval(0.32, 0.244, 0.39), "false_alarms": 0.059, "lead_days": lead},
            "logistic": {"recall": interval(0.419, 0.343, 0.494), "false_alarms": 0.053, "lead_days": lead},
            "seeds": {
                "0": {
                    "recall": interval(0.436, 0.36, 0.506),
                    "false_alarms": 0.056,
                    "lead_days": {**lead, "value": 40.5},
                    "minus_dashboard": minus_dashboard,
                    "minus_logistic": interval(0.017, -0.03, 0.065),
                    "calibration_error": interval(0.018, 0.012, 0.03),
                    "attribution": {"stages": 68, "top_is_root": interval(0.368, 0.265, 0.485)},
                    "gate": {"hit_rate_without": 0.421, "hit_rate_with": 0.483, "caught_slips_kept": 0.573},
                    "cost_effect_on_caught_slips": interval(0.32, 0.226, 0.427),
                }
            },
        }
    }


def test_each_copy_gets_a_heading_with_its_slips() -> None:
    assert "ECO churn, 172 slipped:" in final_tables(fake_results())


def test_the_baselines_get_recall_false_alarms_and_lead_time_only() -> None:
    lines = final_tables(fake_results()).splitlines()
    assert "| Dashboard | 32.0% (24.4 to 39.0) | 5.9% | 41 days | | | |" in lines
    assert "| Logistic regression | 41.9% (34.3 to 49.4) | 5.3% | 41 days | | | |" in lines


def test_a_transformer_seed_gets_every_column() -> None:
    lines = final_tables(fake_results()).splitlines()
    assert (
        "| Transformer, seed 0 | 43.6% (36.0 to 50.6) | 5.6% | 40.5 days | 0.018 | 36.8% of 68 "
        "| +11.6 (+4.1 to +19.2), passes |"
    ) in lines


def test_a_seed_that_misses_says_so() -> None:
    assert "+11.6 (-1.0 to +19.2), does not pass |" in final_tables(fake_results(passes=False))


def test_the_gate_table_has_a_row_per_copy_and_seed() -> None:
    assert "| ECO churn | 0 | 42.1% | 48.3% | 57.3% |" in final_tables(fake_results()).splitlines()


def test_the_build_log_has_every_table_row_from_the_real_test_run() -> None:
    results = json.loads(TEST_RUN.read_text())["metrics"]["results"]
    build_log = BUILD_LOG.read_text()
    rows = [line for line in final_tables(results).splitlines() if line.startswith("| ")]
    assert rows
    for row in rows:
        assert row in build_log, row
