# Manufacturing Reality Orchestrator

An advisory system that reads four manufacturing planning systems together: Teamcenter (product lifecycle management), Dynamics 365 (enterprise resource and material planning), Opcenter (manufacturing execution) and Epsilon3 (procedures). It flags build stages that are starting to look like stages that later slipped, before any single system crosses a limit.

> **Work in progress.** The transformer is trained, calibrated and explained, and the gate and cost alignment are built, but it didn't beat the dashboard by enough to count (see [where things stand](#where-things-stand)). Day by day progress is in the [build log](docs/build-log.md).

## The problem

Material planning software assumes production repeats: a stable bill of materials, known lead times, and enough volume that variation averages out. A low volume rocket line breaks all three. The plan keeps drifting while still looking precise.

The early signs of a slip are spread across systems that don't talk to each other, and each one looks harmless on its own:

- supplier receipts getting a little less consistent (Dynamics 365)
- cycle time creeping up a few percent (Opcenter)
- more engineering changes than usual (Teamcenter)
- a requalification (Epsilon3)

The signal is all of these together, in order, spaced out in time. A dashboard that watches one system at a time can't see it, because nothing crosses a threshold.

## The approach

| Piece | Kind of work | What it does | Status |
| --- | --- | --- | --- |
| Transformer | Learned | Reads each stage's history as one sequence (Dynamics 365 receipts, Opcenter flow, Teamcenter engineering change churn) and predicts whether the stage will slip | Built and trained |
| Temperature scaling | Learned, after training | Makes the confidence mean something: of stages flagged at 64%, about 64% should actually slip | Built, checked on validation |
| Integrated gradients and GradientShap | Computed from the trained model | Show which inputs the prediction leaned on. This is importance, not cause | Built, checked on validation |
| Corroboration gate | Deterministic | Only passes a flag if an Epsilon3 requalification, which the model never sees, lands in the same window | Built, checked on validation |
| Cost alignment | Deterministic | Matches a predicted slip with cost rising at a cell whose own flow looks healthy | Built, checked on validation |
| Advisory queue and interface | Deterministic | A ranked list of hypotheses, shown on a 3D model of the floor | Prototype only |

The system only advises. It never acts, and the existing planning tools keep full control of the schedule.

## What has to be proven first

The system has to catch more slips than a dashboard that watches each system separately, on the same data, at a **false alarm ceiling set in advance**, on a **test split that's opened once**. If it can't beat the screens it claims to beat, nothing else about it matters.

All the data is synthetic. It comes from a process model of the four systems, with one disturbance injected at the root and everything downstream coming from the model's own couplings. A second disturbance that works differently is held out, to check whether the detector learned something real or just a quirk of the generator.

## Where things stand

**Gate 1 didn't pass.** On the validation split (2,000 stages, 155 of them slipped), with both methods flagging 5% of the stages that didn't slip:

| Method | Slips caught |
| --- | --- |
| Single system dashboard | 34.2% |
| Transformer, seed 0 | 37.4% |
| Transformer, seed 1 | 41.9% |
| Transformer, seed 2 | 41.3% |

The transformer is ahead on every seed, by 3 to 8 points, but the paired bootstrap interval of the difference still dips below 0 on all three, so it doesn't count as a win under the [preregistration](docs/preregistration.md). I tried one logged fix, dropout and weight decay, and it didn't help: recall moved by about as much as the seeds already differ from each other. So I stopped there rather than keep tuning on the validation split, which would make any later pass hard to trust. Gate 1 is reported as failed, the model without dropout is the one carried forward, and the test split still opens only once.

**Calibration works on validation.** The weighted loss makes the raw scores far too high (an average prediction of 29 to 38% when 7.8% actually slipped). After undoing that shift and fitting one temperature on the calibration split, expected calibration error on validation is 0.014 to 0.027 across the three seeds, under the 0.05 bar. Ranking doesn't change, so recall stays the same. The bar that counts gets checked on the test split.

**Attribution mostly doesn't point at the root, and the ablations say that's real.** For the engineering change slips the transformer catches, Teamcenter (the true root) comes out on top for only 9 to 34% of them, and Opcenter for the rest. A model with random weights never puts Teamcenter on top, so the attributions reflect what the model learned. Scrambling each system's channels confirms it: losing Opcenter costs 7.5 points of recall on every seed, losing Teamcenter costs 3.4, and losing Dynamics 365 costs nothing. The model leans on the downstream symptoms more than on the root.

**What the ablations show.** Recall falls steadily with fewer slipped stages to learn from: 23% with 10, 28% with 30 and 32% with 100, against 40% with all 857, so pretraining is worth trying after v1. Shuffling each window's days costs 4.9 points on average, but one seed went up while the other two fell about 9, so order helps somewhat and not reliably. The full table is in the [build log](docs/build-log.md).

**The gate barely helps, and cost alignment works.** The corroboration gate's window, picked on validation by a rule set in advance, is 5 days. It raises the share of flags that actually slip from 40% to 45%, but only by dropping about half the caught slips, because false alarms have the same requalifications as real hits. Cost alignment finds cost running high at a cell whose own flow looks healthy on 28 to 33% of caught slips, against 1.6% of stages that didn't slip, and 91% of the cells it names really were affected, mostly assembly.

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

This takes about a minute. You should see everything pass, plus 1 known failure (`xfail`) that's explained in the build log.

**5. Reproduce the results so far (optional)**

```bash
python -m scripts.train_transformer 0 1 2
python -m scripts.gate1
python -m scripts.calibrate
python -m scripts.attribution
python -m scripts.ablations
python -m scripts.gate_window
python -m scripts.cost_alignment
```

The first command simulates the training and validation data, then trains one model per seed. Building the data takes about 15 minutes the first time, and it's cached in `runs/data/` after that, so later runs only take a few minutes. A regular laptop CPU is enough, no GPU needed. The second prints the Gate 1 table above. The third builds the calibration split (a few more minutes the first time), fits a temperature for each seed and prints calibration error before and after. The fourth prints the attribution results. The fifth trains 21 more models for the ablations, which takes about 40 minutes. The last two pick the gate's window and report cost alignment, after building each validation stage's requalifications and cell costs, which takes a few minutes the first time. Everything is seeded, so you should get the same numbers.

To look at the data itself, `python -m scripts.d6_diagnostics` prints each split's slip rate and how every channel differs between stages that slipped and stages that didn't.

## Repository layout

```
contracts/     frozen contracts (contracts.toml), the config loader and the Advisory output record
generator/     the four system process model, both disturbances, labels and the locked split loader
model/         attention, the transformer and its training loop, calibration, attribution and the ablation transforms
gate/          the corroboration gate and cost alignment
evaluation/    run records, control limits, the evaluation harness and the dashboard baseline
ui/            Three.js interface (the prototype moves here, real advisories Dec 11)
tests/         one test file per module, from the contracts up to the gate and cost alignment
scripts/       training, Gate 1, calibration, attribution, ablations, the gate, cost alignment, and diagnostics that print the numbers quoted in the docs
runs/          one folder per training and ablation run, plus the gate's chosen window. Weights and data stay local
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
- [x] Attention and the transformer written by hand, trained on 3 seeds
- [ ] Gate 1: beat the dashboard on validation (didn't pass, reported as failed)
- [ ] Calibration, corroboration gate, cost alignment (all done on validation)
- [ ] Attribution checked against the generator's ground truth (done on validation: it mostly points at Opcenter, not the root)
- [ ] Ablations (done on validation), the single test run, and real outputs in the interface

## Links

- [Design rationale](docs/design-rationale.md)
- [Two week build plan](docs/two-week-plan.md)
- [Architecture and decision log](docs/architecture.md)
- [Build log](docs/build-log.md)
- [Data dictionary](docs/data-dictionary.md)
- [Preregistration](docs/preregistration.md)
- [Case study](https://williamopyrchal.com/mro_case_study_page)
- [Manufacturing Systems walkthrough](https://williamopyrchal.com/manufacturing_systems_walkthrough), the domain background this project builds on
