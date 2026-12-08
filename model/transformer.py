"""The slip transformer: embeds each day, prepends a CLS token, adds learned positions and runs attention blocks."""
import torch
import torch.nn as nn


class SlipTransformer(nn.Module):
    """Reads one stage's (60, 6) window and returns one logit for whether it slips."""

    def __init__(
        self, n_channels: int = 6, window_days: int = 60, d_model: int = 64, n_heads: int = 4, n_blocks: int = 2
    ) -> None:
        super().__init__()

    def forward(self, windows: torch.Tensor) -> torch.Tensor:
        """(batch, 60, 6) in, one logit per stage out, shape (batch,)."""
        raise NotImplementedError