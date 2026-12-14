"""D7 tests for integrated gradients and adding attributions up by system, written before model/attribution.py exists.

The interface these tests expect from model/attribution.py:
- integrated_gradients(model, windows, baseline, steps=50) takes (batch, 60, 6) windows and a baseline of the same
  shape, and returns one attribution per day and channel, the same shape. It uses the midpoint of each step,
  alpha = (k + 0.5) / steps, which is Captum's "riemann_middle". A baseline of a different shape, or steps under 1,
  raises ValueError
- system_shares(attributions, channel_systems) adds the absolute attributions up by system over every day, and
  returns each system's share of the stage's total as an array of shape (batch,). The shares add up to 1 per stage
"""
import numpy as np
import pytest
import torch
import torch.nn as nn
from captum.attr import IntegratedGradients

from contracts.config import load
from generator.dataset import CHANNELS, WINDOW_DAYS
from model.attribution import integrated_gradients, system_shares
from model.transformer import SlipTransformer

BATCH = 4
N_CHANNELS = len(CHANNELS)
CHANNEL_SYSTEMS = [load()["channels"]["systems"][name] for name in load()["channels"]["model"]]


class LinearScore(nn.Module):
    """A weighted sum of every day and channel. Its integrated gradients are exactly (x minus baseline) times w."""

    def __init__(self, weights: torch.Tensor) -> None:
        """Keeps the weights, shaped like one window."""
        super().__init__()
        self.weights = weights

    def forward(self, windows: torch.Tensor) -> torch.Tensor:
        """(batch, days, channels) in, (batch,) out."""
        return (windows * self.weights).sum(dim=(1, 2))


def make_model() -> SlipTransformer:
    """A seeded transformer in eval mode."""
    torch.manual_seed(0)
    return SlipTransformer().eval()


def random_windows(batch: int = BATCH) -> torch.Tensor:
    """Seeded random windows standing in for normalized stages."""
    torch.manual_seed(1)
    return torch.randn(batch, WINDOW_DAYS, N_CHANNELS)


def test_a_linear_model_gets_its_exact_attributions() -> None:
    torch.manual_seed(2)
    weights = torch.randn(WINDOW_DAYS, N_CHANNELS)
    windows = random_windows()
    baseline = torch.full_like(windows, 0.5)
    attributions = integrated_gradients(LinearScore(weights), windows, baseline, steps=3)
    torch.testing.assert_close(attributions, (windows - baseline) * weights)


def test_a_window_equal_to_the_baseline_gets_no_attribution() -> None:
    windows = random_windows()
    attributions = integrated_gradients(make_model(), windows, windows.clone())
    assert torch.count_nonzero(attributions) == 0


def test_attributions_have_the_shape_of_the_windows() -> None:
    windows = random_windows()
    assert integrated_gradients(make_model(), windows, torch.zeros_like(windows)).shape == windows.shape


def test_attributions_add_up_to_the_change_in_the_logit() -> None:
    model = make_model()
    windows = random_windows()
    baseline = torch.zeros_like(windows)
    attributions = integrated_gradients(model, windows, baseline, steps=300)
    with torch.no_grad():
        change = model(windows) - model(baseline)
    torch.testing.assert_close(attributions.sum(dim=(1, 2)), change, atol=1e-2, rtol=0.0)


def test_matches_captum_to_1e_4() -> None:
    model = make_model()
    windows = random_windows()
    baseline = torch.zeros_like(windows)
    mine = integrated_gradients(model, windows, baseline, steps=50)
    captum = IntegratedGradients(model).attribute(windows, baselines=baseline, n_steps=50, method="riemann_middle")
    torch.testing.assert_close(mine, captum.detach(), atol=1e-4, rtol=0.0)


def test_a_baseline_of_the_wrong_shape_is_refused() -> None:
    windows = random_windows()
    with pytest.raises(ValueError, match="baseline"):
        integrated_gradients(make_model(), windows, torch.zeros(WINDOW_DAYS, N_CHANNELS))


def test_fewer_than_one_step_is_refused() -> None:
    windows = random_windows()
    with pytest.raises(ValueError, match="steps"):
        integrated_gradients(make_model(), windows, torch.zeros_like(windows), steps=0)


def test_system_shares_add_absolute_attributions_by_system() -> None:
    attributions = np.zeros((1, WINDOW_DAYS, N_CHANNELS))
    attributions[0, 0, 0] = 1.0
    attributions[0, 5, 1] = -1.0
    attributions[0, 10, 2] = 3.0
    attributions[0, 20, 5] = -3.0
    shares = system_shares(attributions, CHANNEL_SYSTEMS)
    assert shares["D365"].tolist() == pytest.approx([0.25])
    assert shares["Opcenter"].tolist() == pytest.approx([0.375])
    assert shares["Teamcenter"].tolist() == pytest.approx([0.375])


def test_system_shares_add_up_to_one_for_every_stage() -> None:
    attributions = np.random.default_rng(3).normal(size=(BATCH, WINDOW_DAYS, N_CHANNELS))
    shares = system_shares(attributions, CHANNEL_SYSTEMS)
    assert set(shares) == {"D365", "Opcenter", "Teamcenter"}
    assert sum(shares.values()).tolist() == pytest.approx([1.0] * BATCH)
