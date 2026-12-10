"""The ablation transforms: fewer slips to learn from, shuffled day order, and one system's channels scrambled."""
import numpy as np

from generator.loader import Stages


def keep_slips(stages: Stages, n_slips: int, seed: int) -> Stages:
    """Every stage that didn't slip plus n_slips randomly chosen slipped stages, in their original order."""
    raise NotImplementedError


def shuffle_days(stages: Stages, seed: int) -> Stages:
    """Each window's 60 days in a random order of its own, with all 6 channels of a day kept together."""
    raise NotImplementedError


def scramble_system(stages: Stages, channel_systems: list[str], system: str, seed: int) -> Stages:
    """One system's channels swapped between stages at random, so they no longer go with the stage's label."""
    raise NotImplementedError
