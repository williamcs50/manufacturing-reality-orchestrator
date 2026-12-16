"""Scaled dot product attention and multi-head attention, written by hand in plain tensors."""
import math

import torch
import torch.nn as nn


def scaled_dot_product_attention(
    q: torch.Tensor, k: torch.Tensor, v: torch.Tensor, mask: torch.Tensor | None = None
) -> tuple[torch.Tensor, torch.Tensor]:
    """Computes softmax(q @ k.T / sqrt(d)) @ v, with masked keys left out, and returns the output and the weights."""
    d = q.shape[-1]
    scores = q @ k.transpose(-2, -1) / math.sqrt(d)

    if mask is not None:
        if mask.expand_as(scores).all(dim=-1).any():
            raise ValueError("every key is hidden for at least one query")
        scores = scores.masked_fill(mask, float("-inf"))

    attn = torch.softmax(scores, dim=-1)

    out = attn @ v
    return out, attn


class MultiHeadAttention(nn.Module):
    """Project query, key and value, split them into heads, attend in each head, then merge and project back."""

    def __init__(self, d_model: int, n_heads: int) -> None:
        """Four d_model by d_model projections: query, key, value and the output after the heads merge."""
        super().__init__()

        if d_model % n_heads != 0:
            raise ValueError("d_model must be divisible by n_heads")

        self.d_model = d_model
        self.n_heads = n_heads
        self.d_head = d_model // n_heads

        self.q_proj = nn.Linear(d_model, d_model)
        self.k_proj = nn.Linear(d_model, d_model)
        self.v_proj = nn.Linear(d_model, d_model)
        self.out_proj = nn.Linear(d_model, d_model)

    def forward(
        self,
        query: torch.Tensor,
        key: torch.Tensor,
        value: torch.Tensor,
        key_padding_mask: torch.Tensor | None = None,
    ) -> tuple[torch.Tensor, torch.Tensor]:
        """(batch, seq, d_model) in, the same shape out, plus each head's attention weights."""
        batch, seq_q, _ = query.shape
        seq_k = key.shape[1]

        q = self.q_proj(query)
        k = self.k_proj(key)
        v = self.v_proj(value)

        q = q.reshape(batch, seq_q, self.n_heads, self.d_head).transpose(1, 2)
        k = k.reshape(batch, seq_k, self.n_heads, self.d_head).transpose(1, 2)
        v = v.reshape(batch, seq_k, self.n_heads, self.d_head).transpose(1, 2)

        mask = None
        if key_padding_mask is not None:
            mask = key_padding_mask.to(torch.bool)[:, None, None, :]

        out, attn = scaled_dot_product_attention(q, k, v, mask)

        out = out.transpose(1, 2).reshape(batch, seq_q, self.d_model)

        return self.out_proj(out), attn
