"""Saves one folder per run under runs/, holding the contracts, the seed and the metrics."""
import json
import time
from pathlib import Path
from typing import Any

import numpy as np

import torch

from contracts.config import load
from model.transformer import SlipTransformer

RUNS_DIR = Path(__file__).resolve().parent.parent / "runs"


def latest_run(seed: int) -> Path:
    """The folder of the most recent training run of this seed."""
    runs = sorted(RUNS_DIR.glob(f"*-transformer-s{seed}"))
    if not runs:
        raise FileNotFoundError(f"no training run for seed {seed}. Run python -m scripts.train_transformer {seed}")
    return runs[-1]


def load_trained_model(run_dir: Path) -> tuple[SlipTransformer, np.ndarray, np.ndarray]:
    """The saved model in eval mode, with the train mean and standard deviation it was normalized with."""
    saved = torch.load(run_dir / "model.pt", weights_only=False)
    model = SlipTransformer()
    model.load_state_dict(saved["state_dict"])
    return model.eval(), saved["mean"], saved["sd"]


def require_same_setup(setups: dict[int, dict], expected_fingerprint: str) -> None:
    """Raises unless every run was trained on the current data and all of them used the same settings.

    setups maps each training seed to what its run saved: its data_fingerprint and its settings. Gate 1 calls this
    so it never compares runs built on stale data, or mixes a tried fix on one seed with old runs on the others.
    """
    for seed, setup in setups.items():
        if setup.get("data_fingerprint") != expected_fingerprint:
            raise ValueError(
                f"seed {seed}'s run has data fingerprint {setup.get('data_fingerprint')}, but the current data's is "
                f"{expected_fingerprint}. Retrain it with python -m scripts.train_transformer"
            )
    first_seed, first = next(iter(setups.items()))
    for seed, setup in setups.items():
        if setup.get("settings") != first.get("settings"):
            raise ValueError(
                f"seed {seed} was trained with settings {setup.get('settings')}, but seed {first_seed} used "
                f"{first.get('settings')}. Retrain every seed with the same settings"
            )


def save_run(name: str, seed: int, metrics: dict[str, Any]) -> Path:
    """Writes run.json into a new timestamped folder and returns that folder."""
    run_dir = RUNS_DIR / f"{time.strftime('%Y%m%d-%H%M%S')}-{name}-s{seed}"
    run_dir.mkdir(parents=True)
    record = {"name": name, "seed": seed, "contracts": load(), "metrics": metrics}
    (run_dir / "run.json").write_text(json.dumps(record, indent=2))
    return run_dir
