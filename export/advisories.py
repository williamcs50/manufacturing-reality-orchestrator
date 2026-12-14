"""Builds the pieces of an Advisory from the test run's results, and checks a finished one is filled in and honest."""
import math
import re
from dataclasses import fields

import numpy as np

from contracts.advisory import Advisory
from contracts.config import load
from gate.cost_alignment import CostBaseline
from generator.config import GeneratorConfig

CHANNELS = load()["channels"]["model"]
CHANNEL_SYSTEMS = load()["channels"]["systems"]
CONFIG = GeneratorConfig()
FAMILY = CONFIG.critical_family
CELL_NAMES = ("receiving", "machining", "heat treat", "assembly")
MILL, ASSEMBLY = CELL_NAMES[CONFIG.mill_cell], CELL_NAMES[CONFIG.n_cells - 1]
ZONES_READ_FROM = [CELL_NAMES[0], MILL, ASSEMBLY]
PLACES = {
    "eco_churn": f"{CHANNEL_SYSTEMS['eco_churn']}: engineering changes on family {FAMILY}",
    "receipt_lateness": f"{CHANNEL_SYSTEMS['receipt_lateness']}: family {FAMILY} receipts from its supplier",
    "receipt_variance": f"{CHANNEL_SYSTEMS['receipt_variance']}: family {FAMILY} receipts from its supplier",
    "dwell": f"{CHANNEL_SYSTEMS['dwell']} at {MILL}: dwell and cycle time",
    "cycle_time": f"{CHANNEL_SYSTEMS['cycle_time']} at {MILL}: dwell and cycle time",
    "wip": f"{CHANNEL_SYSTEMS['wip']} at {ASSEMBLY}: work in progress",
}
MIDDLE_HALF = [25, 75]
CAUSAL_WORDS = re.compile(r"\b(caus\w*|because|due to|led to|leads? to|drove|drives?|driven)\b", re.IGNORECASE)


def slip_window(
    probability: float, calibrate_probabilities: np.ndarray, calibrate_slip_sizes: np.ndarray, k: int
) -> tuple[int, int]:
    """The middle half of slip sizes among the k slipped calibrate stages closest to this stage's probability.

    It's an estimate of how late the stage would be if it slips, in working days, rounded outward.
    """
    calibrate_probabilities = np.asarray(calibrate_probabilities, dtype=float)
    calibrate_slip_sizes = np.asarray(calibrate_slip_sizes, dtype=float)

    if calibrate_probabilities.shape != calibrate_slip_sizes.shape:
        raise ValueError("calibrate_probabilities and calibrate_slip_sizes must be the same length")

    if k > len(calibrate_probabilities):
        raise ValueError(f"k is {k}, but only {len(calibrate_probabilities)} slipped calibrate stages were given")

    closest = np.argsort(np.abs(calibrate_probabilities - probability), kind="stable")[:k]
    low, high = np.percentile(calibrate_slip_sizes[closest], MIDDLE_HALF)
    return int(np.floor(low)), int(np.ceil(high))


def high_cost_day_share(
    cell_cost: np.ndarray, baseline: CostBaseline, window_days: int, sd_above: float
) -> np.ndarray:
    """Per stage and cell, the share of the last window_days days with cost over sd_above standard deviations high.

    It's the same high day rule cost alignment uses, kept as a share so the advisory can say how often.
    """
    high = cell_cost[:, -window_days:] > baseline.cost_mean + sd_above * baseline.cost_sd
    return high.mean(axis=1)


def cost_effect_entries(effects: np.ndarray, high_day_share: np.ndarray) -> list[dict[str, str | float]]:
    """One stage's cost effects as named cells with their high day share, highest first, or an explicit none."""
    order = [cell for cell in np.argsort(-high_day_share, kind="stable") if effects[cell]]
    if not order:
        return [{"cell": "none", "high_cost_day_share": 0.0}]
    return [{"cell": CELL_NAMES[cell], "high_cost_day_share": float(high_day_share[cell])} for cell in order]


def inferred_zone(effects: np.ndarray, high_day_share: np.ndarray) -> str:
    """The cell with a cost effect and the most high cost days, the later cell on a tie, or else assembly.

    Assembly is the fallback because it's where a short family leaves a slipping stage waiting.
    """
    if not effects.any():
        return CELL_NAMES[-1]
    best_share = high_day_share[effects].max()
    return CELL_NAMES[max(cell for cell in np.flatnonzero(effects) if high_day_share[cell] == best_share)]


def gate_evidence(requalifications: np.ndarray, window_days: int) -> list[str]:
    """One sentence per day in the gate's window with a critical family requalification, newest first, or a none."""
    sentences = []
    for days_back in range(window_days):
        count = int(requalifications[-1 - days_back])
        if count == 0:
            continue
        noun = "requalification" if count == 1 else "requalifications"
        when = " on the prediction day" if days_back == 0 else f", {days_back} working days before the prediction day"
        sentences.append(f"{count} Epsilon3 {noun} on family {FAMILY}{when}")
    return sentences or [f"No Epsilon3 requalification on family {FAMILY} in the last {window_days} working days"]


def look_here(channel: str) -> str:
    """Where to look for a model channel, starting with the system it comes from."""
    return PLACES[channel]


def top_channel_in(channel_attribution: np.ndarray, system: str) -> str:
    """The channel with the most attribution among one system's channels, so the place to look matches the system.

    channel_attribution is one stage's absolute attribution per model channel, in contract order.
    """
    own = [i for i, channel in enumerate(CHANNELS) if CHANNEL_SYSTEMS[channel] == system]
    if not own:
        raise ValueError(f"the model reads no channel from {system}")
    return CHANNELS[max(own, key=lambda i: channel_attribution[i])]


def uses_causal_words(text: str) -> bool:
    """True if the text says one thing caused another, which an advisory must never claim."""
    return CAUSAL_WORDS.search(text) is not None


def describe(
    probability: float, top_system: str, top_share: float, gate_passed: bool, cost_cell: str | None
) -> str:
    """The advisory's sentence, in correlational wording only: what moved together, and how often it slipped."""
    sentences = [
        f"Stages showing this pattern slipped about {probability:.0%} of the time.",
        f"{top_system} signals carried {top_share:.0%} of the attribution for this flag.",
    ]
    if cost_cell is not None:
        sentences.append(f"Cost ran high at {cost_cell} while its own flow stayed inside its limits.")
    if gate_passed:
        sentences.append(f"A requalification on family {FAMILY} landed in the same window.")
    else:
        sentences.append(f"No requalification on family {FAMILY} landed in the same window.")
    return " ".join(sentences)


def missing_fields(advisory: Advisory) -> list[str]:
    """Every field that's None, an empty string, an empty list or dict, or NaN. A False gate counts as filled."""
    missing = []
    for field in fields(advisory):
        value = getattr(advisory, field.name)
        empty = isinstance(value, (str, list, dict, tuple)) and len(value) == 0
        not_a_number = isinstance(value, float) and math.isnan(value)
        if value is None or empty or not_a_number:
            missing.append(field.name)
    return missing


def forms_before_limits(model_first: np.ndarray, dashboard_first: np.ndarray) -> np.ndarray:
    """True for each stage the model flagged on an earlier day than the dashboard, or when the dashboard never did."""
    model_first = np.asarray(model_first, dtype=float)
    dashboard_first = np.asarray(dashboard_first, dtype=float)
    flagged = ~np.isnan(model_first)
    return flagged & (np.isnan(dashboard_first) | (model_first < np.nan_to_num(dashboard_first, nan=np.inf)))
