# Manufacturing Reality Orchestrator

An advisory system that reads four manufacturing planning systems together: Teamcenter (product lifecycle management), Dynamics 365 (enterprise resource and material planning), Opcenter (manufacturing execution) and Epsilon3 (procedures). It flags build stages that are starting to look like stages that later slipped, before any single system crosses a limit.

> **Work in progress.** No model has been trained yet. Progress is tracked in the [build log](docs/build-log.md).

## The problem

Material planning software assumes production repeats: a stable bill of materials, known lead times, and enough volume that variation averages out. A low volume rocket line breaks all three. The plan keeps drifting while still looking precise.

The early signs of a slip are spread across systems that don't talk to each other, and each one looks harmless on its own:

- supplier receipts getting a little less consistent (Dynamics 365)
- cycle time creeping up a few percent (Opcenter)
- more engineering changes than usual (Teamcenter)
- a requalification (Epsilon3)

The signal is all of these together, in order, spaced out in time. A dashboard that watches one system at a time can't see it, because nothing crosses a threshold.

## The approach (planned)

| Piece | Kind of work | What it does |
| --- | --- | --- |
| Transformer | Learned | Reads each stage's history as one sequence (Dynamics 365 receipts, Opcenter flow, Teamcenter engineering change churn) and predicts whether the stage will slip |
| Temperature scaling | Learned, after training | Makes the confidence mean something: of stages flagged at 64%, about 64% should actually slip |
| Integrated gradients and GradientShap | Computed from the trained model | Show which inputs the prediction leaned on. This is importance, not cause |
| Corroboration gate | Deterministic | Only passes a flag if an Epsilon3 requalification, which the model never sees, lands in the same window |
| Cost alignment | Deterministic | Matches a predicted slip with cost rising at a cell whose own flow looks healthy |
| Advisory queue and interface | Deterministic | A ranked list of hypotheses, shown on a 3D model of the floor |

The system only advises. It never acts, and the existing planning tools keep full control of the schedule.

## What has to be proven first

The system has to catch more slips than a dashboard that watches each system separately, on the same data, at a **false alarm ceiling set in advance**, on a **test split that's opened once**. If it can't beat the screens it claims to beat, nothing else about it matters.

All the data is synthetic. It comes from a process model of the four systems, with one disturbance injected at the root and everything downstream coming from the model's own couplings. A second disturbance that works differently is held out, to check whether the detector learned something real or just a quirk of the generator.

## Floor commitments

1. Catch disturbances that span systems and stay under every single system's threshold, which dashboards miss on the same data.
2. Train, validation, calibration and test data are generated separately and never overlap. Test gets opened once, and labels never reach the model.
3. Attribution shows importance, not cause, and the output says so.
4. The system advises. It never acts.
5. The advisory is clear and honest, and never sounds more certain than it is.

## Setup

You'll need Python 3.13.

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

On Windows, activate it with `.venv\Scripts\activate` instead.

**3. Install the dependencies**

```bash
pip install -r requirements.txt
```

**4. Run the tests**

```bash
pytest -q
```

## Repository layout

```
contracts/     frozen contracts (contracts.toml), the config loader and the Advisory output record
generator/     the four system process model, both disturbances, labels and the locked split loader
model/         transformer, calibration and attribution (planned, Dec 7 to 9)
gate/          corroboration gate and cost alignment (planned, Dec 8)
evaluation/    run records, control limits, the evaluation harness and the dashboard baseline
ui/            Three.js interface (the prototype moves here, real advisories Dec 11)
tests/         contract, generator, disturbance, label, split, harness and dashboard tests
scripts/       diagnostics that print the numbers behind the tests
runs/          one folder per run, with the contracts, seed and metrics
docs/
  design-rationale.md    what I decided, what I rejected, and why
  two-week-plan.md       the day by day build plan and the requirement map
  architecture.md        frozen contracts and the dated decision log
  build-log.md           one entry per day: built, decided, expected vs actual, learned
  data-dictionary.md     every signal, which system it comes from, and who's allowed to read it
  preregistration.md     how results will be judged, frozen Dec 4 before any model exists
```

## Frozen contracts

Every module reads one config, [`contracts/contracts.toml`](contracts/contracts.toml), frozen on Dec 1, 2026. The short version:

- **Model inputs:** six daily channels over a 60 working day window. That's Dynamics 365 receipt lateness and variance, Opcenter dwell, cycle time and work in progress, and Teamcenter engineering change churn
- **Kept from the model:** Epsilon3 requalifications only go to the gate, daily cost per cell only goes to cost alignment, and the labels are only used for evaluation
- **The question:** 21 working days before a stage's planned completion, will it finish more than 5 working days late?
- **The bar:** recall at a 5% false alarm ceiling, with 95% bootstrap confidence intervals
- **Splits:** separate seed ranges for train, val, calibrate and test, and test gets opened once

The full table, plus every decision with its date and reason, is in [docs/architecture.md](docs/architecture.md). `pytest` checks that the contracts hold.

## Roadmap: two week build (Nov 30 to Dec 12, 2026)

- [x] Frozen contracts, repo skeleton, GitHub Actions
- [x] Four system generator with separate splits and a sealed second disturbance
- [x] Single system dashboard baseline and evaluation harness, with the preregistration frozen (the logistic baseline is still to come)
- [ ] Transformer, calibration, corroboration gate, cost alignment
- [ ] Attribution checked against the generator's ground truth
- [ ] Ablations, the single test run, and real outputs in the interface

## Links

- [Design rationale](docs/design-rationale.md)
- [Two week build plan](docs/two-week-plan.md)
- [Architecture and decision log](docs/architecture.md)
- [Build log](docs/build-log.md)
- [Data dictionary](docs/data-dictionary.md)
- [Preregistration](docs/preregistration.md)
- [Case study](https://williamopyrchal.com/mro_case_study_page)
- [Manufacturing Systems walkthrough](https://williamopyrchal.com/manufacturing_systems_walkthrough), the domain background this project builds on
