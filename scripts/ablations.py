"""Runs the D8 ablations on val: fewer slips to learn from, shuffled day order, and one system scrambled at a time.

Each ablation trains all 3 seeds with the baseline settings and reports recall at the 5% false alarm ceiling on val,
as the mean and range over seeds, next to the baseline's own recall from its saved val scores. Every run is saved
under runs/ as ablation-<name>, so Gate 1, calibration and attribution keep reading the baseline runs.

Run from the repo root: python -m scripts.ablations [labels] [shuffle] [systems]
With no arguments it runs all three groups, 21 trainings in all.
"""
import sys
import time
from collections.abc import Callable

import numpy as np
import torch

from contracts.config import load
from evaluation.harness import flag_threshold
from evaluation.runs import latest_run, save_run
from generator.config import GeneratorConfig
from generator.loader import Stages, config_fingerprint, load_split, normalize
from model.ablations import keep_slips, scramble_system, shuffle_days
from model.train import train_model

CONFIG = GeneratorConfig()
CEILING = load()["evaluation"]["false_alarm_ceiling"]
TRAINING_SEEDS = load()["decisions"]["training_seeds"]
CHANNEL_SYSTEMS = [load()["channels"]["systems"][name] for name in load()["channels"]["model"]]
SLIP_COUNTS = [10, 30, 100]
VAL_SEED_OFFSET = 1000

Transform = Callable[[Stages, Stages, int], tuple[Stages, Stages]]


def recall_at_ceiling(scores: np.ndarray, labels: np.ndarray) -> float:
    """The share of slips flagged at the threshold that val stages which didn't slip set."""
    flags = scores >= flag_threshold(scores[labels == 0], CEILING)
    return float(flags[labels == 1].mean())


def ablations(groups: list[str]) -> dict[str, Transform]:
    """Each ablation's name and how it changes train and val for one training seed.

    Val is only changed when the ablation removes information the model would otherwise read, and it gets its own
    random stream so train and val are never transformed the same way by accident.
    """
    chosen: dict[str, Transform] = {}
    if "labels" in groups:
        for n in SLIP_COUNTS:
            chosen[f"slips{n}"] = lambda train, val, seed, n=n: (keep_slips(train, n, seed), val)
    if "shuffle" in groups:
        chosen["shuffled"] = lambda train, val, seed: (
            shuffle_days(train, seed),
            shuffle_days(val, seed + VAL_SEED_OFFSET),
        )
    if "systems" in groups:
        for system in dict.fromkeys(CHANNEL_SYSTEMS):
            chosen[f"no-{system}"] = lambda train, val, seed, system=system: (
                scramble_system(train, CHANNEL_SYSTEMS, system, seed),
                scramble_system(val, CHANNEL_SYSTEMS, system, seed + VAL_SEED_OFFSET),
            )
    return chosen


def summary(recalls: list[float]) -> str:
    """Mean recall over seeds, with the lowest and highest seed."""
    return f"{np.mean(recalls):.1%} (range {min(recalls):.1%} to {max(recalls):.1%})"


def main(groups: list[str]) -> None:
    """Trains every chosen ablation on all 3 seeds and prints a table against the baseline."""
    train, val = load_split("train", CONFIG), load_split("val", CONFIG)
    baseline = []
    for seed in TRAINING_SEEDS:
        saved = np.load(latest_run(seed) / "val_scores.npz")
        baseline.append(recall_at_ceiling(saved["scores"], val.labels))
    print(f"baseline, all {int(train.labels.sum())} slips: {summary(baseline)}")

    results = {}
    for name, transform in ablations(groups).items():
        recalls = []
        for seed in TRAINING_SEEDS:
            started = time.time()
            ablated_train, ablated_val = transform(train, val, seed)
            result = train_model(ablated_train, ablated_val, seed)
            with torch.no_grad():
                windows = torch.from_numpy(normalize(ablated_val.windows, result.mean, result.sd))
                scores = result.model(windows).numpy()
            recall = recall_at_ceiling(scores, ablated_val.labels)
            recalls.append(recall)
            save_run(
                f"ablation-{name}",
                seed,
                {
                    "recall_at_ceiling": recall,
                    "best_epoch": result.best_epoch,
                    "val_loss": result.val_loss,
                    "pos_weight": result.pos_weight,
                    "train_slips": int(ablated_train.labels.sum()),
                    "data_fingerprint": config_fingerprint(CONFIG),
                    "settings": result.settings,
                },
            )
            print(
                f"  {name} seed {seed}: recall {recall:.1%}, best epoch {result.best_epoch}, "
                f"pos_weight {result.pos_weight:.1f} ({time.time() - started:.0f}s)"
            )
        results[name] = recalls
        print(f"{name}: {summary(recalls)}")

    print(f"\nrecall at the {CEILING:.0%} ceiling on val, over seeds {TRAINING_SEEDS}")
    print(f"  {'baseline':<14} {summary(baseline)}")
    for name, recalls in results.items():
        change = np.mean(recalls) - np.mean(baseline)
        print(f"  {name:<14} {summary(recalls)}, {change:+.1%} against the baseline")


if __name__ == "__main__":
    main(sys.argv[1:] or ["labels", "shuffle", "systems"])
