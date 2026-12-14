"""D5 tests for the training loop, on small made up data so they run in seconds."""
import numpy as np
import pytest
import torch
import torch.nn as nn

from generator.dataset import CHANNELS, WINDOW_DAYS
from generator.loader import Stages, fit_normalizer, normalize
from model.train import BATCH_SIZE, LEARNING_RATE, constant_loss, mean_loss, slip_pos_weight, train_model


def learnable_stages(n: int, seed: int) -> Stages:
    """Random windows where a stage slips when channel 0 runs high over its last 20 days, so there's a real signal."""
    rng = np.random.default_rng(seed)
    windows = rng.normal(size=(n, WINDOW_DAYS, len(CHANNELS))).astype(np.float32)
    labels = (windows[:, -20:, 0].mean(axis=1) > 0.2).astype(np.float32)
    return Stages(np.arange(n), windows, labels, np.zeros(n, dtype=bool))


def test_pos_weight_is_the_ratio_of_stages_that_did_not_slip_to_stages_that_did() -> None:
    assert slip_pos_weight(np.array([1, 0, 0, 0], dtype=np.float32)) == 3.0


def test_constant_loss_is_the_best_any_single_guess_can_do() -> None:
    labels = np.array([1] * 10 + [0] * 90, dtype=np.float32)
    weight = slip_pos_weight(labels)
    best = constant_loss(labels, 0.1, weight)
    loss_fn = nn.BCEWithLogitsLoss(pos_weight=torch.tensor(weight))
    for logit in np.linspace(-3, 3, 61):
        guess = loss_fn(torch.full((100,), float(logit)), torch.from_numpy(labels))
        assert best <= float(guess) + 1e-6


def test_training_beats_the_constant_guess_on_held_out_stages() -> None:
    result = train_model(learnable_stages(400, seed=0), learnable_stages(200, seed=1), seed=0, epochs=8)
    assert result.val_loss < result.constant_val_loss


def test_the_normalizer_comes_from_train_only() -> None:
    train = learnable_stages(200, seed=0)
    result = train_model(train, learnable_stages(100, seed=1), seed=0, epochs=1)
    mean, sd = fit_normalizer(train.windows)
    np.testing.assert_array_equal(result.mean, mean)
    np.testing.assert_array_equal(result.sd, sd)


def test_the_returned_model_is_the_best_epoch_and_training_stops_after_patience() -> None:
    train, val = learnable_stages(400, seed=0), learnable_stages(200, seed=1)
    result = train_model(train, val, seed=0, epochs=12, patience=2)
    val_losses = [val_loss for _, val_loss in result.history]
    assert result.best_epoch == int(np.argmin(val_losses)) + 1
    assert result.val_loss == min(val_losses)
    assert len(result.history) == min(12, result.best_epoch + 2)
    windows = torch.from_numpy(normalize(val.windows, result.mean, result.sd))
    loss_fn = nn.BCEWithLogitsLoss(pos_weight=torch.tensor(result.pos_weight))
    returned = mean_loss(result.model, windows, torch.from_numpy(val.labels), loss_fn)
    assert returned == pytest.approx(result.val_loss)


def test_the_same_seed_trains_the_same_model() -> None:
    first = train_model(learnable_stages(200, seed=0), learnable_stages(100, seed=1), seed=0, epochs=2)
    second = train_model(learnable_stages(200, seed=0), learnable_stages(100, seed=1), seed=0, epochs=2)
    assert first.history == second.history
    for name, weights in first.model.state_dict().items():
        assert torch.equal(weights, second.model.state_dict()[name])


def test_training_records_its_settings() -> None:
    result = train_model(
        learnable_stages(200, seed=0), learnable_stages(100, seed=1), seed=0, epochs=1, patience=3, dropout=0.1
    )
    assert result.settings == {
        "epochs": 1,
        "batch_size": BATCH_SIZE,
        "learning_rate": LEARNING_RATE,
        "patience": 3,
        "dropout": 0.1,
        "weight_decay": 0.0,
    }
