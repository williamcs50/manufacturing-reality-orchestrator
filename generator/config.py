"""Settings for the generator: the line's size, run length, designed lags, flow, cost and supplier behavior."""
from dataclasses import dataclass


@dataclass(frozen=True)
class GeneratorConfig:
    """Every knob the generator reads. The defaults are the tuned nominal line."""

    n_cells: int = 4
    n_families: int = 3
    n_days: int = 260
    warmup_days: int = 40
    eco_to_requal_lag: int = 5
    requal_to_variance_lag: int = 5
    expected_variance_to_dwell_lag: int = 4
    lag_jitter: int = 1
    arrival_rate: float = 4.0
    utilization: tuple[float, ...] = (0.70, 0.85, 0.75, 0.80)
    cycle_hours: tuple[float, ...] = (0.5, 2.0, 1.5, 3.0)
    labor_per_day: tuple[float, ...] = (800.0, 1600.0, 1200.0, 2000.0)
    assembly_capacity_sd: float = 0.1
    expedite_cost_per_part: float = 400.0
    eco_rate: float = 0.05
    disruption_decay: float = 0.9
    base_receipt_sigma: float = 0.2
    bump_receipt_sigma: float = 0.6
    base_lateness: float = 0.5
    bump_lateness: float = 0.5
    lateness_noise_days: float = 1.0
    mrp_gain: float = 0.1
    supplier_capacity: float = 1.35
    disruption_capacity_effect: float = 0.15
    receipt_variance_window_days: int = 10
    slowed_cells: tuple[int, ...] = (0, 1)
    disruption_cycle_effect: float = 0.05
    pipeline_target: float = 40.0
    units_per_stage: int = 40
    release_interval_days: int = 10
    units_per_day_per_stage: int = 1
    planning_margin_days: int = 0
    critical_family: int = 0
    mill_cell: int = 1
    disturbance_days: int = 30
    disturbance_rate_multiplier: float = 3.0
    disturbance_lead_days: tuple[int, int] = (10, 40)
    supplier_loss_days: int = 30
    supplier_capacity_floor: float = 0.6
    backup_requal_rate: float = 0.05


@dataclass(frozen=True)
class EcoChurnDisturbance:
    """Engineering change releases on one family run at rate_multiplier times normal for n_days from onset_day."""

    family: int
    onset_day: int
    n_days: int
    rate_multiplier: float


@dataclass(frozen=True)
class SupplierCapacityDisturbance:
    """One family's supplier slowly loses capacity down to capacity_floor over n_days from onset_day."""

    family: int
    onset_day: int
    n_days: int
    capacity_floor: float
    requal_rate: float


@dataclass(frozen=True)
class SupplyCut:
    """A share of one family's supply is cut for n_days from start_day, on about active_share of those days."""

    family: int
    fraction: float
    start_day: int
    n_days: int
    active_share: float
