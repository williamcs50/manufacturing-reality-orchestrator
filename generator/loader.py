"""Turns a split's seeds into model inputs and labels, cached on disk so each split is simulated once."""
import hashlib
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from generator.config import EcoChurnDisturbance, GeneratorConfig, SupplierCapacityDisturbance
from generator.dataset import (
    WINDOW_DAYS,
    pick_stage,
    plan_disturbance,
    plan_supplier_disturbance,
    prediction_day,
    stage_labels,
    stage_window,
    window_ending,
)
from generator.simulate import DISTURBED_STREAM, random_stream, simulate
from generator.splits import split_seeds

CACHE_DIR = Path(__file__).resolve().parent.parent / "runs" / "data"
DISTURBED_SHARE = 0.5
DISTURBANCES = ("eco_churn", "supplier")
HISTORY_DAYS = 2 * WINDOW_DAYS - 1
FINGERPRINT_LENGTH = 10


@dataclass(frozen=True)
class Stages:
    """One split's stages, one row per seed.

    windows are (n, WINDOW_DAYS, channels), labels are (n,) as 0 or 1, and disturbed says which seeds were disturbed.
    """

    seeds: np.ndarray
    windows: np.ndarray
    labels: np.ndarray
    disturbed: np.ndarray


def is_disturbed(seed: int) -> bool:
    """Whether this seed gets a disturbance, decided from the seed alone. It's the same seeds in both copies.

    It draws from its own random stream, so the simulation's streams and the onset's stream stay untouched.
    """
    return bool(random_stream(seed, DISTURBED_STREAM).random() < DISTURBED_SHARE)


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
    return hashlib.sha1(repr(config).encode()).hexdigest()[:FINGERPRINT_LENGTH]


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


def build_histories(seeds: range, config: GeneratorConfig, disturbance: str = "eco_churn") -> np.ndarray:
    """Each stage's last HISTORY_DAYS days, shaped (stages, HISTORY_DAYS, channels), ending on its prediction day.

    Sliding the model's WINDOW_DAYS window across one gives WINDOW_DAYS windows, so a method scored on each can be
    checked for the first day it would have flagged, over the same days the dashboard watches.
    """
    histories = []
    for seed in seeds:
        run = simulate(seed, config, disturbance=plan_for(seed, config, disturbance))
        histories.append(window_ending(run, prediction_day(pick_stage(run, config)), config, HISTORY_DAYS))
    return np.stack(histories).astype(np.float32)


def load_histories(name: str, config: GeneratorConfig, disturbance: str = "eco_churn") -> np.ndarray:
    """A split's histories, built once and then read from runs/data, in the same order as the split's stages."""
    require_copy_exists(name, disturbance)
    seeds = split_seeds(name)
    path = CACHE_DIR / f"{cache_name(name, disturbance)}-history-{config_fingerprint(config)}.npz"
    if path.exists():
        saved = np.load(path)
        if not np.array_equal(saved["seeds"], np.array(seeds)):
            raise ValueError(f"the cached {name} histories cover different seeds than the {name} split")
        return saved["histories"]
    histories = build_histories(seeds, config, disturbance)
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    np.savez(path, seeds=np.array(seeds), histories=histories)
    return histories


def sliding_windows(histories: np.ndarray, window_days: int) -> np.ndarray:
    """Every window_days window in each history, oldest first, shaped (stages, windows, window_days, channels).

    It's a view into histories, not a copy, so it costs no extra memory until it gets normalized.
    """
    return np.lib.stride_tricks.sliding_window_view(histories, window_days, axis=1).transpose(0, 1, 3, 2)


def build_slip_sizes(seeds: range, config: GeneratorConfig, disturbance: str = "eco_churn") -> np.ndarray:
    """Each stage's slip size in working days, from stage_labels. Negative means it finished early."""
    sizes = []
    for seed in seeds:
        planned = plan_for(seed, config, disturbance)
        run = simulate(seed, config, disturbance=planned)
        sizes.append(stage_labels(run, pick_stage(run, config), config, planned)["slip_size"])
    return np.array(sizes, dtype=int)


def load_slip_sizes(name: str, config: GeneratorConfig, disturbance: str = "eco_churn") -> np.ndarray:
    """A split's slip sizes, built once and then read from runs/data, in the same order as the split's stages."""
    require_copy_exists(name, disturbance)
    seeds = split_seeds(name)
    path = CACHE_DIR / f"{cache_name(name, disturbance)}-slip-sizes-{config_fingerprint(config)}.npz"
    if path.exists():
        saved = np.load(path)
        if not np.array_equal(saved["seeds"], np.array(seeds)):
            raise ValueError(f"the cached {name} slip sizes cover different seeds than the {name} split")
        return saved["slip_sizes"]
    sizes = build_slip_sizes(seeds, config, disturbance)
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    np.savez(path, seeds=np.array(seeds), slip_sizes=sizes)
    return sizes
