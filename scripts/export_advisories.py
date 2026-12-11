"""Exports an Advisory for every stage the test run flagged, and checks each one before writing them for the interface.

It reads what the test run already scored and changes nothing about it: seed 0's model, its val threshold and
temperature, and each stage's gate and cost results. It refuses to run until the test run exists. For every stage
seed 0 flagged, in both copies of test, it adds:
- attribution by system from integrated gradients and GradientShap, and a place to look from the top channel
- the evidence the gate found, the cells with a cost effect, and the zone it infers is affected
- a correlational description, and an inferred slip window from the 30 slipped calibrate stages closest in
  calibrated probability
Then it checks every advisory has every field filled and no causal wording, and counts the stages where the model
flagged before the dashboard's first alarm. The advisories get written to ui/advisories.json.

Run from the repo root, after scripts.test_run: python -m scripts.export_advisories
The first run simulates calibrate again for its slip sizes, which takes a few minutes.
"""
import json
import os
from dataclasses import asdict
from pathlib import Path
from typing import Any

import numpy as np
import torch
from captum.attr import GradientShap

from contracts.advisory import Advisory
from contracts.config import load
from evaluation.harness import first_flag_index
from evaluation.runs import RUNS_DIR
from export.advisories import (
    cost_effect_entries,
    describe,
    forms_before_limits,
    gate_evidence,
    high_cost_day_share,
    inferred_zone,
    look_here,
    missing_fields,
    slip_window,
    uses_causal_words,
)
from gate.cost_alignment import CostBaseline, nominal_cost_baseline
from generator.config import GeneratorConfig
from generator.context import load_context
from generator.dataset import CALIBRATION_SEEDS, pick_stage
from generator.loader import load_histories, load_slip_sizes, load_split, normalize
from generator.simulate import simulate
from generator.splits import OPEN_TEST_ENV
from model.attribution import integrated_gradients
from model.calibration import calibrated_probabilities
from scripts.attribution import SHAP_SAMPLES, STEPS, SYSTEMS, share_matrix
from scripts.test_run import dashboard_daily_scores, frozen_methods, transformer_daily_scores

CONFIG = GeneratorConfig()
CHANNELS = load()["channels"]["model"]
SD_ABOVE = load()["cost_effect"]["sd_above_baseline"]
SEED = 0
COPIES = ["eco_churn", "supplier"]
NEIGHBORS = 30
ZONES_READ_FROM = ["receiving", "machining", "assembly"]
OUTPUT = Path(__file__).resolve().parent.parent / "ui" / "advisories.json"


def calibrate_reference(method: dict[str, Any]) -> tuple[np.ndarray, np.ndarray]:
    """The calibrated probability and slip size of every calibrate stage that slipped, for the slip window."""
    calibrate = load_split("calibrate", CONFIG)
    windows = torch.from_numpy(normalize(calibrate.windows, method["mean"], method["sd"]))
    with torch.no_grad():
        logits = method["model"](windows).numpy()
    probabilities = calibrated_probabilities(logits, method["pos_weight"], method["temperature"])
    slipped = calibrate.labels == 1
    return probabilities[slipped], load_slip_sizes("calibrate", CONFIG)[slipped]


def attributions(model: torch.nn.Module, windows: torch.Tensor) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """System shares from integrated gradients and GradientShap, and each stage's top channel by the first."""
    ig = integrated_gradients(model, windows, torch.zeros_like(windows), STEPS)
    torch.manual_seed(SEED)
    np.random.seed(SEED)
    shap = GradientShap(model).attribute(windows, baselines=torch.zeros(1, *windows.shape[1:]), n_samples=SHAP_SAMPLES)
    top_channel = np.abs(ig.numpy()).sum(axis=1).argmax(axis=1)
    return share_matrix(ig.numpy()), share_matrix(shap.detach().numpy()), top_channel


def export_copy(
    copy: str,
    saved: dict[str, np.ndarray],
    frozen: dict[str, Any],
    reference: tuple[np.ndarray, np.ndarray],
    cost_baseline: CostBaseline,
) -> tuple[list[Advisory], np.ndarray]:
    """Every advisory for one copy of test, ranked by calibrated probability, and whether each formed first."""
    method = frozen["transformers"][SEED]
    window_days = frozen["window_days"]
    stages = load_split("test", CONFIG, copy)
    context = load_context("test", CONFIG, copy)
    histories = load_histories("test", CONFIG, copy)
    if not np.array_equal(saved["seeds"], stages.seeds):
        raise ValueError(f"the test run's {copy} scores are for different stages than the {copy} copy")

    probabilities = saved[f"probabilities_s{SEED}"]
    flagged = np.flatnonzero(saved[f"logits_s{SEED}"] >= method["threshold"])
    flagged = flagged[np.argsort(-probabilities[flagged], kind="stable")]

    windows = torch.from_numpy(normalize(stages.windows[flagged], method["mean"], method["sd"]))
    ig_shares, shap_shares, top_channel = attributions(method["model"], windows)
    model_daily = transformer_daily_scores(method["model"], method["mean"], method["sd"], histories[flagged])
    model_first = first_flag_index(model_daily, method["threshold"])
    dashboard_first = first_flag_index(
        dashboard_daily_scores(frozen["dashboard"], stages.windows[flagged]), frozen["dashboard_threshold"]
    )
    high_share = high_cost_day_share(context.cell_cost[flagged], cost_baseline, window_days, SD_ABOVE)
    effects = saved["cost_effect_cells"][flagged]
    passed = saved["passes_gate"][flagged]
    stage = pick_stage(simulate(int(stages.seeds[0]), CONFIG), CONFIG)

    advisories = []
    for i, row in enumerate(flagged):
        top_system = SYSTEMS[int(ig_shares[i].argmax())]
        cost_cells = [entry["cell"] for entry in cost_effect_entries(effects[i], high_share[i])]
        p = float(probabilities[row])
        advisories.append(
            Advisory(
                stage_id=f"seed {int(stages.seeds[row])}, SN-{int(stage['sn'])}, {stage['stage']}",
                rank=i + 1,
                p_calibrated=p,
                attribution_by_system={
                    "integrated_gradients": {s: float(ig_shares[i, j]) for j, s in enumerate(SYSTEMS)},
                    "gradient_shap": {s: float(shap_shares[i, j]) for j, s in enumerate(SYSTEMS)},
                },
                gate_passed=bool(passed[i]),
                gate_evidence=gate_evidence(context.requalifications[row], window_days),
                cost_effects=cost_effect_entries(effects[i], high_share[i]),
                zones_read_from=ZONES_READ_FROM,
                zone_inferred_affected=inferred_zone(effects[i], high_share[i]),
                look_here=look_here(CHANNELS[int(top_channel[i])]),
                description=describe(
                    p,
                    top_system,
                    float(ig_shares[i].max()),
                    bool(passed[i]),
                    None if cost_cells == ["none"] else cost_cells[0],
                ),
                inferred_slip_window=slip_window(p, reference[0], reference[1], NEIGHBORS),
            )
        )
    return advisories, forms_before_limits(model_first, dashboard_first)


def main() -> None:
    """Exports and checks every advisory, then writes them for the interface."""
    test_runs = sorted(RUNS_DIR.glob("*-test-run-s0"))
    if not test_runs:
        raise RuntimeError("run python -m scripts.test_run first. The export only reads stages it already scored")
    os.environ[OPEN_TEST_ENV] = "1"

    frozen = frozen_methods()
    reference = calibrate_reference(frozen["transformers"][SEED])
    cost_baseline = nominal_cost_baseline([simulate(seed, CONFIG) for seed in CALIBRATION_SEEDS], CONFIG)

    output: dict[str, Any] = {"test_run": test_runs[-1].name, "seed": SEED, "copies": {}}
    problems = []
    for copy in COPIES:
        saved = dict(np.load(test_runs[-1] / f"{copy}.npz"))
        advisories, formed_first = export_copy(copy, saved, frozen, reference, cost_baseline)
        for advisory, first in zip(advisories, formed_first):
            missing = missing_fields(advisory)
            if missing:
                problems.append(f"{advisory.stage_id}: missing {', '.join(missing)}")
            if uses_causal_words(advisory.description):
                problems.append(f"{advisory.stage_id}: causal wording in {advisory.description!r}")
        output["copies"][copy] = [
            {**asdict(advisory), "forms_before_limits": bool(first)}
            for advisory, first in zip(advisories, formed_first)
        ]
        print(
            f"{copy}: {len(advisories)} advisories, {int(formed_first.sum())} formed before the dashboard's first alarm"
        )
        if advisories:
            print(f"  top ranked: {advisories[0].to_json()}")

    if problems:
        raise ValueError("advisories failed their checks:\n" + "\n".join(problems))
    if not any(item["forms_before_limits"] for items in output["copies"].values() for item in items):
        raise ValueError("no exported stage formed before any single system's limit tripped")

    OUTPUT.parent.mkdir(exist_ok=True)
    OUTPUT.write_text(json.dumps(output, indent=2) + "\n")
    print(f"every advisory has every field filled and no causal wording. Written to {OUTPUT}")


if __name__ == "__main__":
    main()
