"""The slip transformer: embeds each day, prepends a CLS token, adds learned positions and runs attention blocks."""
import torch
import torch.nn as nn

from contracts.config import load
from model.attention import MultiHeadAttention

CONTRACTS = load()
DROPOUT = 0.0
FEED_FORWARD_MULTIPLIER = 4
POSITION_INIT_SD = 0.02


class Block(nn.Module):
    """One pre-norm transformer block: attention with a residual, then a feed-forward layer with a residual."""

    def __init__(self, d_model: int, n_heads: int, dropout: float = DROPOUT) -> None:
        """Two layer norms, the attention, and a feed-forward layer FEED_FORWARD_MULTIPLIER times as wide as d_model."""
        super().__init__()
        self.norm1 = nn.LayerNorm(d_model)
        self.attention = MultiHeadAttention(d_model, n_heads)
        self.norm2 = nn.LayerNorm(d_model)
        self.dropout = nn.Dropout(dropout)
        self.feed_forward = nn.Sequential(
            nn.Linear(d_model, FEED_FORWARD_MULTIPLIER * d_model),
            nn.GELU(),
            nn.Linear(FEED_FORWARD_MULTIPLIER * d_model, d_model)
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        """(batch, seq, d_model) in and out. Each day mixes in what it attends to, then the feed forward layer."""
        y = self.norm1(x)
        x = x + self.dropout(self.attention(y, y, y)[0])
        x = x + self.dropout(self.feed_forward(self.norm2(x)))
        return x


class SlipTransformer(nn.Module):
    """Reads one stage's (window_days, n_channels) window and returns one logit for whether it slips."""

    def __init__(
        self,
        n_channels: int = len(CONTRACTS["channels"]["model"]),
        window_days: int = CONTRACTS["timing"]["input_window_days"],
        d_model: int = CONTRACTS["model"]["d_model"],
        n_heads: int = CONTRACTS["model"]["heads"],
        n_blocks: int = CONTRACTS["model"]["blocks"],
        dropout: float = DROPOUT,
    ) -> None:
        """Every size defaults to the contracts. Positions start small and random, one per day plus the CLS token."""
        super().__init__()
        self.n_channels = n_channels
        self.embed = nn.Linear(n_channels, d_model)
        self.cls = nn.Parameter(torch.zeros(1, 1, d_model))
        self.positions = nn.Parameter(torch.randn(1, window_days + 1, d_model) * POSITION_INIT_SD)
        self.blocks = nn.ModuleList([Block(d_model, n_heads, dropout) for _ in range(n_blocks)])
        self.norm = nn.LayerNorm(d_model)
        self.head = nn.Linear(d_model, 1)

    def forward(self, windows: torch.Tensor) -> torch.Tensor:
        """(batch, window_days, n_channels) in, one logit per stage out, shape (batch,)."""
        if windows.shape[-1] != self.n_channels:
            raise ValueError(f"expected {self.n_channels} channels in the last dimension, got {windows.shape[-1]}")

        x = self.embed(windows)
        cls = self.cls.expand(len(windows), -1, -1)
        x = torch.cat([cls, x], dim=1)
        x = x + self.positions

        for block in self.blocks:
            x = block(x)

        return self.head(self.norm(x[:, 0])).squeeze(-1)
