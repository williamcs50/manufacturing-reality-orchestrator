"""Prints what the cached train and val data look like, so the numbers quoted about them can be rerun.

For each split: its size, slip rate and disturbed share, the slip rate for nominal and disturbed stages, and each
channel's average over the window for nominal vs disturbed stages and for stages that did and didn't slip.
It reads the files the loader cached in runs/data, building them first if they aren't there yet.

Run from the repo root: python -m scripts.d6_diagnostics
"""
from generator.config import GeneratorConfig
from generator.dataset import CHANNELS
from generator.loader import Stages, load_split

CONFIG = GeneratorConfig()
SPLITS = ("train", "val")
LABEL_WIDTH = 36
COLUMN_WIDTH = 14


def print_split(name: str, stages: Stages) -> None:
    """One split's size, slip rates, and channel averages by group."""
    slipped = stages.labels == 1
    disturbed = stages.disturbed
    print(
        f"{name}: {len(stages.labels)} stages, seeds {stages.seeds[0]} to {stages.seeds[-1]} | "
        f"{slipped.mean():.1%} slipped | {disturbed.mean():.1%} disturbed"
    )
    print(
        f"  slip rate: nominal {slipped[~disturbed].mean():.1%} | disturbed {slipped[disturbed].mean():.1%}"
    )

    window_means = stages.windows.mean(axis=1)
    groups = {
        "nominal": ~disturbed,
        "disturbed": disturbed,
        "didn't slip": ~slipped,
        "slipped": slipped,
    }
    header = "  channel average over the window".ljust(LABEL_WIDTH)
    header += "".join(group.rjust(COLUMN_WIDTH) for group in groups)
    print(header)
    for c, channel in enumerate(CHANNELS):
        row = f"    {channel}".ljust(LABEL_WIDTH)
        row += "".join(f"{window_means[mask, c].mean():{COLUMN_WIDTH}.3f}" for mask in groups.values())
        print(row)


if __name__ == "__main__":
    for split in SPLITS:
        print_split(split, load_split(split, CONFIG))
