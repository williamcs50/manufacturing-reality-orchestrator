"""Attribution on val: which system the transformer leans on for the slips it catches, and whether that's the root.

For each training seed it takes the val stages that had the ECO churn disturbance, slipped, and got flagged at
the 5% false alarm ceiling. It runs my integrated gradients and Captum's GradientShap on them from a baseline of
all zeros (the train mean, after normalizing), then reports:
- the share whose top system by integrated gradients is the true root, with a 95% bootstrap interval
- how often the two methods pick the same top system, and how closely their system shares correlate
- the week each system's attribution peaks, averaged over those stages
- the same root share and correlation after randomizing the model's weights, as a sanity check
Results get saved next to each run as attribution.json.

Run from the repo root, after scripts.train_transformer has trained seeds 0, 1 and 2: python -m scripts.attribution
"""
import json

import numpy as np
import torch
from captum.attr import GradientShap

from contracts.config import load
from evaluation.harness import bootstrap_ci, flag_threshold
from evaluation.runs import latest_run, load_trained_model, require_same_setup
from generator.config import EcoChurnDisturbance, GeneratorConfig
from generator.dataset import ROOT_SYSTEM
from generator.loader import config_fingerprint, load_split, normalize
from model.attribution import integrated_gradients, system_shares
from model.transformer import SlipTransformer

CONFIG = GeneratorConfig()
CEILING = load()["evaluation"]["false_alarm_ceiling"]
LEVEL = load()["evaluation"]["bootstrap_ci"]
TRAINING_SEEDS = load()["decisions"]["training_seeds"]
CHANNEL_SYSTEMS = [load()["channels"]["systems"][name] for name in load()["channels"]["model"]]
SYSTEMS = list(dict.fromkeys(CHANNEL_SYSTEMS))
ROOT = ROOT_SYSTEM[EcoChurnDisturbance]
STEPS = 50
SHAP_SAMPLES = 50
DAYS_PER_WEEK = 5
N_RESAMPLES = 2000
RANDOM_MODEL_SEED = 1234


def share_matrix(attributions: np.ndarray) -> np.ndarray:
    """System shares as an array of shape (stages, systems), in contract order."""
    shares = system_shares(attributions, CHANNEL_SYSTEMS)
    return np.stack([shares[system] for system in SYSTEMS], axis=1)


def top_is_root(shares: np.ndarray) -> np.ndarray:
    """1 for each stage whose biggest system share is the root's, else 0."""
    return (shares.argmax(axis=1) == SYSTEMS.index(ROOT)).astype(float)


def correlation(a: np.ndarray, b: np.ndarray) -> float:
    """Pearson correlation of two sets of system shares, over every stage and system."""
    return float(np.corrcoef(a.ravel(), b.ravel())[0, 1])


def weekly_peaks(attributions: np.ndarray) -> dict[str, int]:
    """The week, 1 to 12 with 12 the most recent, where each system's average absolute attribution peaks."""
    absolute = np.abs(attributions).mean(axis=0)
    weeks = absolute.reshape(-1, DAYS_PER_WEEK, absolute.shape[-1]).sum(axis=1)
    peaks = {}
    for system in SYSTEMS:
        columns = [i for i, name in enumerate(CHANNEL_SYSTEMS) if name == system]
        peaks[system] = int(weeks[:, columns].sum(axis=1).argmax()) + 1
    return peaks


def main() -> None:
    """Attributes the caught ECO churn slips for each seed, and checks the answer against a randomized model."""
    val = load_split("val", CONFIG)
    run_dirs = {seed: latest_run(seed) for seed in TRAINING_SEEDS}
    setups = {seed: json.loads((run_dir / "run.json").read_text())["metrics"] for seed, run_dir in run_dirs.items()}
    require_same_setup(setups, config_fingerprint(CONFIG))

    for seed in TRAINING_SEEDS:
        run_dir = run_dirs[seed]
        model, mean, sd = load_trained_model(run_dir)
        windows = torch.from_numpy(normalize(val.windows, mean, sd))
        with torch.no_grad():
            scores = model(windows).numpy()
        flagged = scores >= flag_threshold(scores[val.labels == 0], CEILING)
        chosen = flagged & (val.labels == 1) & val.disturbed
        x = windows[chosen]
        baseline = torch.zeros_like(x)

        ig = integrated_gradients(model, x, baseline, STEPS)
        with torch.no_grad():
            gap = (ig.sum(dim=(1, 2)) - (model(x) - model(baseline))).abs().max().item()
        torch.manual_seed(seed)
        np.random.seed(seed)
        shap = GradientShap(model).attribute(x, baselines=torch.zeros(1, *x.shape[1:]), n_samples=SHAP_SAMPLES)

        ig_shares, shap_shares = share_matrix(ig.numpy()), share_matrix(shap.detach().numpy())
        root_hits = top_is_root(ig_shares)
        low, high = bootstrap_ci(root_hits, np.mean, N_RESAMPLES, LEVEL, seed=0)
        same_top = float((ig_shares.argmax(axis=1) == shap_shares.argmax(axis=1)).mean())
        peaks = weekly_peaks(ig.numpy())

        torch.manual_seed(RANDOM_MODEL_SEED)
        random_model = SlipTransformer().eval()
        random_shares = share_matrix(integrated_gradients(random_model, x, baseline, STEPS).numpy())

        print(f"seed {seed}: {len(x)} caught ECO churn slips (of {int((val.labels * val.disturbed).sum())})")
        print(f"  completeness: largest gap between the attribution sum and the logit change {gap:.4f}")
        print(f"  top system is {ROOT}: {root_hits.mean():.1%} ({low:.1%} to {high:.1%})")
        for system in SYSTEMS:
            share = (ig_shares.argmax(axis=1) == SYSTEMS.index(system)).mean()
            average = ig_shares[:, SYSTEMS.index(system)].mean()
            print(f"    {system} on top for {share:.1%}, average share {average:.1%}")
        print(
            f"  GradientShap picks the same top system for {same_top:.1%}, "
            f"share correlation {correlation(ig_shares, shap_shares):.2f}"
        )
        print(f"  peak week (12 is the most recent): {', '.join(f'{s} {w}' for s, w in peaks.items())}")
        print(
            f"  randomized weights: top system is {ROOT} for {top_is_root(random_shares).mean():.1%}, "
            f"share correlation with the trained model {correlation(ig_shares, random_shares):.2f}"
        )

        (run_dir / "attribution.json").write_text(
            json.dumps(
                {
                    "stages": int(len(x)),
                    "completeness_gap": gap,
                    "top_is_root": float(root_hits.mean()),
                    "top_is_root_interval": [low, high],
                    "average_shares": {s: float(ig_shares[:, i].mean()) for i, s in enumerate(SYSTEMS)},
                    "same_top_as_gradient_shap": same_top,
                    "share_correlation_with_gradient_shap": correlation(ig_shares, shap_shares),
                    "peak_week": peaks,
                    "randomized_top_is_root": float(top_is_root(random_shares).mean()),
                    "randomized_share_correlation": correlation(ig_shares, random_shares),
                },
                indent=2,
            )
        )
        print(f"  saved to {run_dir / 'attribution.json'}")


if __name__ == "__main__":
    main()
