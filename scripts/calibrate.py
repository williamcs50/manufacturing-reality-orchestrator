"""Fits a temperature for each training seed on the calibrate split and measures calibration on val.

For each seed it scores the calibrate split with that seed's newest model, removes the shift pos_weight put on the
logits, and fits T by grid search. Then it prints expected calibration error on val before calibrating (plain
sigmoid of the logits) and after, both with 95% bootstrap intervals, a reliability table of the calibrated val
probabilities, and a check that recall at the 5% false alarm ceiling didn't move. T is saved next to each run as
calibration.json. The first run simulates and caches the calibrate split, which takes a few minutes.

Run from the repo root, after scripts.train_transformer has trained seeds 0, 1 and 2: python -m scripts.calibrate
"""
import json
from pathlib import Path

import numpy as np
import torch

from contracts.config import load
from evaluation.harness import bootstrap_ci, flag_threshold
from evaluation.runs import RUNS_DIR, require_same_setup
from generator.config import GeneratorConfig
from generator.loader import Stages, config_fingerprint, load_split, normalize
from model.calibration import calibrated_probabilities, expected_calibration_error, fit_temperature
from model.transformer import SlipTransformer

CONFIG = GeneratorConfig()
CEILING = load()["evaluation"]["false_alarm_ceiling"]
LEVEL = load()["evaluation"]["bootstrap_ci"]
TRAINING_SEEDS = load()["decisions"]["training_seeds"]
N_RESAMPLES = 2000
N_BINS = 10


def latest_run(seed: int) -> Path:
    """The folder of the most recent training run of this seed."""
    runs = sorted(RUNS_DIR.glob(f"*-transformer-s{seed}"))
    if not runs:
        raise FileNotFoundError(f"no training run for seed {seed}. Run python -m scripts.train_transformer {seed}")
    return runs[-1]


def score(run_dir: Path, stages: Stages) -> np.ndarray:
    """The saved model's logits for every stage, using the normalizer it was trained with."""
    saved = torch.load(run_dir / "model.pt", weights_only=False)
    model = SlipTransformer()
    model.load_state_dict(saved["state_dict"])
    model.eval()
    with torch.no_grad():
        return model(torch.from_numpy(normalize(stages.windows, saved["mean"], saved["sd"]))).numpy()


def calibration_error_with_interval(probabilities: np.ndarray, labels: np.ndarray) -> str:
    """Expected calibration error with a bootstrap interval from resampling stages."""
    error = expected_calibration_error(probabilities, labels, N_BINS)
    low, high = bootstrap_ci(
        np.arange(len(labels)),
        lambda rows: expected_calibration_error(probabilities[rows], labels[rows], N_BINS),
        N_RESAMPLES,
        LEVEL,
        seed=0,
    )
    return f"{error:.3f} ({low:.3f} to {high:.3f})"


def recall_at_ceiling(scores: np.ndarray, labels: np.ndarray) -> float:
    """The share of slips flagged at the threshold that stages which didn't slip set."""
    flags = scores >= flag_threshold(scores[labels == 0], CEILING)
    return float(flags[labels == 1].mean())


def reliability_rows(probabilities: np.ndarray, labels: np.ndarray) -> list[str]:
    """One line per non empty bin: its range, how many stages, the average prediction and the actual slip rate."""
    bins = np.minimum((probabilities * N_BINS).astype(int), N_BINS - 1)
    rows = []
    for k in range(N_BINS):
        in_bin = bins == k
        if in_bin.any():
            rows.append(
                f"    {k / N_BINS:.1f} to {(k + 1) / N_BINS:.1f}: {int(in_bin.sum()):4d} stages, "
                f"predicted {probabilities[in_bin].mean():.1%}, slipped {labels[in_bin].mean():.1%}"
            )
    return rows


def main() -> None:
    """Fits T per seed on calibrate, reports calibration on val, and saves T with each run."""
    calibrate, val = load_split("calibrate", CONFIG), load_split("val", CONFIG)
    print(
        f"calibrate: {len(calibrate.labels)} stages, {calibrate.labels.mean():.1%} slipped | "
        f"val: {len(val.labels)} stages, {val.labels.mean():.1%} slipped"
    )

    run_dirs = {seed: latest_run(seed) for seed in TRAINING_SEEDS}
    setups = {seed: json.loads((run_dir / "run.json").read_text())["metrics"] for seed, run_dir in run_dirs.items()}
    require_same_setup(setups, config_fingerprint(CONFIG))

    for seed in TRAINING_SEEDS:
        run_dir = run_dirs[seed]
        pos_weight = setups[seed]["pos_weight"]
        val_logits = score(run_dir, val)
        saved = np.load(run_dir / "val_scores.npz")
        if not np.allclose(val_logits, saved["scores"], atol=1e-5):
            raise ValueError(f"seed {seed}'s reloaded model doesn't reproduce its saved val scores")

        shifted_calibrate = score(run_dir, calibrate) - np.log(pos_weight)
        temperature = fit_temperature(shifted_calibrate, calibrate.labels)

        before = 1.0 / (1.0 + np.exp(-val_logits.astype(np.float64)))
        shift_only = calibrated_probabilities(val_logits, pos_weight, 1.0)
        after = calibrated_probabilities(val_logits, pos_weight, temperature)

        print(f"seed {seed}: pos_weight {pos_weight:.2f}, T {temperature:.3f}")
        print(f"  val calibration error before {calibration_error_with_interval(before, val.labels)}")
        print(f"  shift removed, T of 1       {calibration_error_with_interval(shift_only, val.labels)}")
        print(f"  shift removed, fitted T     {calibration_error_with_interval(after, val.labels)}")
        print(f"  average prediction before {before.mean():.1%}, after {after.mean():.1%}, slipped {val.labels.mean():.1%}")
        print(f"  recall at ceiling before {recall_at_ceiling(val_logits, val.labels):.1%}, after {recall_at_ceiling(after, val.labels):.1%}")
        print("  reliability on val after calibrating:")
        print("\n".join(reliability_rows(after, val.labels)))

        (run_dir / "calibration.json").write_text(
            json.dumps(
                {
                    "temperature": temperature,
                    "pos_weight": pos_weight,
                    "val_calibration_error_before": expected_calibration_error(before, val.labels, N_BINS),
                    "val_calibration_error_after": expected_calibration_error(after, val.labels, N_BINS),
                },
                indent=2,
            )
        )
        print(f"  saved T to {run_dir / 'calibration.json'}")


if __name__ == "__main__":
    main()
