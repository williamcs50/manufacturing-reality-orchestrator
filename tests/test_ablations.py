"""D8 tests for the ablation transforms, written before model/ablations.py exists.

The interface these tests expect from model/ablations.py:
- keep_slips(stages, n_slips, seed) keeps every stage that didn't slip and n_slips randomly chosen slipped stages,
  in their original order. The same seed picks the same slips. Asking for more slips than there are raises ValueError
- shuffle_days(stages, seed) shuffles the 60 days of every window, each stage with its own order. All 6 channels of
  a day move together, so each window keeps exactly the same rows
- scramble_system(stages, channel_systems, system, seed) swaps one system's channels between stages at random, so
  they no longer go with the stage's label but keep their values and spread. The other channels don't change
Every transform leaves seeds, labels and the disturbed flag as they were.
"""
from collections.abc import Callable

import numpy as np
import pytest

from contracts.config import load
from generator.dataset import CHANNELS, WINDOW_DAYS
from generator.loader import Stages
from model.ablations import keep_slips, scramble_system, shuffle_days

CHANNEL_SYSTEMS = [load()["channels"]["systems"][name] for name in load()["channels"]["model"]]
N_STAGES = 40
N_CHANNELS = len(CHANNELS)


def fake_stages() -> Stages:
    """40 stages with random windows, 10 of them slipped, so every transform has something to work on."""
    rng = np.random.default_rng(0)
    labels = np.zeros(N_STAGES, dtype=np.float32)
    labels[rng.choice(N_STAGES, size=10, replace=False)] = 1.0
    return Stages(
        seeds=np.arange(100, 100 + N_STAGES),
        windows=rng.normal(size=(N_STAGES, WINDOW_DAYS, N_CHANNELS)).astype(np.float32),
        labels=labels,
        disturbed=rng.random(N_STAGES) < 0.5,
    )


def test_keep_slips_keeps_every_stage_that_did_not_slip_and_exactly_n_slips() -> None:
    stages = fake_stages()
    kept = keep_slips(stages, n_slips=3, seed=0)
    assert int(kept.labels.sum()) == 3
    assert int((kept.labels == 0).sum()) == int((stages.labels == 0).sum())
    assert set(kept.seeds) <= set(stages.seeds)
    assert (np.diff(kept.seeds) > 0).all()


def test_keep_slips_keeps_each_stage_whole() -> None:
    stages = fake_stages()
    kept = keep_slips(stages, n_slips=3, seed=0)
    rows = np.searchsorted(stages.seeds, kept.seeds)
    np.testing.assert_array_equal(kept.windows, stages.windows[rows])
    np.testing.assert_array_equal(kept.labels, stages.labels[rows])
    np.testing.assert_array_equal(kept.disturbed, stages.disturbed[rows])


def test_keep_slips_picks_the_same_slips_for_the_same_seed_and_different_ones_for_another() -> None:
    stages = fake_stages()
    np.testing.assert_array_equal(keep_slips(stages, 3, seed=0).seeds, keep_slips(stages, 3, seed=0).seeds)
    assert not np.array_equal(keep_slips(stages, 3, seed=0).seeds, keep_slips(stages, 3, seed=1).seeds)


def test_keep_slips_refuses_more_slips_than_there_are() -> None:
    with pytest.raises(ValueError, match="slips"):
        keep_slips(fake_stages(), n_slips=11, seed=0)


def day_order(before: np.ndarray, after: np.ndarray) -> list[int]:
    """For each day of the shuffled window, which day of the original window it came from."""
    return [int(np.flatnonzero((before == row).all(axis=1))[0]) for row in after]


def test_shuffle_days_keeps_each_window_s_rows_and_changes_their_order() -> None:
    stages = fake_stages()
    shuffled = shuffle_days(stages, seed=0)
    for before, after in zip(stages.windows, shuffled.windows):
        assert sorted(day_order(before, after)) == list(range(WINDOW_DAYS))
    assert not np.array_equal(shuffled.windows, stages.windows)


def test_shuffle_days_gives_each_stage_its_own_order() -> None:
    stages = fake_stages()
    shuffled = shuffle_days(stages, seed=0)
    first = day_order(stages.windows[0], shuffled.windows[0])
    second = day_order(stages.windows[1], shuffled.windows[1])
    assert first != second


def test_scramble_system_only_touches_that_system_s_channels() -> None:
    stages = fake_stages()
    scrambled = scramble_system(stages, CHANNEL_SYSTEMS, "Opcenter", seed=0)
    columns = [i for i, name in enumerate(CHANNEL_SYSTEMS) if name == "Opcenter"]
    others = [i for i in range(N_CHANNELS) if i not in columns]
    np.testing.assert_array_equal(scrambled.windows[:, :, others], stages.windows[:, :, others])
    assert not np.array_equal(scrambled.windows[:, :, columns], stages.windows[:, :, columns])


def test_scramble_system_moves_whole_stage_blocks_between_stages() -> None:
    stages = fake_stages()
    scrambled = scramble_system(stages, CHANNEL_SYSTEMS, "D365", seed=0)
    columns = [i for i, name in enumerate(CHANNEL_SYSTEMS) if name == "D365"]
    blocks_before = sorted(stages.windows[:, :, columns].reshape(N_STAGES, -1).tolist())
    blocks_after = sorted(scrambled.windows[:, :, columns].reshape(N_STAGES, -1).tolist())
    assert blocks_after == blocks_before


def test_scramble_system_refuses_an_unknown_system() -> None:
    with pytest.raises(ValueError, match="Epsilon3"):
        scramble_system(fake_stages(), CHANNEL_SYSTEMS, "Epsilon3", seed=0)


@pytest.mark.parametrize(
    "transform",
    [
        lambda s: shuffle_days(s, seed=0),
        lambda s: scramble_system(s, CHANNEL_SYSTEMS, "Teamcenter", seed=0),
    ],
)
def test_transforms_leave_seeds_labels_and_disturbed_alone(transform: Callable[[Stages], Stages]) -> None:
    stages = fake_stages()
    out = transform(stages)
    np.testing.assert_array_equal(out.seeds, stages.seeds)
    np.testing.assert_array_equal(out.labels, stages.labels)
    np.testing.assert_array_equal(out.disturbed, stages.disturbed)
