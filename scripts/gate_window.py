"""Picks the corroboration gate's window on val, by the rule written down before looking.

For each training seed it takes the transformer's flags at the 5% false alarm ceiling and applies the gate with each
candidate window. For each window it reports the hit rate (the share of passed flags that actually slipped), the
share of caught slips the gate keeps, and the share of flags it passes. The window picked has the best hit rate
averaged over seeds, among windows that keep at least half the caught slips on every seed. The choice gets saved to
runs/gate-window.json for cost alignment and the test run to read.

Run from the repo root, after scripts.train_transformer has trained seeds 0, 1 and 2: python -m scripts.gate_window
The first run simulates val again to build its context, which takes a few minutes.
"""
import json

import numpy as np

from contracts.config import load
from evaluation.harness import flag_threshold
from evaluation.runs import RUNS_DIR, latest_run
from gate.corroboration import gate_passes
from generator.config import GeneratorConfig
from generator.context import load_context
from generator.dataset import WINDOW_DAYS
from generator.loader import load_split

CONFIG = GeneratorConfig()
CEILING = load()["evaluation"]["false_alarm_ceiling"]
TRAINING_SEEDS = load()["decisions"]["training_seeds"]
CANDIDATE_WINDOWS = [5, 10, 20, 30, WINDOW_DAYS]
MIN_KEPT = 0.5


def describe(flags: np.ndarray, labels: np.ndarray, caught: np.ndarray) -> tuple[float, float, float]:
    """The hit rate of these flags, the share of caught slips they keep, and how many flags there are."""
    hit_rate = float(labels[flags].mean())
    kept = float(flags[caught].mean())
    return hit_rate, kept, float(flags.sum())


def main() -> None:
    """Scores every candidate window on every seed and picks one by the preregistered rule."""
    val = load_split("val", CONFIG)
    context = load_context("val", CONFIG)
    if not np.array_equal(context.seeds, val.seeds):
        raise ValueError("the val context and the val split cover different stages")
    labels = val.labels.astype(bool)

    hit_rates = {window: [] for window in CANDIDATE_WINDOWS}
    kept = {window: [] for window in CANDIDATE_WINDOWS}
    for seed in TRAINING_SEEDS:
        scores = np.load(latest_run(seed) / "val_scores.npz")["scores"]
        flagged = scores >= flag_threshold(scores[~labels], CEILING)
        caught = flagged & labels
        hit_rate, _, n_flags = describe(flagged, labels, caught)
        print(
            f"seed {seed}: {int(n_flags)} flags, {int(caught.sum())} caught slips, "
            f"hit rate without the gate {hit_rate:.1%}"
        )
        for window in CANDIDATE_WINDOWS:
            passed = flagged & gate_passes(context.requalifications, window)
            hit, keep, n_passed = describe(passed, labels, caught)
            hit_rates[window].append(hit)
            kept[window].append(keep)
            print(
                f"  {window:>2} days: hit rate {hit:.1%}, keeps {keep:.1%} of caught slips, "
                f"passes {n_passed / n_flags:.1%} of flags"
            )

    allowed = [window for window in CANDIDATE_WINDOWS if min(kept[window]) >= MIN_KEPT]
    if not allowed:
        raise ValueError(f"no window keeps at least {MIN_KEPT:.0%} of caught slips on every seed")
    chosen = max(allowed, key=lambda window: np.mean(hit_rates[window]))

    print(f"\nwindows that keep at least {MIN_KEPT:.0%} of caught slips on every seed: {allowed}")
    for window in CANDIDATE_WINDOWS:
        print(
            f"  {window:>2} days: average hit rate {np.mean(hit_rates[window]):.1%}, "
            f"keeps {min(kept[window]):.1%} to {max(kept[window]):.1%}"
        )
    print(f"chosen window: {chosen} days")

    (RUNS_DIR / "gate-window.json").write_text(
        json.dumps(
            {
                "window_days": chosen,
                "rule": f"best average hit rate among windows keeping at least {MIN_KEPT:.0%} of caught slips",
                "average_hit_rate": {str(w): float(np.mean(hit_rates[w])) for w in CANDIDATE_WINDOWS},
                "lowest_share_kept": {str(w): float(min(kept[w])) for w in CANDIDATE_WINDOWS},
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
