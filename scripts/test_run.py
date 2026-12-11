"""The one test run: every frozen method on the test split, for both disturbances, once.

Everything frozen comes from earlier days, and nothing gets fit or tuned on test: each transformer seed's newest model
and its temperature, the logistic baseline, the dashboard, the gate's window, and each method's threshold at the 5%
false alarm ceiling, set on val. For each copy of test, ECO churn and supplier capacity, it reports:
- recall at the frozen thresholds with 95% bootstrap intervals, and the false alarm rate those thresholds give on test
- the paired interval of the transformer's recall minus the dashboard's, which is the final claim for ECO churn, and
  minus the logistic baseline's
- lead time, in working days from the first flag to the slip day, for the slips each method catches. Each method is
  scored on every day of the 60 days before the prediction day, with the transformer and logistic regression on a
  sliding window, and its first flag is the first day its score reaches its val threshold
- expected calibration error of the calibrated transformer, with a 95% bootstrap interval
- attribution on the caught disturbed slips: the share whose top system is the copy's root, how often GradientShap
  picks the same top system, and the week each system peaks
- the gate's hit rate with and without it, and the share of caught slips it keeps
- cost alignment's share of caught slips with a cost effect, next to the share on stages that didn't slip
Everything gets saved to runs/<time>-test-run-s0, and the script refuses to run again once a test run exists.

Run once, from the repo root: python -m scripts.test_run
To check the plumbing on val first, without opening test: python -m scripts.test_run --dry-run
"""
import json
import os
import sys
from typing import Any

import numpy as np
import torch
from captum.attr import GradientShap

from contracts.config import load
from evaluation.dashboard import Dashboard, chart, dashboard_scores, fit_dashboard
from evaluation.harness import bootstrap_ci, first_flag_index, flag_threshold, paired_recall_difference_ci
from evaluation.logistic import LogisticBaseline, logistic_scores, summary_features
from evaluation.runs import RUNS_DIR, latest_run, load_trained_model, require_same_setup, save_run
from gate.corroboration import gate_passes
from gate.cost_alignment import cost_effect_cells, nominal_cost_baseline
from generator.config import EcoChurnDisturbance, GeneratorConfig, SupplierCapacityDisturbance
from generator.context import load_context
from generator.dataset import CALIBRATION_SEEDS, PREDICTION_POINT, ROOT_SYSTEM, SLIP_THRESHOLD, calibration_windows
from generator.loader import (
    DISTURBANCES,
    Stages,
    config_fingerprint,
    load_histories,
    load_split,
    normalize,
    sliding_windows,
)
from generator.simulate import simulate
from generator.splits import OPEN_TEST_ENV
from model.attribution import integrated_gradients
from model.calibration import calibrated_probabilities, expected_calibration_error
from scripts.attribution import SHAP_SAMPLES, STEPS, SYSTEMS, share_matrix, weekly_peaks

CONFIG = GeneratorConfig()
CEILING = load()["evaluation"]["false_alarm_ceiling"]
LEVEL = load()["evaluation"]["bootstrap_ci"]
TRAINING_SEEDS = load()["decisions"]["training_seeds"]
SD_ABOVE = load()["cost_effect"]["sd_above_baseline"]
MIN_DAY_SHARE = load()["cost_effect"]["min_day_share"]
DASHBOARD_KIND = "ewma"
N_RESAMPLES = 2000
N_BINS = 10
ROOTS = {"eco_churn": ROOT_SYSTEM[EcoChurnDisturbance], "supplier": ROOT_SYSTEM[SupplierCapacityDisturbance]}
DAYS_TO_SLIP = PREDICTION_POINT + SLIP_THRESHOLD + 1
WINDOW_DAYS = load()["timing"]["input_window_days"]
BATCH = 8192


def interval(values: np.ndarray, statistic: Any = np.mean) -> dict[str, float]:
    """A statistic of the values with its 95% bootstrap interval."""
    low, high = bootstrap_ci(values, statistic, N_RESAMPLES, LEVEL, seed=0)
    return {"value": float(statistic(values)), "low": low, "high": high}


def text(result: dict[str, float]) -> str:
    """A result from interval as a percentage with its interval."""
    return f"{result['value']:.1%} ({result['low']:.1%} to {result['high']:.1%})"


def lead_days(daily_scores: np.ndarray, threshold: float) -> np.ndarray:
    """Working days from each stage's first flag to its slip day, or NaN for a stage never flagged.

    daily_scores is (stages, days), with the prediction day last, and the slip day is DAYS_TO_SLIP after it.
    """
    return (daily_scores.shape[1] - 1 - first_flag_index(daily_scores, threshold)) + DAYS_TO_SLIP


def dashboard_daily_scores(dashboard: Dashboard, windows: np.ndarray) -> np.ndarray:
    """The dashboard's score on each day, shaped (stages, days): its worst channel's chart over that channel's limit."""
    return (np.abs(chart(windows, dashboard.mean, dashboard.sd, dashboard.kind)) / dashboard.limit).max(axis=2)


def transformer_daily_scores(
    model: torch.nn.Module, mean: np.ndarray, sd: np.ndarray, histories: np.ndarray
) -> np.ndarray:
    """The transformer's logit for every window sliding across each history, shaped (stages, windows)."""
    windows = sliding_windows(histories, WINDOW_DAYS)
    flat = windows.reshape(-1, WINDOW_DAYS, windows.shape[-1])
    logits = []
    with torch.no_grad():
        for start in range(0, len(flat), BATCH):
            logits.append(model(torch.from_numpy(normalize(flat[start : start + BATCH], mean, sd))).numpy())
    return np.concatenate(logits).reshape(windows.shape[:2])


def logistic_daily_scores(baseline: LogisticBaseline, histories: np.ndarray) -> np.ndarray:
    """Logistic regression's logit for every window sliding across each history, shaped (stages, windows)."""
    windows = sliding_windows(histories, WINDOW_DAYS)
    flat = windows.reshape(-1, WINDOW_DAYS, windows.shape[-1])
    return logistic_scores(baseline, summary_features(flat)).reshape(windows.shape[:2])


def lead_summary(leads: np.ndarray) -> dict[str, float]:
    """The median lead time over caught slips with its interval, and the share flagged before the prediction day."""
    result = interval(leads, np.median)
    result["flagged_early"] = float((leads > DAYS_TO_SLIP).mean())
    return result


def calibration_error(probabilities: np.ndarray, labels: np.ndarray) -> dict[str, float]:
    """Expected calibration error with a bootstrap interval from resampling stages."""
    low, high = bootstrap_ci(
        np.arange(len(labels)),
        lambda rows: expected_calibration_error(probabilities[rows], labels[rows], N_BINS),
        N_RESAMPLES,
        LEVEL,
        seed=0,
    )
    return {"value": expected_calibration_error(probabilities, labels, N_BINS), "low": low, "high": high}


def attribution(model: torch.nn.Module, windows: torch.Tensor, root: str, seed: int) -> dict[str, Any]:
    """Integrated gradients and GradientShap on these windows, added up by system and compared with the root."""
    baseline = torch.zeros_like(windows)
    ig = integrated_gradients(model, windows, baseline, STEPS)
    torch.manual_seed(seed)
    np.random.seed(seed)
    shap = GradientShap(model).attribute(windows, baselines=torch.zeros(1, *windows.shape[1:]), n_samples=SHAP_SAMPLES)
    ig_shares, shap_shares = share_matrix(ig.numpy()), share_matrix(shap.detach().numpy())
    top = ig_shares.argmax(axis=1)
    return {
        "stages": int(len(windows)),
        "top_is_root": interval((top == SYSTEMS.index(root)).astype(float)),
        "top_system_share": {system: float((top == i).mean()) for i, system in enumerate(SYSTEMS)},
        "same_top_as_gradient_shap": float((top == shap_shares.argmax(axis=1)).mean()),
        "peak_week": weekly_peaks(ig.numpy()),
    }


def frozen_methods() -> dict[str, Any]:
    """Everything fixed before test: the models, the temperatures, the dashboard and every val threshold."""
    val = load_split("val", CONFIG)
    negatives = val.labels == 0
    run_dirs = {seed: latest_run(seed) for seed in TRAINING_SEEDS}
    setups = {seed: json.loads((run_dir / "run.json").read_text())["metrics"] for seed, run_dir in run_dirs.items()}
    require_same_setup(setups, config_fingerprint(CONFIG))

    transformers = {}
    for seed, run_dir in run_dirs.items():
        model, mean, sd = load_trained_model(run_dir)
        val_scores = np.load(run_dir / "val_scores.npz")["scores"]
        calibration = json.loads((run_dir / "calibration.json").read_text())
        transformers[seed] = {
            "model": model,
            "mean": mean,
            "sd": sd,
            "threshold": flag_threshold(val_scores[negatives], CEILING),
            "pos_weight": calibration["pos_weight"],
            "temperature": calibration["temperature"],
            "run": run_dir.name,
        }

    logistic_dir = sorted(RUNS_DIR.glob("*-logistic-s0"))[-1]
    saved = np.load(logistic_dir / "model.npz")
    logistic = LogisticBaseline(saved["feature_mean"], saved["feature_sd"], saved["weights"], float(saved["bias"]))
    logistic_val = np.load(logistic_dir / "val_scores.npz")["scores"]

    dashboard = fit_dashboard(calibration_windows(CONFIG), DASHBOARD_KIND, CEILING)
    dashboard_val = dashboard_scores(dashboard, val.windows)

    return {
        "transformers": transformers,
        "logistic": logistic,
        "logistic_threshold": flag_threshold(logistic_val[negatives], CEILING),
        "logistic_run": logistic_dir.name,
        "dashboard": dashboard,
        "dashboard_threshold": flag_threshold(dashboard_val[negatives], CEILING),
        "window_days": json.loads((RUNS_DIR / "gate-window.json").read_text())["window_days"],
    }


def evaluate_copy(
    split: str, copy: str, frozen: dict[str, Any], cost_baseline: Any
) -> tuple[dict[str, Any], dict[str, np.ndarray]]:
    """Every result for one copy of one split, plus each seed's raw scores for the advisory export."""
    stages: Stages = load_split(split, CONFIG, copy)
    context = load_context(split, CONFIG, copy)
    histories = load_histories(split, CONFIG, copy)
    if not np.array_equal(context.seeds, stages.seeds):
        raise ValueError(f"the {split} {copy} context and split cover different stages")
    if not np.allclose(histories[:, -WINDOW_DAYS:], stages.windows, rtol=1e-6):
        raise ValueError(f"the {split} {copy} histories don't end with the split's windows")
    labels = stages.labels
    slipped = labels == 1
    window_days = frozen["window_days"]

    dashboard_flags = dashboard_scores(frozen["dashboard"], stages.windows) >= frozen["dashboard_threshold"]
    logistic_flags = (
        logistic_scores(frozen["logistic"], summary_features(stages.windows)) >= frozen["logistic_threshold"]
    )
    dashboard_leads = lead_days(
        dashboard_daily_scores(frozen["dashboard"], stages.windows), frozen["dashboard_threshold"]
    )
    logistic_leads = lead_days(
        logistic_daily_scores(frozen["logistic"], histories), frozen["logistic_threshold"]
    )
    effects = cost_effect_cells(
        context.cell_cost, context.cell_flow, cost_baseline, window_days, SD_ABOVE, MIN_DAY_SHARE
    )
    any_effect = effects.any(axis=1).astype(float)
    passes_gate = gate_passes(context.requalifications, window_days)

    result: dict[str, Any] = {
        "stages": int(len(labels)),
        "slipped": int(slipped.sum()),
        "dashboard": {
            "recall": interval(dashboard_flags[slipped].astype(float)),
            "false_alarms": float(dashboard_flags[~slipped].mean()),
            "lead_days": lead_summary(dashboard_leads[dashboard_flags & slipped]),
        },
        "logistic": {
            "recall": interval(logistic_flags[slipped].astype(float)),
            "false_alarms": float(logistic_flags[~slipped].mean()),
            "lead_days": lead_summary(logistic_leads[logistic_flags & slipped]),
        },
        "cost_effect_on_stages_that_did_not_slip": float(any_effect[~slipped].mean()),
        "seeds": {},
    }
    raw = {"seeds": stages.seeds, "labels": labels, "disturbed": stages.disturbed}

    for seed, method in frozen["transformers"].items():
        windows = torch.from_numpy(normalize(stages.windows, method["mean"], method["sd"]))
        with torch.no_grad():
            logits = method["model"](windows).numpy()
        daily = transformer_daily_scores(method["model"], method["mean"], method["sd"], histories)
        if not np.allclose(daily[:, -1], logits, atol=1e-4):
            raise ValueError(f"seed {seed}'s sliding scores don't match its scores on the prediction day")
        flags = logits >= method["threshold"]
        caught = flags & slipped
        probabilities = calibrated_probabilities(logits, method["pos_weight"], method["temperature"])
        dashboard_low, dashboard_high = paired_recall_difference_ci(
            flags, dashboard_flags, labels, N_RESAMPLES, LEVEL, seed=0
        )
        logistic_low, logistic_high = paired_recall_difference_ci(
            flags, logistic_flags, labels, N_RESAMPLES, LEVEL, seed=0
        )
        gated = flags & passes_gate
        result["seeds"][seed] = {
            "recall": interval(flags[slipped].astype(float)),
            "false_alarms": float(flags[~slipped].mean()),
            "lead_days": lead_summary(lead_days(daily, method["threshold"])[caught]),
            "minus_dashboard": {
                "value": float(flags[slipped].mean() - dashboard_flags[slipped].mean()),
                "low": dashboard_low,
                "high": dashboard_high,
                "passes": dashboard_low > 0,
            },
            "minus_logistic": {
                "value": float(flags[slipped].mean() - logistic_flags[slipped].mean()),
                "low": logistic_low,
                "high": logistic_high,
            },
            "calibration_error": calibration_error(probabilities, labels),
            "attribution": attribution(
                method["model"], windows[caught & stages.disturbed], ROOTS[copy], seed
            ),
            "gate": {
                "hit_rate_without": float(labels[flags].mean()),
                "hit_rate_with": float(labels[gated].mean()) if gated.any() else float("nan"),
                "caught_slips_kept": float(passes_gate[caught].mean()),
            },
            "cost_effect_on_caught_slips": interval(any_effect[caught]),
        }
        raw[f"logits_s{seed}"] = logits
        raw[f"probabilities_s{seed}"] = probabilities
    raw["cost_effect_cells"] = effects
    raw["passes_gate"] = passes_gate
    return result, raw


def lead_text(lead: dict[str, float]) -> str:
    """A lead time summary from lead_summary, in working days."""
    return (
        f"median lead {lead['value']:g} days ({lead['low']:g} to {lead['high']:g}), "
        f"{lead['flagged_early']:.0%} flagged before the prediction day"
    )


def report(copy: str, result: dict[str, Any]) -> None:
    """Prints one copy's results."""
    print(f"\n{copy}: {result['stages']} stages, {result['slipped']} slipped")
    for name in ("dashboard", "logistic"):
        method = result[name]
        print(
            f"  {name:<10} recall {text(method['recall'])}, false alarms {method['false_alarms']:.1%}, "
            f"{lead_text(method['lead_days'])}"
        )
    print(f"  cost effect on stages that didn't slip: {result['cost_effect_on_stages_that_did_not_slip']:.1%}")
    for seed, seed_result in result["seeds"].items():
        dashboard, logistic = seed_result["minus_dashboard"], seed_result["minus_logistic"]
        attributed, gate = seed_result["attribution"], seed_result["gate"]
        calibration = seed_result["calibration_error"]
        print(
            f"  seed {seed}: recall {text(seed_result['recall'])}, false alarms {seed_result['false_alarms']:.1%}, "
            f"{lead_text(seed_result['lead_days'])}"
        )
        print(
            f"    minus dashboard {dashboard['value']:+.1%} ({dashboard['low']:+.1%} to {dashboard['high']:+.1%}), "
            f"{'passes' if dashboard['passes'] else 'does not pass'}"
        )
        print(f"    minus logistic {logistic['value']:+.1%} ({logistic['low']:+.1%} to {logistic['high']:+.1%})")
        print(
            f"    calibration error {calibration['value']:.3f} "
            f"({calibration['low']:.3f} to {calibration['high']:.3f})"
        )
        print(
            f"    attribution on {attributed['stages']} caught disturbed slips: top system is the root "
            f"{text(attributed['top_is_root'])}, same top as GradientShap {attributed['same_top_as_gradient_shap']:.1%}"
        )
        print(f"    top system: {', '.join(f'{s} {v:.1%}' for s, v in attributed['top_system_share'].items())}")
        print(f"    peak week: {', '.join(f'{s} {w}' for s, w in attributed['peak_week'].items())}")
        print(
            f"    gate: hit rate {gate['hit_rate_without']:.1%} without, {gate['hit_rate_with']:.1%} with, "
            f"keeps {gate['caught_slips_kept']:.1%} of caught slips"
        )
        print(f"    cost effect on caught slips {text(seed_result['cost_effect_on_caught_slips'])}")


def main(dry_run: bool) -> None:
    """Runs every frozen method on test, or on val for a dry run, and saves the results once."""
    if dry_run:
        split, copies = "val", ["eco_churn"]
        print("dry run on val: test stays locked, and nothing gets saved")
    else:
        if sorted(RUNS_DIR.glob("*-test-run-s0")):
            raise RuntimeError("the test split has already been opened. It only gets opened once")
        os.environ[OPEN_TEST_ENV] = "1"
        split, copies = "test", list(DISTURBANCES)

    frozen = frozen_methods()
    cost_baseline = nominal_cost_baseline([simulate(seed, CONFIG) for seed in CALIBRATION_SEEDS], CONFIG)
    print(
        f"gate window {frozen['window_days']} days, "
        f"a flag on the prediction day leads the slip by {DAYS_TO_SLIP} days"
    )

    results, raws = {}, {}
    for copy in copies:
        results[copy], raws[copy] = evaluate_copy(split, copy, frozen, cost_baseline)
        report(copy, results[copy])

    if dry_run:
        return

    run_dir = save_run(
        "test-run",
        seed=0,
        metrics={
            "data_fingerprint": config_fingerprint(CONFIG),
            "transformer_runs": {seed: method["run"] for seed, method in frozen["transformers"].items()},
            "logistic_run": frozen["logistic_run"],
            "window_days": frozen["window_days"],
            "results": results,
        },
    )
    for copy, raw in raws.items():
        np.savez(run_dir / f"{copy}.npz", **raw)
    print(f"\nsaved to {run_dir}")


if __name__ == "__main__":
    main(dry_run="--dry-run" in sys.argv[1:])
