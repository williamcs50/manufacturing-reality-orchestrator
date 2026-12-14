"""Trains the slip transformer on one split and checks it on another, keeping the epoch with the lowest val loss."""
import copy
import math
from dataclasses import dataclass, field

import numpy as np
import torch
import torch.nn as nn

from generator.loader import Stages, fit_normalizer, normalize
from model.transformer import DROPOUT, SlipTransformer

WEIGHT_DECAY = 0.0
EPOCHS = 20
BATCH_SIZE = 64
LEARNING_RATE = 1e-3
PATIENCE = 5


@dataclass
class TrainResult:
    """The best model by val loss, the train normalizer it needs, and the losses that justify it.

    Losses are the weighted binary cross entropy the model trains on. constant_val_loss is the same loss for the
    best single guess that ignores the input, so val_loss under it means the model learned something real.
    """

    model: SlipTransformer
    mean: np.ndarray
    sd: np.ndarray
    pos_weight: float
    best_epoch: int
    val_loss: float
    constant_val_loss: float
    history: list[tuple[float, float]] = field(default_factory=list)
    settings: dict = field(default_factory=dict)


def slip_pos_weight(labels: np.ndarray) -> float:
    """How much more a slipped stage counts in the loss: stages that didn't slip divided by stages that did."""
    positives = float(labels.sum())
    if positives == 0:
        raise ValueError("no slipped stages, so pos_weight is undefined")
    return (len(labels) - positives) / positives


def constant_loss(labels: np.ndarray, train_slip_rate: float, pos_weight: float) -> float:
    """The weighted loss of always predicting the same logit, picked as the best constant for the train slip rate.

    Under a weighted loss the best constant isn't the slip rate itself. Its odds are pos_weight times the slip
    rate's odds, which is where the gradient of the weighted loss is zero.
    """
    odds = pos_weight * train_slip_rate / (1 - train_slip_rate)
    logits = torch.full((len(labels),), math.log(odds))
    loss_fn = nn.BCEWithLogitsLoss(pos_weight=torch.tensor(pos_weight))
    return float(loss_fn(logits, torch.as_tensor(labels, dtype=torch.float32)))


def mean_loss(model: SlipTransformer, windows: torch.Tensor, labels: torch.Tensor, loss_fn: nn.Module) -> float:
    """The loss over a whole set, in eval mode and without tracking gradients."""
    model.eval()
    with torch.no_grad():
        return float(loss_fn(model(windows), labels))


def train_model(
    train: Stages,
    val: Stages,
    seed: int,
    epochs: int = EPOCHS,
    batch_size: int = BATCH_SIZE,
    learning_rate: float = LEARNING_RATE,
    patience: int = PATIENCE,
    dropout: float = DROPOUT,
    weight_decay: float = WEIGHT_DECAY,
) -> TrainResult:
    """Trains on train, checks val loss after every epoch, and returns the epoch with the lowest val loss.

    It stops early once val loss hasn't improved for `patience` epochs. The normalizer and pos_weight come from
    train only. dropout and weight_decay default to DROPOUT and WEIGHT_DECAY, both 0, which trains exactly like
    the first runs did.
    """
    settings = {
        "epochs": epochs,
        "batch_size": batch_size,
        "learning_rate": learning_rate,
        "patience": patience,
        "dropout": dropout,
        "weight_decay": weight_decay,
    }
    torch.manual_seed(seed)
    mean, sd = fit_normalizer(train.windows)
    weight = slip_pos_weight(train.labels)
    loss_fn = nn.BCEWithLogitsLoss(pos_weight=torch.tensor(weight))

    train_x = torch.from_numpy(normalize(train.windows, mean, sd))
    train_y = torch.from_numpy(train.labels)
    val_x = torch.from_numpy(normalize(val.windows, mean, sd))
    val_y = torch.from_numpy(val.labels)

    model = SlipTransformer(dropout=dropout)
    optimizer = torch.optim.AdamW(model.parameters(), lr=learning_rate, weight_decay=weight_decay)
    best_state, best_epoch, best_val = copy.deepcopy(model.state_dict()), 0, math.inf
    history = []

    for epoch in range(1, epochs + 1):
        model.train()
        order = torch.randperm(len(train_x))
        for start in range(0, len(order), batch_size):
            batch = order[start:start + batch_size]
            optimizer.zero_grad()
            loss = loss_fn(model(train_x[batch]), train_y[batch])
            loss.backward()
            optimizer.step()

        train_loss = mean_loss(model, train_x, train_y, loss_fn)
        val_loss = mean_loss(model, val_x, val_y, loss_fn)
        history.append((train_loss, val_loss))
        if val_loss < best_val:
            best_state, best_epoch, best_val = copy.deepcopy(model.state_dict()), epoch, val_loss
        elif epoch - best_epoch >= patience:
            break

    model.load_state_dict(best_state)
    model.eval()
    return TrainResult(
        model=model,
        mean=mean,
        sd=sd,
        pos_weight=weight,
        best_epoch=best_epoch,
        val_loss=best_val,
        constant_val_loss=constant_loss(val.labels, float(train.labels.mean()), weight),
        history=history,
        settings=settings,
    )
