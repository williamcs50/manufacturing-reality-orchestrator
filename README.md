# Manufacturing Reality Orchestrator

An advisory system that reads four manufacturing planning systems together: Teamcenter (product lifecycle management), Dynamics 365 (enterprise resource and material planning), Opcenter (manufacturing execution) and Epsilon3 (procedures). It flags build stages that are starting to look like stages that later slipped, before any single system crosses a limit.

> **The one test run is done.** The transformer beat the dashboard on the test split on all 3 seeds, after missing on validation, and a plain logistic regression tied it on the disturbance it trained on (see [where things stand](#where-things-stand)). Wiring the real advisories into the interface is still to come. Day by day progress is in the [build log](docs/build-log.md).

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
| Transformer | Learned | Reads each stage's history as one sequence (Dynamics 365 receipts, Opcenter flow, Teamcenter engineering change churn) and predicts whether the stage will slip | Built, checked on test |
| Temperature scaling | Learned, after training | Makes the confidence mean something: of stages flagged at 64%, about 64% should actually slip | Built, checked on test |
| Integrated gradients and GradientShap | Computed from the trained model | Show which inputs the prediction leaned on. This is importance, not cause | Built, checked on test |
| Corroboration gate | Deterministic | Only passes a flag if an Epsilon3 requalification, which the model never sees, lands in the same window | Built, checked on test |
| Cost alignment | Deterministic | Matches a predicted slip with cost rising at a cell whose own flow looks healthy | Built, checked on test |
| Advisory queue and interface | Deterministic | A ranked list of hypotheses, shown on a 3D model of the floor | Advisories exported from the test run and checked, interface still to come |

The system only advises. It never acts, and the existing planning tools keep full control of the schedule.

## What has to be proven first

The system has to catch more slips than a dashboard that watches each system separately, on the same data, at a **false alarm ceiling set in advance**, on a **test split that's opened once**. If it can't beat the screens it claims to beat, nothing else about it matters.

All the data is synthetic. It comes from a process model of the four systems, with one disturbance injected at the root and everything downstream coming from the model's own couplings. A second disturbance that works differently is held out, to check whether the detector learned something real or just a quirk of the generator.

## Where things stand

**The final claim passes on test.** On the test split, opened once, with every threshold set on validation beforehand, each method flagging about 5% of the stages that didn't slip, for the engineering change disturbance (2,000 stages, 172 of them slipped):

| Method | Slips caught | Transformer minus dashboard |
| --- | --- | --- |
| Single system dashboard | 32.0% | |
| Logistic regression | 41.9% | |
| Transformer, seed 0 | 43.6% | +11.6 points (+4.1 to +19.2) |
| Transformer, seed 1 | 42.4% | +10.5 points (+1.8 to +19.2) |
| Transformer, seed 2 | 45.9% | +14.0 points (+5.4 to +22.7) |

Every paired interval is above 0, so the transformer beats the dashboard under the [preregistration](docs/preregistration.md). I want to say this carefully, though. On the validation split the same test didn't pass: the transformer was ahead on every seed there too, by 3 to 8 points, but every interval dipped below 0. Both splits agree it's ahead of the dashboard, and the line it crossed on test is close to the noise.

**A plain logistic regression ties it.** Logistic regression on 4 summary numbers per channel caught 41.9% on test, and the transformer's lead over it (+1.7, +0.6 and +4.1 points) isn't clear of 0 on any seed. The signal spread across systems is real, but on the disturbance it trained on, attention isn't what finds it.

**On the disturbance it never saw, the transformer pulls ahead.** The held out supplier capacity disturbance (285 slipped) only exists in test. There the dashboard caught 9.1%, logistic regression 12.3%, and the transformer 17.9, 22.8 and 27.4%, ahead of both on every seed with every interval above 0. That's the clearest case for the learned model: it learned what a slip looks like downstream better than a linear model did.

**Calibration passes on one disturbance and not the other.** After temperature scaling, expected calibration error on test is 0.013 to 0.018 for the engineering change disturbance, under the 0.05 bar, and 0.074 to 0.094 for the supplier one, over it. More of the supplier stages slip, and a temperature fit on one mix doesn't carry over.

**Attribution points at the symptoms, not the root.** For the engineering change slips the transformer catches on test, Teamcenter (the true root) comes out on top for only 12 to 37% of them, and Opcenter for the rest. For the supplier slips, Dynamics 365 (that root) never comes out on top. Scrambling each system's channels on validation says the same thing: losing Opcenter costs 7.5 points of recall, losing Teamcenter 3.4, and losing Dynamics 365 nothing. The model leans on the downstream symptoms both disturbances share.

**The gate barely helps, and cost alignment works.** The gate's 5 day window, picked on validation by a rule set in advance, raises the share of flags that actually slip from about 44% to 49% on the engineering change disturbance, but drops about half the caught slips. Cost alignment finds cost running high at a cell whose own flow looks healthy on 29 to 46% of caught slips, against under 2% of stages that didn't slip.

**Lead time.** Scored on a window that slides back over the same 60 days the dashboard watches, the median lead from the first flag to the slip is 41 to 47 working days for the transformer, 41 for the dashboard and 42 for logistic regression on the engineering change disturbance. On the stages each one catches, none of them is clearly earlier.

**Advisories.** Every stage the seed 0 model flagged on test, 178 for one disturbance and 82 for the other, got exported as an advisory with every field filled and no causal wording, and most of them formed before the dashboard's first alarm. They're in `ui/advisories.json`. The full tables, including the supplier disturbance with and without the gate, are in the [build log](docs/build-log.md), and `python -m scripts.final_table` prints them from the saved run.

**What the ablations show on validation.** Recall falls steadily with fewer slipped stages to learn from: 23% with 10, 28% with 30 and 32% with 100, against 40% with all 857, so pretraining is worth trying after v1. Shuffling each window's days costs 4.9 points on average, but one seed went up while the other two fell about 9, so order helps somewhat and not reliably. The full table is in the [build log](docs/build-log.md).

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

This takes a minute or two. You should see everything pass, plus 1 known failure (`xfail`) that's explained in the build log.

**5. Reproduce the results so far (optional)**

```bash
python -m scripts.train_transformer 0 1 2
python -m scripts.gate1
python -m scripts.calibrate
python -m scripts.attribution
python -m scripts.ablations
python -m scripts.gate_window
python -m scripts.cost_alignment
python -m scripts.logistic_baseline
python -m scripts.final_table
```

The first command simulates the training and validation data, then trains one model per seed. Building the data takes about 15 minutes the first time, and it's cached in `runs/data/` after that, so later runs only take a few minutes. A regular laptop CPU is enough, no GPU needed. The second prints the Gate 1 table above. The third builds the calibration split (a few more minutes the first time), fits a temperature for each seed and prints calibration error before and after. The fourth prints the attribution results. The fifth trains 21 more models for the ablations, which takes about 40 minutes. The next two pick the gate's window and report cost alignment, after building each validation stage's requalifications and cell costs, which takes a few minutes the first time. Then the logistic baseline gets fit and compared on validation. The last one prints the final test tables from the saved test run. Everything is seeded, so you should get the same numbers.

The test split itself only gets opened once, by `python -m scripts.test_run`, and that run is already saved in `runs/`, so the script refuses to run again. To reproduce it from scratch, delete that run's folder first, then run `python -m scripts.test_run` and `python -m scripts.export_advisories`. Building both copies of the test split takes about 25 minutes the first time.

To look at the data itself, `python -m scripts.d6_diagnostics` prints each split's slip rate and how every channel differs between stages that slipped and stages that didn't.

## Repository layout

```
contracts/     frozen contracts (contracts.toml), the config loader and the Advisory output record
generator/     the four system process model, both disturbances, labels and the locked split loader
model/         attention, the transformer and its training loop, calibration, attribution and the ablation transforms
gate/          the corroboration gate and cost alignment
evaluation/    run records, control limits, the evaluation harness, the dashboard and logistic baselines, and the final table
export/        building and checking advisories
ui/            the advisories exported from the test run. The Three.js interface comes after v1
tests/         one test file per module, from the contracts up to the gate and cost alignment
scripts/       training, Gate 1, calibration, attribution, ablations, the gate, cost alignment, the logistic baseline, the one test run, the advisory export, the final table, and diagnostics
runs/          one folder per run, including the one test run, plus the gate's chosen window. Weights, scores and data stay local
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
- [x] Single system dashboard and logistic regression baselines, and the evaluation harness, with the preregistration frozen
- [x] Attention and the transformer written by hand, trained on 3 seeds
- [ ] Gate 1: beat the dashboard on validation (didn't pass, reported as failed)
- [x] Calibration, corroboration gate and cost alignment
- [x] Attribution checked against the generator's ground truth (it mostly points at Opcenter, not the root)
- [x] Ablations on validation
- [x] The single test run: the final claim passes on test, and advisories exported and checked
- [ ] Real advisories in the interface

## Links

- [Design rationale](docs/design-rationale.md)
- [Two week build plan](docs/two-week-plan.md)
- [Architecture and decision log](docs/architecture.md)
- [Build log](docs/build-log.md)
- [Data dictionary](docs/data-dictionary.md)
- [Preregistration](docs/preregistration.md)
- [Case study](https://williamopyrchal.com/mro_case_study_page)
- [Manufacturing Systems walkthrough](https://williamopyrchal.com/manufacturing_systems_walkthrough), the domain background this project builds on
