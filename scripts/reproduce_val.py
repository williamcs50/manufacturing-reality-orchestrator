"""Reproduces every val number with one command, by running the val scripts in the order they depend on each other.

It trains the transformer on every contract seed, then runs Gate 1, calibration, attribution, the logistic baseline,
the gate's window and cost alignment. It stops at the first script that fails and never opens the test split. The
ablations train 21 more models, so they only run when asked for.

Run from the repo root: python -m scripts.reproduce_val [ablations]
"""
import subprocess
import sys

from contracts.config import load

TRAINING_SEEDS = load()["decisions"]["training_seeds"]


def steps(with_ablations: bool) -> list[list[str]]:
    """Each script's module name and arguments, in running order."""
    commands = [
        ["scripts.train_transformer", *(str(seed) for seed in TRAINING_SEEDS)],
        ["scripts.gate1"],
        ["scripts.calibrate"],
        ["scripts.attribution"],
        ["scripts.logistic_baseline"],
        ["scripts.gate_window"],
        ["scripts.cost_alignment"],
    ]
    if with_ablations:
        commands.append(["scripts.ablations"])
    return commands


def run_all(commands: list[list[str]]) -> None:
    """Runs each script in its own process with this Python, and raises at the first one that fails."""
    for number, command in enumerate(commands, start=1):
        print(f"\n[{number} of {len(commands)}] python -m {' '.join(command)}", flush=True)
        subprocess.run([sys.executable, "-m", *command], check=True)


if __name__ == "__main__":
    run_all(steps(with_ablations="ablations" in sys.argv[1:]))
