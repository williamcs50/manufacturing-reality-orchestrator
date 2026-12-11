"""Turns a split's seeds into model inputs and labels, cached on disk so each split is simulated once."""
import hashlib
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from generator.config import EcoChurnDisturbance, GeneratorConfig, SupplierCapacityDisturbance
from generator.dataset import pick_stage, plan_disturbance, plan_supplier_disturbance, stage_labels, stage_window
from generator.simulate import simulate
from generator.splits import split_seeds

CACHE_DIR = Path(__file__).resolve().parent.parent / "runs" / "data"
DISTURBED_SHARE = 0.5
DISTURBANCES = ("eco_churn", "supplier")


@dataclass(frozen=True)
class Stages:
    """One split's stages, one row per seed: windows (n, 60, 6), labels (n,) as 0 or 1, and which were disturbed."""

    seeds: np.ndarray
    windows: np.ndarray
    labels: np.ndarray
    disturbed: np.ndarray


def is_disturbed(seed: int) -> bool:
    """Whether this seed gets a disturbance, decided from the seed alone. It's the same seeds in both copies.

    It uses a seventh random stream, so the six streams the simulation uses and the onset's stream stay untouched.
    """
    return bool(np.random.default_rng(seed).spawn(7)[6].random() < DISTURBED_SHARE)


def plan_for(
    seed: int, config: GeneratorConfig, disturbance: str = "eco_churn"
) -> EcoChurnDisturbance | SupplierCapacityDisturbance | None:
    """The disturbance this seed gets in one copy of a split, or None if it's one of the nominal seeds.

    Both copies disturb the same seeds, so they share every nominal stage. The supplier copy needs the D9 flag.
    """
    if disturbance not in DISTURBANCES:
        raise ValueError(f"disturbance must be one of {DISTURBANCES}, got {disturbance!r}")
    if not is_disturbed(seed):
        return None
    if disturbance == "supplier":
        return plan_supplier_disturbance(seed, config)
    return plan_disturbance(seed, config)


def cache_name(name: str, disturbance: str = "eco_churn") -> str:
    """The start of a split's cached file names. The ECO churn copy keeps the split's own name."""
    return name if disturbance == "eco_churn" else f"{name}-{disturbance}"


def require_copy_exists(name: str, disturbance: str) -> None:
    """Raises unless this split has a copy with this disturbance. The supplier copy only exists for test."""
    if disturbance not in DISTURBANCES:
        raise ValueError(f"disturbance must be one of {DISTURBANCES}, got {disturbance!r}")
    if disturbance == "supplier" and name != "test":
        raise ValueError(f"the supplier capacity disturbance only has a test copy, not a {name} copy")


def build_stages(seeds: range, config: GeneratorConfig, disturbance: str = "eco_churn") -> Stages:
    """Simulates each seed, picks its stage, and cuts its window and slip label."""
    windows, labels, disturbed = [], [], []
    for seed in seeds:
        planned = plan_for(seed, config, disturbance)
        run = simulate(seed, config, disturbance=planned)
        stage = pick_stage(run, config)
        windows.append(stage_window(run, stage, config))
        labels.append(stage_labels(run, stage, config, planned)["slipped"])
        disturbed.append(planned is not None)
    return Stages(
        seeds=np.array(seeds),
        windows=np.stack(windows).astype(np.float32),
        labels=np.array(labels, dtype=np.float32),
        disturbed=np.array(disturbed),
    )


def config_fingerprint(config: GeneratorConfig) -> str:
    """A short fingerprint of the generator settings. It names the cached files and gets saved with each training
    run, so nothing gets compared against data built with different settings."""
    return hashlib.sha1(repr(config).encode()).hexdigest()[:10]


def load_split(name: str, config: GeneratorConfig, disturbance: str = "eco_churn") -> Stages:
    """A split's stages, built once and then read from runs/data.

    The file name includes a hash of the config, so changing the generator builds a fresh copy instead of
    reading a stale one. The test split refuses unless the D9 flag is set.
    """
    require_copy_exists(name, disturbance)
    seeds = split_seeds(name)
    path = CACHE_DIR / f"{cache_name(name, disturbance)}-{config_fingerprint(config)}.npz"
    if path.exists():
        saved = np.load(path)
        return Stages(saved["seeds"], saved["windows"], saved["labels"], saved["disturbed"])
    stages = build_stages(seeds, config, disturbance)
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    np.savez(path, seeds=stages.seeds, windows=stages.windows, labels=stages.labels, disturbed=stages.disturbed)
    return stages


def fit_normalizer(windows: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Each channel's mean and sample standard deviation over every day of every window. Fit on train only."""
    days = windows.reshape(-1, windows.shape[-1])
    return days.mean(axis=0), days.std(axis=0, ddof=1)


def normalize(windows: np.ndarray, mean: np.ndarray, sd: np.ndarray) -> np.ndarray:
    """Standardizes each channel with the given mean and standard deviation, which should come from train."""
    return ((windows - mean) / sd).astype(np.float32)
