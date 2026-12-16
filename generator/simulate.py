"""The nominal generator: a daily time-step process model of one line across four systems."""
from collections import defaultdict, deque
from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

from contracts.config import load
from generator.config import EcoChurnDisturbance, GeneratorConfig, SupplierCapacityDisturbance, SupplyCut

FAMILY_COLUMNS = ["day", "family", "receipt_lateness", "receipt_variance", "eco_churn"]
CELL_COLUMNS = [
    "day", "cell", "dwell", "cycle_time", "wip", "completions", "time_in_cell",
    "labor", "idle_time", "expedite_freight",
]
EVENT_COLUMNS = ["day", "kind", "family"]
STAGE_COLUMNS = ["sn", "stage", "start_day", "planned_end", "actual_end", "units"]
N_STREAMS = 6
ONSET_STREAM = 4
DISTURBED_STREAM = N_STREAMS
CYCLE_NOISE_SD = 0.1
LABOR_NOISE_SD = 0.05


def random_stream(seed: int, index: int) -> np.random.Generator:
    """One of a seed's child random streams. The simulation uses the first N_STREAMS of them, minus ONSET_STREAM.

    Every caller that draws from a seed outside the simulation goes through here, so no two ever share a stream.
    """
    return np.random.default_rng(seed).spawn(index + 1)[index]


@dataclass
class Run:
    """One simulated line after warm-up; days are numbered 0 to n_days - 1.

    WIP is counted at the end of each day. time_in_cell is completion day minus arrival day,
    so a part appears in WIP on exactly time_in_cell days (Little's law depends on this).
    At assembly, wip, completions and time_in_cell count parts, not finished units.
    """

    family_daily: pd.DataFrame
    cell_daily: pd.DataFrame
    events: pd.DataFrame
    stages: pd.DataFrame


def stage_row(stage: dict[str, int], actual_end: float, config: GeneratorConfig) -> dict[str, Any]:
    """One row of the stages table, with days counted from the end of the warmup.

    actual_end is NaN for a stage still open when the run ends, and units is how many it got.
    """
    return {
        "sn": stage["sn"],
        "stage": "assembly",
        "start_day": stage["start"] - config.warmup_days,
        "planned_end": stage["planned_end"] - config.warmup_days,
        "actual_end": actual_end,
        "units": stage["units"],
    }


def simulate(
    seed: int,
    config: GeneratorConfig,
    supply_cut: SupplyCut | None = None,
    disturbance: EcoChurnDisturbance | SupplierCapacityDisturbance | None = None,
) -> Run:
    """Simulate one line day by day and return what the four systems would have recorded.

    Each day: events fire, suppliers ship, cells process, parts move, then the day is recorded.
    The same seed always gives the same run. supply_cut and disturbance change only their root,
    and everything downstream follows from the existing couplings.
    """
    root = np.random.default_rng(seed)
    eco_rng, receipt_rng, capacity_rng, cut_rng, _, backup_rng = root.spawn(N_STREAMS)
    quantity_rngs = receipt_rng.spawn(config.n_families)

    n_families = config.n_families
    n_cells = config.n_cells
    assembly_cell = n_cells - 1
    eco_window_days = load()["timing"]["eco_churn_trailing_days"]
    daily_parts = config.arrival_rate * n_families
    mean_capacity = [daily_parts / u for u in config.utilization[:assembly_cell]]
    mean_capacity.append(config.arrival_rate / config.utilization[assembly_cell])
    idle_cost_per_slot = [rate / mean for rate, mean in zip(config.labor_per_day, mean_capacity)]

    cell_queues: list[deque] = [deque() for _ in range(assembly_cell)]
    assembly_buffers: list[deque] = [deque() for _ in range(n_families)]
    parts_in_line = [0] * n_families
    supplier_disruption = [0.0] * n_families
    receipt_history: list[deque] = [deque(maxlen=config.receipt_variance_window_days) for _ in range(n_families)]
    eco_release_days: list[list[int]] = [[] for _ in range(n_families)]
    scheduled_events: defaultdict[int, list[tuple[str, int]]] = defaultdict(list)
    last_dwell = [0.0] * n_cells
    open_stages: list[dict] = []
    next_serial_number = 0
    planned_days = config.units_per_stage // config.units_per_day_per_stage + config.planning_margin_days

    family_rows: list[dict] = []
    cell_rows: list[dict] = []
    event_rows: list[dict] = []
    stage_rows: list[dict] = []

    for sim_day in range(config.warmup_days + config.n_days):
        day = sim_day - config.warmup_days
        recording = day >= 0

        for family in range(n_families):
            eco_rate = config.eco_rate
            if (
                isinstance(disturbance, EcoChurnDisturbance)
                and family == disturbance.family
                and disturbance.onset_day <= day < disturbance.onset_day + disturbance.n_days
            ):
                eco_rate *= disturbance.rate_multiplier
            if eco_rng.random() < eco_rate:
                eco_release_days[family].append(sim_day)
                jitter = int(eco_rng.integers(-config.lag_jitter, config.lag_jitter + 1))
                requal_day = sim_day + config.eco_to_requal_lag + jitter
                scheduled_events[requal_day].append(("requalification", family))
                if recording:
                    event_rows.append({"day": day, "kind": "eco_release", "family": family})

        for kind, family in scheduled_events.pop(sim_day, []):
            if kind == "requalification":
                jitter = int(eco_rng.integers(-config.lag_jitter, config.lag_jitter + 1))
                bump_day = sim_day + config.requal_to_variance_lag + jitter
                scheduled_events[bump_day].append(("variance_bump", family))
                if recording:
                    event_rows.append({"day": day, "kind": "requalification", "family": family})
            else:
                supplier_disruption[family] += 1.0

        if (
            isinstance(disturbance, SupplierCapacityDisturbance)
            and disturbance.onset_day <= day < disturbance.onset_day + disturbance.n_days
            and backup_rng.random() < disturbance.requal_rate
        ):
            jitter = int(backup_rng.integers(-config.lag_jitter, config.lag_jitter + 1))
            bump_day = sim_day + config.requal_to_variance_lag + jitter
            scheduled_events[bump_day].append(("variance_bump", disturbance.family))
            event_rows.append({"day": day, "kind": "requalification", "family": disturbance.family})

        cut_today = (
            supply_cut is not None
            and supply_cut.start_day <= day < supply_cut.start_day + supply_cut.n_days
            and cut_rng.random() < supply_cut.active_share
        )
        for family in range(n_families):
            disruption = supplier_disruption[family]
            lumpiness_sd = config.base_receipt_sigma + config.bump_receipt_sigma * disruption
            supplier_capacity = config.supplier_capacity * config.arrival_rate
            supplier_capacity *= max(0.0, 1 - config.disruption_capacity_effect * disruption)
            if cut_today and family == supply_cut.family:
                supplier_capacity *= 1 - supply_cut.fraction
            if (
                isinstance(disturbance, SupplierCapacityDisturbance)
                and family == disturbance.family
                and day >= disturbance.onset_day
            ):
                progress = min(1.0, (day - disturbance.onset_day + 1) / disturbance.n_days)
                supplier_capacity *= 1 - (1 - disturbance.capacity_floor) * progress
            gap_to_target = config.pipeline_target - parts_in_line[family]
            ordered_qty = max(0.0, config.arrival_rate + config.mrp_gain * gap_to_target)
            planned_qty = min(ordered_qty, supplier_capacity)
            quantity_rng = quantity_rngs[family]
            lumpiness = np.exp(quantity_rng.normal(-lumpiness_sd**2 / 2, lumpiness_sd))
            received_qty = int(quantity_rng.poisson(planned_qty * lumpiness))
            mean_lateness = config.base_lateness + config.bump_lateness * disruption
            lateness = receipt_rng.normal(mean_lateness, config.lateness_noise_days)
            receipt_history[family].append(np.log((received_qty + 0.5) / (planned_qty + 0.5)))
            history = receipt_history[family]
            reported_variance = float(np.std(history)) if len(history) > 1 else 0.0
            cell_queues[0].extend((family, sim_day, sim_day) for _ in range(received_qty))
            parts_in_line[family] += received_qty
            if recording:
                window_start = sim_day - eco_window_days
                eco_churn = sum(1 for d in eco_release_days[family] if window_start < d <= sim_day)
                family_rows.append({
                    "day": day,
                    "family": family,
                    "receipt_lateness": lateness,
                    "receipt_variance": reported_variance,
                    "eco_churn": eco_churn,
                })

        capacity = [int(capacity_rng.poisson(mean)) for mean in mean_capacity[:assembly_cell]]
        assembly_mean = mean_capacity[assembly_cell]
        steady_draw = capacity_rng.normal(assembly_mean, config.assembly_capacity_sd * assembly_mean)
        capacity.append(max(0, round(steady_draw)))
        cycle_hours = [hours * np.exp(capacity_rng.normal(0.0, CYCLE_NOISE_SD)) for hours in config.cycle_hours]
        labor_cost = [rate * (1 + capacity_rng.normal(0.0, LABOR_NOISE_SD)) for rate in config.labor_per_day]

        waits: list[list[int]] = [[] for _ in range(n_cells)]
        headed_to: list[list[tuple[int, int]]] = [[] for _ in range(n_cells)]
        disruption_seen = [0.0] * n_cells
        for cell in range(assembly_cell):
            for _ in range(min(capacity[cell], len(cell_queues[cell]))):
                family, arrived, received = cell_queues[cell].popleft()
                waits[cell].append(sim_day - arrived)
                headed_to[cell + 1].append((family, received))
                disruption_seen[cell] += supplier_disruption[family]
        for cell in config.slowed_cells:
            if waits[cell]:
                mean_disruption = disruption_seen[cell] / len(waits[cell])
                cycle_hours[cell] *= 1 + config.disruption_cycle_effect * mean_disruption

        if sim_day % config.release_interval_days == 0:
            open_stages.append({
                "sn": next_serial_number,
                "start": sim_day,
                "planned_end": sim_day + planned_days,
                "units": 0,
            })
            next_serial_number += 1

        units_wanted = sum(
            min(config.units_per_stage - stage["units"], config.units_per_day_per_stage) for stage in open_stages
        )
        units_possible = min(len(buffer) for buffer in assembly_buffers)
        units_built = min(capacity[assembly_cell], units_possible, units_wanted)
        most_parts = max(len(buffer) for buffer in assembly_buffers)
        units_blocked = min(capacity[assembly_cell], most_parts, units_wanted) - units_built
        for _ in range(units_built):
            parts = [assembly_buffers[family].popleft() for family in range(n_families)]
            for family, (arrived, _) in enumerate(parts):
                waits[assembly_cell].append(sim_day - arrived)
                parts_in_line[family] -= 1

        units_left = units_built
        for stage in open_stages:
            if units_left == 0:
                break
            remaining = config.units_per_stage - stage["units"]
            take = min(remaining, config.units_per_day_per_stage, units_left)
            stage["units"] += take
            units_left -= take

        finished = [stage for stage in open_stages if stage["units"] >= config.units_per_stage]
        open_stages = [stage for stage in open_stages if stage["units"] < config.units_per_stage]
        if recording:
            stage_rows.extend(stage_row(stage, day, config) for stage in finished)

        for cell in range(1, assembly_cell):
            cell_queues[cell].extend((family, sim_day, received) for family, received in headed_to[cell])
        for family, received in headed_to[assembly_cell]:
            assembly_buffers[family].append((sim_day, received))

        for cell in range(n_cells):
            if waits[cell]:
                last_dwell[cell] = float(np.mean(waits[cell]))
            if not recording:
                continue
            if cell == assembly_cell:
                wip = sum(len(buffer) for buffer in assembly_buffers)
                work_done = units_built
                expedite = config.expedite_cost_per_part * units_blocked
            else:
                wip = len(cell_queues[cell])
                work_done = len(waits[cell])
                expedite = 0.0
            cell_rows.append({
                "day": day,
                "cell": cell,
                "dwell": last_dwell[cell],
                "cycle_time": cycle_hours[cell],
                "wip": wip,
                "completions": len(waits[cell]),
                "time_in_cell": float(np.mean(waits[cell])) if waits[cell] else np.nan,
                "labor": labor_cost[cell],
                "idle_time": idle_cost_per_slot[cell] * (capacity[cell] - work_done),
                "expedite_freight": expedite,
            })

        for family in range(n_families):
            supplier_disruption[family] *= config.disruption_decay

    stage_rows.extend(stage_row(stage, np.nan, config) for stage in open_stages)

    return Run(
        family_daily=pd.DataFrame(family_rows, columns=FAMILY_COLUMNS),
        cell_daily=pd.DataFrame(cell_rows, columns=CELL_COLUMNS),
        events=pd.DataFrame(event_rows, columns=EVENT_COLUMNS),
        stages=pd.DataFrame(stage_rows, columns=STAGE_COLUMNS),
    )
