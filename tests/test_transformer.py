"""D5 tests for the transformer, written before model/transformer.py exists.

The interface these tests expect from model/transformer.py:
- SlipTransformer(n_channels=6, window_days=60, d_model=64, n_heads=4, n_blocks=2) is an nn.Module
- forward(windows) takes (batch, 60, 6) and returns one logit per stage, shape (batch,)
- a wrong channel count raises ValueError with "6 channels" in the message
"""
import pytest
import torch
import torch.nn as nn

from generator.dataset import CHANNELS, WINDOW_DAYS
from model.transformer import SlipTransformer

BATCH = 4
N_CHANNELS = len(CHANNELS)


def make_model() -> SlipTransformer:
    """A seeded model in eval mode, so every test starts from the same weights."""
    torch.manual_seed(0)
    return SlipTransformer().eval()


def random_windows(batch: int = BATCH) -> torch.Tensor:
    """Seeded random windows of shape (batch, WINDOW_DAYS, N_CHANNELS), standing in for normalized stages."""
    torch.manual_seed(1)
    return torch.randn(batch, WINDOW_DAYS, N_CHANNELS)


def test_one_logit_per_stage() -> None:
    assert make_model()(random_windows()).shape == (BATCH,)


def test_shuffling_the_days_changes_the_output() -> None:
    model = make_model()
    windows = random_windows()
    order = torch.randperm(WINDOW_DAYS, generator=torch.Generator().manual_seed(2))
    with torch.no_grad():
        assert not torch.allclose(model(windows), model(windows[:, order]), atol=1e-4)


def test_a_stage_gets_the_same_output_alone_or_in_a_batch() -> None:
    model = make_model()
    windows = random_windows()
    with torch.no_grad():
        torch.testing.assert_close(model(windows)[:1], model(windows[:1]), atol=1e-5, rtol=1e-5)


def test_every_parameter_gets_a_gradient() -> None:
    model = make_model().train()
    model(random_windows()).sum().backward()
    for name, parameter in model.named_parameters():
        assert parameter.grad is not None and parameter.grad.abs().sum() > 0, name


def test_a_wrong_channel_count_raises() -> None:
    with pytest.raises(ValueError, match=f"{N_CHANNELS} channels"):
        make_model()(torch.randn(BATCH, WINDOW_DAYS, N_CHANNELS - 1))


def test_overfits_32_samples() -> None:
    model = make_model().train()
    torch.manual_seed(3)
    windows = torch.randn(32, WINDOW_DAYS, N_CHANNELS)
    labels = (torch.rand(32) < 0.5).float()
    optimizer = torch.optim.Adam(model.parameters(), lr=1e-3)
    loss_fn = nn.BCEWithLogitsLoss()
    for _ in range(300):
        optimizer.zero_grad()
        loss = loss_fn(model(windows), labels)
        loss.backward()
        optimizer.step()
    assert loss.item() < 0.05


def test_dropout_is_random_in_training_and_off_in_eval() -> None:
    torch.manual_seed(0)
    model = SlipTransformer(dropout=0.5)
    windows = random_windows()
    model.train()
    assert not torch.equal(model(windows), model(windows))
    model.eval()
    with torch.no_grad():
        assert torch.equal(model(windows), model(windows))
