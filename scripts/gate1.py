"""Gate 1: does the transformer catch more slips than the dashboard on val, at the same 5% false alarm ceiling?

Both methods give every val stage a score, and each gets its own threshold from val stages that didn't slip, with
flag_threshold. For each training seed it prints both recalls with 95% bootstrap intervals, each method's actual
false alarm rate, and the paired bootstrap interval of the recall difference. A seed passes when that interval
sits entirely above 0, and Gate 1 passes only when all 3 seeds do. The transformer runs without the gate.

Run from the repo root, after scripts.train_transformer has trained seeds 0, 1 and 2: python -m scripts.gate1
"""
from pathlib import Path

import numpy as np

from contracts.config import load
from evaluation.dashboard import dashboard_scores, fit_dashboard
from evaluation.harness import bootstrap_ci, flag_threshold, paired_recall_difference_ci
from evaluation.runs import RUNS_DIR
from generator.config import GeneratorConfig
from generator.dataset import WINDOW_DAYS, window_ending
from generator.loader import load_split
from generator.simulate import simulate
from tests.test_disturbance import CALIBRATION_SEEDS, CALIBRATION_STRIDE_DAYS

CONFIG = GeneratorConfig()
CEILING = load()["evaluation"]["false_alarm_ceiling"]
LEVEL = load()["evaluation"]["bootstrap_ci"]
TRAINING_SEEDS = load()["decisions"]["training_seeds"]
N_RESAMPLES = 2000
DASHBOARD_KIND = "ewma"


def latest_val_scores(seed: int) -> Path:
    """The val scores from the most recent training run of this seed."""
    runs = sorted(RUNS_DIR.glob(f"*-transformer-s{seed}"))
    if not runs:
        raise FileNotFoundError(f"no training run for seed {seed}. Run python -m scripts.train_transformer {seed}")
    return runs[-1] / "val_scores.npz"


def flags_at_ceiling(scores: np.ndarray, labels: np.ndarray) -> np.ndarray:
    """Flags at the threshold that val stages which didn't slip set for this method."""
    return scores >= flag_threshold(scores[labels == 0], CEILING)


def describe(name: str, flags: np.ndarray, labels: np.ndarray) -> str:
    """Recall with its interval, and the false alarm rate, for one method's flags."""
    caught = flags[labels == 1].astype(float)
    low, high = bootstrap_ci(caught, np.mean, N_RESAMPLES, LEVEL, seed=0)
    return (
        f"{name} recall {caught.mean():.1%} ({low:.1%} to {high:.1%}), "
        f"false alarms {flags[labels == 0].mean():.1%}"
    )


def main() -> None:
    """Scores val with the dashboard once, then compares it with each training seed."""
    val = load_split("val", CONFIG)
    labels = val.labels

    calibration = []
    for seed in CALIBRATION_SEEDS:
        run = simulate(seed, CONFIG)
        for last_day in range(WINDOW_DAYS - 1, CONFIG.n_days, CALIBRATION_STRIDE_DAYS):
            calibration.append(window_ending(run, last_day, CONFIG))
    dashboard = fit_dashboard(np.stack(calibration), DASHBOARD_KIND, CEILING)
    dashboard_flags = flags_at_ceiling(dashboard_scores(dashboard, val.windows), labels)

    print(f"val: {len(labels)} stages, {int(labels.sum())} slipped | ceiling {CEILING:.0%}")
    print(f"  {describe('dashboard', dashboard_flags, labels)}")

    passed = []
    for seed in TRAINING_SEEDS:
        saved = np.load(latest_val_scores(seed))
        if not np.array_equal(saved["seeds"], val.seeds):
            raise ValueError(f"seed {seed}'s val scores are for different stages than the val split")
        transformer_flags = flags_at_ceiling(saved["scores"], labels)
        low, high = paired_recall_difference_ci(
            transformer_flags, dashboard_flags, labels, N_RESAMPLES, LEVEL, seed=0
        )
        difference = transformer_flags[labels == 1].mean() - dashboard_flags[labels == 1].mean()
        passed.append(low > 0)
        print(f"seed {seed}: {describe('transformer', transformer_flags, labels)}")
        print(
            f"  recall difference {difference:+.1%}, paired interval {low:+.1%} to {high:+.1%}, "
            f"{'passes' if low > 0 else 'does not pass'}"
        )

    print(f"Gate 1: {'passes' if all(passed) else 'does not pass'} ({sum(passed)} of {len(passed)} seeds)")


if __name__ == "__main__":
    main()
