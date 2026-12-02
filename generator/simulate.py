"""The nominal generator: a daily time-step process model of one line across four systems."""
from dataclasses import dataclass

import pandas as pd

from generator.config import GeneratorConfig, SupplyCut


@dataclass
class Run:
    family_daily: pd.DataFrame
    cell_daily: pd.DataFrame
    events: pd.DataFrame
    stages: pd.DataFrame


def simulate(seed: int, config: GeneratorConfig, supply_cut: SupplyCut | None = None) -> Run:
    raise NotImplementedError