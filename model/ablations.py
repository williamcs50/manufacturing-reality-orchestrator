"""The ablation transforms: fewer slips to learn from, shuffled day order, and one system's channels scrambled."""
import numpy as np

from generator.loader import Stages


def keep_slips(stages: Stages, n_slips: int, seed: int) -> Stages:
    """Every stage that didn't slip plus n_slips randomly chosen slipped stages, in their original order."""
    slipped = np.flatnonzero(stages.labels == 1)
    if n_slips > len(slipped):
        raise ValueError(f"asked for {n_slips} slips, but there are only {len(slipped)}")

    picked = np.random.default_rng(seed).choice(slipped, size=n_slips, replace=False)
    rows = np.sort(np.concatenate([np.flatnonzero(stages.labels == 0), picked]))
    return Stages(stages.seeds[rows], stages.windows[rows], stages.labels[rows], stages.disturbed[rows])


def shuffle_days(stages: Stages, seed: int) -> Stages:
    """Each window's 60 days in a random order of its own, with all 6 channels of a day kept together."""
    rng = np.random.default_rng(seed)
    windows = np.stack([window[rng.permutation(len(window))] for window in stages.windows])
    return Stages(stages.seeds, windows, stages.labels, stages.disturbed)


def scramble_system(stages: Stages, channel_systems: list[str], system: str, seed: int) -> Stages:
    """One system's channels swapped between stages at random, so they no longer go with the stage's label."""
    columns = [i for i, name in enumerate(channel_systems) if name == system]
    if not columns:
        raise ValueError(f"no moddel channels come from {system}")

    donors = np.random.default_rng(seed).permutation(len(stages.windows))
    windows = stages.windows.copy()
    windows[:, :, columns] = stages.windows[donors][:, :, columns]
    return Stages(stages.seeds, windows, stages.labels, stages.disturbed)
