"""Loads the frozen contracts from contracts.toml, the one config every module reads."""
import tomllib
from functools import lru_cache
from pathlib import Path
from typing import Any

CONTRACTS_PATH = Path(__file__).with_name("contracts.toml")


@lru_cache
def load() -> dict[str, Any]:
    with CONTRACTS_PATH.open("rb") as f:
        return tomllib.load(f)
