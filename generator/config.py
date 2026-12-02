"""Settings for the generator: the line's size, run length and designed lags."""
from dataclasses import dataclass


@dataclass(frozen=True)
class GeneratorConfig:
    n_cells: int = 4
    n_families: int = 3
    n_suppliers: int = 3
    n_days: int = 260
    warmup_days: int = 40
    eco_to_requal_lag: int = 5
    requal_to_variance_lag: int = 5
    variance_to_dwell_lag: int = 5
    lag_jitter: int = 1


@dataclass(frozen=True)
class SupplyCut:
    family: int
    fraction: float
    start_day: int
    n_days: int
    active_share: float