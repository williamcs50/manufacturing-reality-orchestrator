"""Turns a saved test run's results into the final test table, in the same markdown the build log uses."""
from typing import Any

COPY_NAMES = {"eco_churn": "ECO churn", "supplier": "Supplier capacity"}
METHOD_HEADER = [
    "| Method | Recall | False alarms | Lead time | Calibration error | Root match | Minus dashboard |",
    "| --- | --- | --- | --- | --- | --- | --- |",
]
GATE_HEADER = [
    "| Copy | Seed | Without the gate | With the gate | Caught slips it keeps |",
    "| --- | --- | --- | --- | --- |",
]


def percent(share: float) -> str:
    """A share as a percentage with one decimal."""
    return f"{share * 100:.1f}%"


def with_interval(result: dict[str, float]) -> str:
    """A share and its 95% interval, like 43.6% (36.0 to 50.6)."""
    return f"{percent(result['value'])} ({result['low'] * 100:.1f} to {result['high'] * 100:.1f})"


def points(result: dict[str, float]) -> str:
    """A difference in percentage points and its interval, with signs, like +11.6 (+4.1 to +19.2)."""
    return f"{result['value'] * 100:+.1f} ({result['low'] * 100:+.1f} to {result['high'] * 100:+.1f})"


def baseline_row(name: str, method: dict[str, Any]) -> str:
    """A baseline's row: recall, false alarms and lead time, with the transformer only columns left empty."""
    return (
        f"| {name} | {with_interval(method['recall'])} | {percent(method['false_alarms'])} "
        f"| {method['lead_days']['value']:g} days | | | |"
    )


def transformer_row(seed: str, result: dict[str, Any]) -> str:
    """One transformer seed's row, with every column filled."""
    versus = result["minus_dashboard"]
    attribution = result["attribution"]
    verdict = "passes" if versus["passes"] else "does not pass"
    return (
        f"| Transformer, seed {seed} | {with_interval(result['recall'])} | {percent(result['false_alarms'])} "
        f"| {result['lead_days']['value']:g} days | {result['calibration_error']['value']:.3f} "
        f"| {percent(attribution['top_is_root']['value'])} of {attribution['stages']} | {points(versus)}, {verdict} |"
    )


def final_tables(results: dict[str, Any]) -> str:
    """The final test table for every copy, then the gate table, as the build log shows them."""
    lines = []
    for copy, result in results.items():
        lines += [f"{COPY_NAMES[copy]}, {result['slipped']} slipped:", "", *METHOD_HEADER]
        lines.append(baseline_row("Dashboard", result["dashboard"]))
        lines.append(baseline_row("Logistic regression", result["logistic"]))
        lines += [transformer_row(seed, seed_result) for seed, seed_result in result["seeds"].items()]
        lines.append("")
    lines += GATE_HEADER
    for copy, result in results.items():
        for seed, seed_result in result["seeds"].items():
            gate = seed_result["gate"]
            lines.append(
                f"| {COPY_NAMES[copy]} | {seed} | {percent(gate['hit_rate_without'])} "
                f"| {percent(gate['hit_rate_with'])} | {percent(gate['caught_slips_kept'])} |"
            )
    return "\n".join(lines)
