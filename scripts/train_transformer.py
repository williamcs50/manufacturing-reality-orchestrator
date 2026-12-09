"""Trains the slip transformer on train, checks it on val, and saves the model with its val scores.

Prints the train and val loss for every epoch, then val loss against the best constant guess. Beating that
guess means the model learned something from its inputs. The first run simulates and caches the train and
val splits, which takes several minutes.

Run from the repo root: python -m scripts.train_transformer [seed ...]
"""
import sys
import time

import numpy as np
import torch

from evaluation.runs import save_run
from generator.config import GeneratorConfig
from generator.loader import config_fingerprint, load_split, normalize
from model.train import train_model

CONFIG = GeneratorConfig()
DROPOUT = 0.0
WEIGHT_DECAY = 0.0


def main(seeds: list[int]) -> None:
    """Trains one model per seed and saves each one under runs/."""
    started = time.time()
    train, val = load_split("train", CONFIG), load_split("val", CONFIG)
    print(
        f"train {len(train.labels)} stages, {train.labels.mean():.1%} slipped | "
        f"val {len(val.labels)} stages, {val.labels.mean():.1%} slipped | loaded in {time.time() - started:.0f}s"
    )

    for seed in seeds:
        started = time.time()
        result = train_model(train, val, seed, dropout=DROPOUT, weight_decay=WEIGHT_DECAY)
        for epoch, (train_loss, val_loss) in enumerate(result.history, start=1):
            print(f"  seed {seed} epoch {epoch}: train loss {train_loss:.4f} | val loss {val_loss:.4f}")
        verdict = "beats it" if result.val_loss < result.constant_val_loss else "does not beat it"
        print(
            f"seed {seed}: best epoch {result.best_epoch}, val loss {result.val_loss:.4f} against the constant "
            f"guess's {result.constant_val_loss:.4f}, so it {verdict} ({time.time() - started:.0f}s)"
        )

        with torch.no_grad():
            val_scores = result.model(torch.from_numpy(normalize(val.windows, result.mean, result.sd))).numpy()
        run_dir = save_run(
            "transformer",
            seed,
            {
                "best_epoch": result.best_epoch,
                "val_loss": result.val_loss,
                "constant_val_loss": result.constant_val_loss,
                "pos_weight": result.pos_weight,
                "history": result.history,
                "data_fingerprint": config_fingerprint(CONFIG),
                "settings": result.settings,
            },
        )
        saved = {"state_dict": result.model.state_dict(), "mean": result.mean, "sd": result.sd}
        torch.save(saved, run_dir / "model.pt")
        np.savez(run_dir / "val_scores.npz", seeds=val.seeds, scores=val_scores, labels=val.labels)
        print(f"  saved to {run_dir}")


if __name__ == "__main__":
    main([int(arg) for arg in sys.argv[1:]] or [0])
