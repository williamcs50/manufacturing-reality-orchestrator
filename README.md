# Manufacturing Reality Orchestrator

An advisory system that reads four manufacturing planning systems together, Teamcenter (PLM), Dynamics 365 (ERP/MRP), Opcenter (MES) and Epsilon3 (procedures), to flag build stages that are developing the cross-system pattern of stages that later slipped, before any single system crosses a limit.

> **Status (Dec 1, 2026): repo skeleton and frozen contracts.** The design rationale, two-week build plan, frozen contracts and their tests are in place. The generator, model and interface are not built yet. No model has been trained and there are no results yet. Everything below marked *planned* is not built. This README is updated as each piece lands.

## The problem

Material planning software assumes production that repeats: a stable bill of materials, known lead times, and enough volume for variance to average out. A low-volume rocket line breaks all three. The plan degrades continuously while still looking precise.

The evidence of a coming slip is spread across systems that don't talk to each other, and each piece is unremarkable on its own:

- supplier receipts scattering a little (Dynamics 365)
- cycle time creeping a few percent (Opcenter)
- elevated engineering change churn (Teamcenter)
- a requalification (Epsilon3)

The signal is the conjunction, in order, with meaningful spacing in time. A per-system dashboard can't see it because nothing crosses a threshold.

## The approach (planned)

| Piece | Kind of work | What it does |
| --- | --- | --- |
| Transformer | Learned | Reads each stage's history as one multivariate sequence (Dynamics 365 receipts, Opcenter flow, Teamcenter ECO churn) and predicts whether the stage will slip |
| Temperature scaling | Learned (post-hoc) | Makes the stated confidence mean something: of stages flagged at 64%, about 64% should slip |
| Integrated gradients and GradientShap | Computed from the trained model | Show which inputs the prediction leaned on. This is importance, not cause |
| Corroboration gate | Deterministic | Passes a flag only if an Epsilon3 requalification, which the model never sees, falls in the same window |
| Cost alignment | Deterministic | Lines a predicted slip up with cost rising at a cell whose own flow looks healthy |
| Advisory queue and interface | Deterministic | A ranked list of hypotheses, mapped onto a 3D model of the floor |

The system advises; it does not act. The existing planning stack keeps all authority over the schedule.

## What has to be proven first

Hit rate at a **pre-registered false-alarm ceiling**, on a **test split touched once**, against a **per-system dashboard baseline** on the same data. If the system can't beat the screens it claims to beat, nothing else about it matters.

All data is synthetic: a process model of the four systems with one disturbance injected at the root, where the downstream effects come from the model's own couplings. A second, structurally different disturbance is held out to test whether the detector learned the world or a quirk of the generator.

## Floor commitments

1. Catch cross-system, sub-threshold disturbances that per-system dashboards miss on the same data.
2. Train, validation, calibration and test data are generated separately and kept disjoint; test is touched once; labels never reach the model.
3. Attribution shows importance, not cause, and the output says so.
4. The system advises; it does not act.
5. The advisory is legible and honest; it never reads as a stronger claim than it is.

## Setup

Requires Python 3.13.

**1. Clone the repo**

```bash
git clone https://github.com/williamcs50/manufacturing-reality-orchestrator.git
cd manufacturing-reality-orchestrator
```

**2. Create and activate a virtual environment**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

On Windows, activate with `.venv\Scripts\activate` instead.

**3. Install the dependencies**

```bash
pip install -r requirements.txt
```

**4. Run the tests**

```bash
pytest -q
```

All tests should pass.

## Repository layout

```
contracts/     frozen contracts (contracts.toml), config loader and the Advisory output record
generator/     four-system process model (planned, Dec 2–3)
model/         transformer, calibration and attribution (planned, Dec 7–9)
gate/          corroboration gate and cost alignment (planned, Dec 8)
evaluation/    run records; eval harness and baselines (planned, Dec 4)
ui/            Three.js interface (prototype moves here; real advisories Dec 11)
tests/         contract tests
runs/          one folder per run: contracts, seed and metrics
docs/
  design-rationale.md    what was decided, what was rejected, and why
  two-week-plan.md       the two-week build plan and requirement map
  architecture.md        frozen contracts and the dated decision log
  build-log.md           one entry per day: built, decided, expected vs actual, learned
  data-dictionary.md     every signal, its system, and who may read it
  preregistration.md     how results will be judged, written before any exist
```

## Frozen contracts

Every module reads one config, [`contracts/contracts.toml`](contracts/contracts.toml), frozen on Dec 1, 2026. In short:

- **Model inputs:** six daily channels over a 60-working-day window: Dynamics 365 receipt lateness and variance, Opcenter dwell, cycle time and WIP, and Teamcenter ECO churn
- **Gate only:** Epsilon3 requalifications. **Cost alignment only:** daily cost per cell. **Eval only:** the labels. None of these reach the model
- **The question:** at 21 working days before planned completion, will the stage finish more than 5 working days late?
- **The bar:** recall at a 5% false-alarm ceiling, with 95% bootstrap confidence intervals
- **Splits:** disjoint seed ranges for train, val, calibrate and test; test is opened once

The full table and every decision, with its date and reason, are in [docs/architecture.md](docs/architecture.md). `pytest` checks that the contracts hold.

## Roadmap: two-week build (Nov 30 to Dec 12, 2026)

- [x] Frozen contracts, repo skeleton, CI
- [ ] Four-system generator with disjoint splits and a sealed second disturbance
- [ ] Per-system dashboard baseline and evaluation harness
- [ ] Transformer, calibration, corroboration gate, cost alignment
- [ ] Attribution checked against the generator's ground truth
- [ ] Ablations, the single test run, and real outputs in the interface

## Links

- [Design rationale](docs/design-rationale.md)
- [Two-week build plan](docs/two-week-plan.md)
- [Architecture and decision log](docs/architecture.md)
- [Build log](docs/build-log.md)
- [Data dictionary](docs/data-dictionary.md)
- [Pre-registration](docs/preregistration.md)
- [Case study](https://williamopyrchal.com/mro_case_study_page)
- [Manufacturing Systems walkthrough](https://williamopyrchal.com/manufacturing_systems_walkthrough), the domain background this project builds on
