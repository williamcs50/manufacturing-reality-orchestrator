"""Saves one folder per run under runs/, holding the contracts, the seed and the metrics."""
import json
import time
from pathlib import Path
from typing import Any

from contracts.config import load

RUNS_DIR = Path(__file__).resolve().parent.parent / "runs"


def save_run(name: str, seed: int, metrics: dict[str, Any]) -> Path:
    """Writes run.json into a new timestamped folder and returns that folder."""
    run_dir = RUNS_DIR / f"{time.strftime('%Y%m%d-%H%M%S')}-{name}-s{seed}"
    run_dir.mkdir(parents=True)
    record = {"name": name, "seed": seed, "contracts": load(), "metrics": metrics}
    (run_dir / "run.json").write_text(json.dumps(record, indent=2))
    return run_dir
