"""D5 tests for attention written by hand, checked against PyTorch, written before model/attention.py exists.

The interface these tests expect from model/attention.py:
- scaled_dot_product_attention(q, k, v, mask=None) returns (output, weights). It works on any leading dimensions.
  mask is boolean, broadcastable to (..., seq_q, seq_k), and True means hidden
- MultiHeadAttention(d_model, n_heads) has q_proj, k_proj, v_proj and out_proj, each nn.Linear(d_model, d_model)
- MultiHeadAttention.forward(query, key, value, key_padding_mask=None) returns (output, weights)
- key_padding_mask is (batch, seq_k) and True means hidden
- output is (batch, seq_q, d_model) and weights are (batch, n_heads, seq_q, seq_k)
"""
import math

import pytest
import torch
import torch.nn as nn
import torch.nn.functional as F

from model.attention import MultiHeadAttention, scaled_dot_product_attention

BATCH, SEQ_Q, SEQ_K, D_MODEL, N_HEADS = 2, 5, 6, 32, 4
D_HEAD = D_MODEL // N_HEADS
ATOL, RTOL = 1e-5, 1e-5


def random_qkv() -> tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
    """Seeded random q of shape (BATCH, SEQ_Q, D_HEAD), and k and v of shape (BATCH, SEQ_K, D_HEAD)."""
    torch.manual_seed(0)
    q = torch.randn(BATCH, SEQ_Q, D_HEAD)
    k = torch.randn(BATCH, SEQ_K, D_HEAD)
    v = torch.randn(BATCH, SEQ_K, D_HEAD)
    return q, k, v


def random_inputs() -> tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
    """Seeded random query of shape (BATCH, SEQ_Q, D_MODEL), and key and value of shape (BATCH, SEQ_K, D_MODEL)."""
    torch.manual_seed(1)
    query = torch.randn(BATCH, SEQ_Q, D_MODEL)
    key = torch.randn(BATCH, SEQ_K, D_MODEL)
    value = torch.randn(BATCH, SEQ_K, D_MODEL)
    return query, key, value


def hide_last_keys(n_hidden: int) -> torch.Tensor:
    """A (BATCH, SEQ_K) boolean mask that hides the last n_hidden keys of the first stage. True means hidden."""
    mask = torch.zeros(BATCH, SEQ_K, dtype=torch.bool)

    if n_hidden > 0:
        mask[0, -n_hidden:] = True

    return mask


def matched_pair() -> tuple[MultiHeadAttention, nn.MultiheadAttention]:
    """My module and torch's, with torch's weights copied into mine so their outputs should match."""
    torch.manual_seed(2)
    theirs = nn.MultiheadAttention(D_MODEL, N_HEADS, batch_first=True)
    mine = MultiHeadAttention(D_MODEL, N_HEADS)

    w_q, w_k, w_v = theirs.in_proj_weight.chunk(3)
    b_q, b_k, b_v = theirs.in_proj_bias.chunk(3)

    with torch.no_grad():
        mine.q_proj.weight.copy_(w_q)
        mine.q_proj.bias.copy_(b_q)
        mine.k_proj.weight.copy_(w_k)
        mine.k_proj.bias.copy_(b_k)
        mine.v_proj.weight.copy_(w_v)
        mine.v_proj.bias.copy_(b_v)
        mine.out_proj.weight.copy_(theirs.out_proj.weight)
        mine.out_proj.bias.copy_(theirs.out_proj.bias)

    return mine, theirs


def test_hand_worked_example() -> None:
    q = torch.tensor([[[2.0, 0.0, 0.0, 0.0]]])
    k = torch.tensor([[[2.0, 0.0, 0.0, 0.0], [0.0, 2.0, 0.0, 0.0]]])
    v = torch.tensor([[[1.0, 0.0, 0.0, 0.0], [0.0, 1.0, 0.0, 0.0]]])

    output, weights = scaled_dot_product_attention(q, k, v)

    near = math.exp(2) / (math.exp(2) + 1)
    far = 1 / (math.exp(2) + 1)
    torch.testing.assert_close(weights, torch.tensor([[[near, far]]]), atol=ATOL, rtol=RTOL)
    torch.testing.assert_close(output, torch.tensor([[[near, far, 0.0, 0.0]]]), atol=ATOL, rtol=RTOL)


def test_single_head_matches_torch() -> None:
    q, k, v = random_qkv()
    output, _ = scaled_dot_product_attention(q, k, v)
    torch.testing.assert_close(output, F.scaled_dot_product_attention(q, k, v), atol=ATOL, rtol=RTOL)


def test_weights_sum_to_one_over_the_keys() -> None:
    q, k, v = random_qkv()
    output, weights = scaled_dot_product_attention(q, k, v)
    assert output.shape == (BATCH, SEQ_Q, D_HEAD)
    assert weights.shape == (BATCH, SEQ_Q, SEQ_K)
    torch.testing.assert_close(weights.sum(dim=-1), torch.ones(BATCH, SEQ_Q), atol=ATOL, rtol=RTOL)


def test_hidden_keys_get_exactly_zero_weight() -> None:
    q, k, v = random_qkv()
    mask = hide_last_keys(2)[:, None, :]
    output, weights = scaled_dot_product_attention(q, k, v, mask=mask)
    assert (weights[0, :, -2:] == 0).all()
    assert (weights[1] > 0).all()
    expected = F.scaled_dot_product_attention(q, k, v, attn_mask=~mask)
    torch.testing.assert_close(output, expected, atol=ATOL, rtol=RTOL)


def test_multi_head_output_has_the_right_shape() -> None:
    mine = MultiHeadAttention(D_MODEL, N_HEADS)
    query, key, value = random_inputs()
    output, weights = mine(query, key, value)
    assert output.shape == (BATCH, SEQ_Q, D_MODEL)
    assert weights.shape == (BATCH, N_HEADS, SEQ_Q, SEQ_K)


def test_multi_head_output_matches_torch() -> None:
    mine, theirs = matched_pair()
    query, key, value = random_inputs()
    output, _ = mine(query, key, value)
    expected, _ = theirs(query, key, value)
    torch.testing.assert_close(output, expected, atol=ATOL, rtol=RTOL)


def test_multi_head_weights_match_torch_per_head() -> None:
    mine, theirs = matched_pair()
    query, key, value = random_inputs()
    _, weights = mine(query, key, value)
    _, expected = theirs(query, key, value, need_weights=True, average_attn_weights=False)
    torch.testing.assert_close(weights, expected, atol=ATOL, rtol=RTOL)


def test_multi_head_padding_mask_matches_torch() -> None:
    mine, theirs = matched_pair()
    query, key, value = random_inputs()
    mask = hide_last_keys(2)
    output, weights = mine(query, key, value, key_padding_mask=mask)
    expected, _ = theirs(query, key, value, key_padding_mask=mask)
    torch.testing.assert_close(output, expected, atol=ATOL, rtol=RTOL)
    assert (weights[0, :, :, -2:] == 0).all()


def test_multi_head_gradients_match_torch() -> None:
    mine, theirs = matched_pair()
    inputs = random_inputs()
    mine_inputs = [x.clone().requires_grad_(True) for x in inputs]
    their_inputs = [x.clone().requires_grad_(True) for x in inputs]
    mine(*mine_inputs)[0].sum().backward()
    theirs(*their_inputs)[0].sum().backward()
    for mine_input, their_input in zip(mine_inputs, their_inputs):
        torch.testing.assert_close(mine_input.grad, their_input.grad, atol=ATOL, rtol=RTOL)


def test_fully_masked_row_raises() -> None:
    q, k, v = random_qkv()
    mask = hide_last_keys(SEQ_K)[:, None, :]
    with pytest.raises(ValueError, match="every key is hidden"):
        scaled_dot_product_attention(q, k, v, mask=mask)
