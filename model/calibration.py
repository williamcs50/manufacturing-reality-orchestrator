"""Temperature scaling for the slip transformer, after undoing the shift pos_weight puts on its logits."""
import numpy as np

N_BINS = 10
TEMPERATURE_RANGE = (0.1, 10.0)
TEMPERATURE_GRID_POINTS = 500


def remove_pos_weight_shift(logits: np.ndarray, pos_weight: float) -> np.ndarray:
    """Subtracts log(pos_weight), the amount the weighted loss pushed every logit up."""
    if not pos_weight > 0:
        raise ValueError(f"pos_weight must be positive, got {pos_weight}")

    z = np.asarray(logits, dtype=np.float64)

    return z - np.log(pos_weight)


def fit_temperature(logits: np.ndarray, labels: np.ndarray) -> float:
    """The temperature with the lowest unweighted cross entropy, searched over a grid of values."""
    z = np.asarray(logits, dtype=np.float64)
    y = np.asarray(labels, dtype=np.float64)

    if z.shape != y.shape:
        raise ValueError(f"logits {z.shape} and labels {y.shape} differ in shape")

    temperatures = np.exp(np.linspace(*np.log(TEMPERATURE_RANGE), TEMPERATURE_GRID_POINTS))

    losses = np.empty_like(temperatures)

    for i, t in enumerate(temperatures):
        scaled = z / t
        losses[i] = np.mean(np.logaddexp(0.0, scaled) - y * scaled)

    return float(temperatures[np.argmin(losses)])


def calibrated_probabilities(logits: np.ndarray, pos_weight: float, temperature: float) -> np.ndarray:
    """The calibrated probabilities, sigmoid((logits minus log(pos_weight)) / temperature)."""
    if not temperature > 0:
        raise ValueError(f"temperature must be positive, got {temperature}")

    shifted = remove_pos_weight_shift(logits, pos_weight)
    scaled = shifted / temperature
    return 1.0 / (1.0 + np.exp(-scaled))


def expected_calibration_error(probabilities: np.ndarray, labels: np.ndarray, n_bins: int = N_BINS) -> float:
    """The gap between predicted and actual slip rates, averaged over equal width bins and weighted by bin size."""
    p = np.asarray(probabilities, dtype=np.float64)
    y = np.asarray(labels, dtype=np.float64)

    if p.shape != y.shape:
        raise ValueError(f"probabilities {p.shape} and labels {y.shape} differ in shape")

    bins = np.minimum((p * n_bins).astype(int), n_bins - 1)

    total = 0.0
    for k in range(n_bins):
        in_bin = bins == k

        if not in_bin.any():
            continue

        total += in_bin.mean() * abs(p[in_bin].mean() - y[in_bin].mean())

    return float(total)
