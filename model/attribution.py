"""Integrated gradients for the slip transformer, and adding attributions up by system."""
import numpy as np
import torch
import torch.nn as nn

INTEGRATED_GRADIENT_STEPS = 50


def integrated_gradients(
    model: nn.Module, windows: torch.Tensor, baseline: torch.Tensor, steps: int = INTEGRATED_GRADIENT_STEPS
) -> torch.Tensor:
    """How much each day and channel moved the logit away from the baseline's, averaged over a straight path."""
    if baseline.shape != windows.shape:
        raise ValueError(f"baseline {tuple(baseline.shape)} and windows {tuple(windows.shape)} differ in shape")

    if steps < 1:
        raise ValueError(f"steps must be at least 1, got {steps}")

    total = torch.zeros_like(windows)

    for k in range(steps):
        alpha = (k + 0.5) / steps
        point = (baseline + alpha * (windows - baseline)).detach().requires_grad_(True)
        grad, = torch.autograd.grad(model(point).sum(), point)
        total += grad

    return (windows - baseline) * total / steps


def system_shares(attributions: np.ndarray, channel_systems: list[str]) -> dict[str, np.ndarray]:
    """Each system's share of a stage's total absolute attribution, one value per stage."""
    per_channel = np.abs(np.asarray(attributions)).sum(axis=1)
    total = per_channel.sum(axis=1)

    shares = {}
    for system in dict.fromkeys(channel_systems):
        columns = [i for i, name in enumerate(channel_systems) if name == system]
        shares[system] = per_channel[:, columns].sum(axis=1) / total

    return shares
