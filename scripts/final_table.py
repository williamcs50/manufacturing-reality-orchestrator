"""Prints the final test table from the saved test run, so anyone can check the build log's numbers.

It only reads runs/<time>-test-run-s0/run.json. It never opens the test split, so it can run any number of times.

Run from the repo root: python -m scripts.final_table
"""
import json

from evaluation.final_table import final_tables
from evaluation.runs import RUNS_DIR


def main() -> None:
    """Prints the tables from the newest test run."""
    test_runs = sorted(RUNS_DIR.glob("*-test-run-s0"))
    if not test_runs:
        raise FileNotFoundError("no test run saved yet. Run python -m scripts.test_run first")
    results = json.loads((test_runs[-1] / "run.json").read_text())["metrics"]["results"]
    print(f"From {test_runs[-1].name}\n")
    print(final_tables(results))


if __name__ == "__main__":
    main()
