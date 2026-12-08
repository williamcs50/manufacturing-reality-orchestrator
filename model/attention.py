"""Scaled dot product attention and multi-head attention, written by hand in plain tensors."""
import math

import torch
import torch.nn as nn

def scaled_dot_product_attention(q, k, v, mask=None):
    raise NotImplementedError


class MultiHeadAttention(nn.Module):
    def __init__(self, d_model, n_heads):
        super().__init__()

    def forward(self, x, key_padding_mask=None):
        raise NotImplementedError