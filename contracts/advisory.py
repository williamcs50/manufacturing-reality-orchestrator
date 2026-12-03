"""The Advisory: the one output record shared by model, gate, cost alignment, eval harness and interface."""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass


@dataclass
class Advisory:
    """One flagged stage, as the system reports it to a planner.

    attribution_by_system maps method to system to share, for example
    {"integrated_gradients": {"Teamcenter": 0.5, "D365": 0.3, "Opcenter": 0.2}}.
    zone_inferred_affected is drawn as inferred, not observed.
    description uses correlational wording only, never causal.
    inferred_slip_window is (low, high) working days late, and is an estimate.
    """

    stage_id: str
    rank: int
    p_calibrated: float
    attribution_by_system: dict[str, dict[str, float]]
    gate_passed: bool
    gate_evidence: list[str]
    cost_effects: list[dict[str, str | float]]
    zones_read_from: list[str]
    zone_inferred_affected: str
    look_here: str
    description: str
    inferred_slip_window: tuple[int, int]

    def to_json(self) -> str:
        """The record as a JSON string."""
        return json.dumps(asdict(self))

    @classmethod
    def from_json(cls, s: str) -> Advisory:
        """Rebuilds a record from to_json, turning the slip window back into a tuple."""
        d = json.loads(s)
        d["inferred_slip_window"] = tuple(d["inferred_slip_window"])
        return cls(**d)
