"""The Advisory: the one output record shared by model, gate, cost alignment, eval harness and interface."""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass


@dataclass
class Advisory:
    stage_id: str
    rank: int
    p_calibrated: float
    attribution_by_system: dict[str, dict[str, float]]  # method -> system -> share
    gate_passed: bool
    gate_evidence: list[str]
    cost_effects: list[dict]
    zones_read_from: list[str]
    zone_inferred_affected: str                          # drawn as inferred, not observed
    look_here: str
    description: str                                     # correlational wording only
    inferred_slip_window: tuple[int, int]                # working days late; an estimate

    def to_json(self) -> str:
        return json.dumps(asdict(self))

    @classmethod
    def from_json(cls, s: str) -> Advisory:
        d = json.loads(s)
        d["inferred_slip_window"] = tuple(d["inferred_slip_window"])
        return cls(**d)
