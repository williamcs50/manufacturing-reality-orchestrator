"""Prints the preregistered test results the final table leaves out, from the saved test run.

For both disturbances and every training seed: expected calibration error before and after temperature scaling with
its 95% bootstrap interval, the reliability table behind it, how often the gate passes, how often the cells cost
alignment names are in affected_cells, and how closely the two attribution methods agree. For seed 0, the one the
advisories come from, it also reports how often the inferred zone is in affected_cells.

It reads the scores the test run saved and never opens the test split, so it can run any number of times. The scores
stay local, so a fresh clone needs python -m scripts.test_run first.

Run from the repo root: python -m scripts.test_report
"""
import json
from typing import Any

import numpy as np

from contracts.config import load
from evaluation.harness import flag_threshold
from evaluation.runs import RUNS_DIR
from export.advisories import CELL_NAMES
from scripts.calibrate import calibration_error_with_interval, reliability_rows
from scripts.cost_alignment import affected_cells, named_cells_affected

CEILING = load()["evaluation"]["false_alarm_ceiling"]
ADVISORIES = RUNS_DIR.parent / "ui" / "advisories.json"


def inferred_zones_affected(
    advisories: list[dict[str, Any]], seeds: np.ndarray, slipped: np.ndarray, disturbed: np.ndarray
) -> list[bool]:
    """For each advisory on a stage that slipped, whether its inferred zone is in that stage's affected_cells."""
    row_of = {int(seed): row for row, seed in enumerate(seeds)}
    hits = []
    for advisory in advisories:
        row = row_of[int(advisory["stage_id"].split(",")[0].removeprefix("seed "))]
        if slipped[row]:
            cell = CELL_NAMES.index(advisory["zone_inferred_affected"])
            hits.append(cell in affected_cells(bool(disturbed[row]), True))
    return hits


def report_seed(saved: dict[str, np.ndarray], result: dict[str, Any], seed: str, threshold: float) -> None:
    """One training seed's results on one copy of test."""
    labels = saved["labels"]
    slipped = labels == 1
    logits, probabilities = saved[f"logits_s{seed}"], saved[f"probabilities_s{seed}"]
    flagged = logits >= threshold
    caught = flagged & slipped
    if not np.isclose(flagged[slipped].mean(), result["recall"]["value"]):
        raise ValueError(f"seed {seed}'s saved scores don't give the recall the test run reported")

    hits = named_cells_affected(saved["cost_effect_cells"][caught], saved["disturbed"][caught])
    print(f"  seed {seed}")
    print(f"    calibration error before {calibration_error_with_interval(1 / (1 + np.exp(-logits)), labels)}")
    print(f"    calibration error after  {calibration_error_with_interval(probabilities, labels)}")
    print("\n".join(f"  {row}" for row in reliability_rows(probabilities, labels)))
    print(f"    the gate passes {saved['passes_gate'][flagged].mean():.1%} of {int(flagged.sum())} flags")
    print(f"    cells named by cost alignment in affected_cells: {np.mean(hits):.1%} of {len(hits)}")
    agreement = result["attribution"]["same_top_as_gradient_shap"]
    print(f"    GradientShap picks the same top system for {agreement:.1%}")


def main() -> None:
    """Reports both copies of the newest test run."""
    test_run = sorted(RUNS_DIR.glob("*-test-run-s0"))[-1]
    metrics = json.loads((test_run / "run.json").read_text())["metrics"]
    exported = json.loads(ADVISORIES.read_text())
    if exported["test_run"] != test_run.name:
        raise ValueError(f"the advisories come from {exported['test_run']}, not {test_run.name}")

    print(f"From {test_run.name}")
    for copy, results in metrics["results"].items():
        saved = dict(np.load(test_run / f"{copy}.npz"))
        print(f"\n{copy}: {results['stages']} stages, {results['slipped']} slipped")
        for seed, run_name in metrics["transformer_runs"].items():
            val = np.load(RUNS_DIR / run_name / "val_scores.npz")
            threshold = flag_threshold(val["scores"][val["labels"] == 0], CEILING)
            report_seed(saved, results["seeds"][seed], seed, threshold)
        hits = inferred_zones_affected(
            exported["copies"][copy], saved["seeds"], saved["labels"] == 1, saved["disturbed"]
        )
        print(
            f"  seed {exported['seed']}'s inferred zones in affected_cells: {np.mean(hits):.1%} "
            f"of {len(hits)} caught slips"
        )


if __name__ == "__main__":
    main()
