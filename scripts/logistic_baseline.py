"""Fits the logistic regression baseline on train and compares it on val with the dashboard and the transformer.

It fits once, since Newton's method has no randomness, so there's one model and not one per seed. Each method gets
its own threshold at the 5% false alarm ceiling from val stages that didn't slip, the same way Gate 1 does it. It
prints the baseline's recall with its 95% bootstrap interval, the paired interval against the dashboard and against
each transformer seed, and the features with the largest weights. The model and its val scores get saved to
runs/<time>-logistic-s0 for the test run to read.

Run from the repo root, after scripts.train_transformer has trained seeds 0, 1 and 2:
python -m scripts.logistic_baseline
"""
import numpy as np

from contracts.config import load
from evaluation.dashboard import dashboard_scores, fit_dashboard
from evaluation.harness import paired_recall_difference_ci
from evaluation.logistic import fit_logistic, logistic_scores, summary_features
from evaluation.runs import latest_run, save_run
from generator.config import GeneratorConfig
from generator.dataset import calibration_windows
from generator.loader import config_fingerprint, load_split
from scripts.gate1 import CEILING, DASHBOARD_KIND, LEVEL, N_RESAMPLES, TRAINING_SEEDS, describe, flags_at_ceiling

CONFIG = GeneratorConfig()
CHANNELS = load()["channels"]["model"]
FEATURE_KINDS = ["mean", "spread", "recent", "slope"]
L2 = 1.0
TOP_WEIGHTS = 6


def feature_names() -> list[str]:
    """One name per summary feature, in the order summary_features returns them."""
    return [f"{kind} {channel}" for kind in FEATURE_KINDS for channel in CHANNELS]


def compare(name: str, a_flags: np.ndarray, b_flags: np.ndarray, labels: np.ndarray) -> str:
    """The recall difference between two methods' flags, with its paired bootstrap interval."""
    low, high = paired_recall_difference_ci(a_flags, b_flags, labels, N_RESAMPLES, LEVEL, seed=0)
    difference = a_flags[labels == 1].mean() - b_flags[labels == 1].mean()
    return f"{name} {difference:+.1%}, paired interval {low:+.1%} to {high:+.1%}"


def main() -> None:
    """Fits on train, scores val, and prints the comparisons."""
    train = load_split("train", CONFIG)
    val = load_split("val", CONFIG)
    labels = val.labels

    baseline = fit_logistic(summary_features(train.windows), train.labels, l2=L2)
    scores = logistic_scores(baseline, summary_features(val.windows))
    logistic_flags = flags_at_ceiling(scores, labels)

    dashboard = fit_dashboard(calibration_windows(CONFIG), DASHBOARD_KIND, CEILING)
    dashboard_flags = flags_at_ceiling(dashboard_scores(dashboard, val.windows), labels)

    print(f"val: {len(labels)} stages, {int(labels.sum())} slipped | ceiling {CEILING:.0%}")
    print(f"  {describe('logistic', logistic_flags, labels)}")
    print(f"  {describe('dashboard', dashboard_flags, labels)}")
    print(f"  {compare('logistic minus dashboard', logistic_flags, dashboard_flags, labels)}")

    for seed in TRAINING_SEEDS:
        saved = np.load(latest_run(seed) / "val_scores.npz")
        if not np.array_equal(saved["seeds"], val.seeds):
            raise ValueError(f"seed {seed}'s val scores are for different stages than the val split")
        transformer_flags = flags_at_ceiling(saved["scores"], labels)
        print(f"  seed {seed}: {compare('transformer minus logistic', transformer_flags, logistic_flags, labels)}")

    print("largest weights, per standard deviation of the feature on train:")
    for i in np.argsort(-np.abs(baseline.weights))[:TOP_WEIGHTS]:
        print(f"  {feature_names()[i]:<28} {baseline.weights[i]:+.2f}")

    recall = float(logistic_flags[labels == 1].mean())
    run_dir = save_run(
        "logistic",
        seed=0,
        metrics={"data_fingerprint": config_fingerprint(CONFIG), "settings": {"l2": L2}, "val_recall": recall},
    )
    np.savez(
        run_dir / "model.npz",
        feature_mean=baseline.feature_mean,
        feature_sd=baseline.feature_sd,
        weights=baseline.weights,
        bias=baseline.bias,
    )
    np.savez(run_dir / "val_scores.npz", seeds=val.seeds, scores=scores)
    print(f"saved to {run_dir}")


if __name__ == "__main__":
    main()
