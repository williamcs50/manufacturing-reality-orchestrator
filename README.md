# Manufacturing Reality Orchestrator

An advisory system that reads four manufacturing planning systems together: Teamcenter (product lifecycle management), Dynamics 365 (enterprise resource and material planning), Opcenter (manufacturing execution) and Epsilon3 (procedures). It flags build stages that are starting to look like stages that later slipped, before any single system crosses a limit.

> **The one test run is done.** The transformer beat the dashboard on the test split on all 3 seeds, after missing on validation, and a plain logistic regression tied it on the disturbance it trained on (see [where things stand](#where-things-stand)). The interface replays the real advisories (see [setup](#setup), step 5). The full write up is in [results and what I learned](docs/results.md), and day by day progress is in the [build log](docs/build-log.md).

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
| Advisory queue and interface | Deterministic | A ranked list of hypotheses, shown on a 3D model of the floor | Built, replays the advisories exported from the test run |

The system only advises. It never acts, and the existing planning tools keep full control of the schedule.

## What has to be proven first

The system has to catch more slips than a dashboard that watches each system separately, on the same data, at a **false alarm ceiling set in advance**, on a **test split that's opened once**. If it can't beat the screens it claims to beat, nothing else about it matters.

All the data is synthetic. It comes from a process model of the four systems, with one disturbance injected at the root and everything downstream coming from the model's own couplings. A second disturbance that works differently is held out, to check whether the detector learned something real or just a quirk of the generator.

## Where things stand

**The final claim passes on test.** On the test split, opened once, with every threshold set on validation beforehand, each method flagging about 5% of the stages that didn't slip, for the engineering change disturbance (2,000 stages, 172 of them slipped). I trained the transformer 3 times with different random seeds, to show the result isn't one lucky run:

| Method | Slips caught | Transformer minus dashboard |
| --- | --- | --- |
| Single system dashboard | 32.0% | |
| Logistic regression | 41.9% | |
| Transformer, seed 0 | 43.6% | +11.6 points (+4.1 to +19.2) |
| Transformer, seed 1 | 42.4% | +10.5 points (+1.8 to +19.2) |
| Transformer, seed 2 | 45.9% | +14.0 points (+5.4 to +22.7) |

Every paired interval, the 95% range for each seed's lead over the dashboard from resampling the same stages for both, is above 0, so the transformer beats the dashboard under the [preregistration](docs/preregistration.md). I want to say this carefully, though. On the validation split the same test didn't pass: the transformer was ahead on every seed there too, by 3 to 8 points, but every interval dipped below 0. Both splits agree it's ahead of the dashboard, and the line it crossed on test is close to the noise.

**A plain logistic regression ties it.** Logistic regression on 4 summary numbers per channel caught 41.9% on test, and the transformer's lead over it (+1.7, +0.6 and +4.1 points) isn't clear of 0 on any seed. The signal spread across systems is real, but on the disturbance it trained on, attention isn't what finds it.

**On the disturbance it never saw, the transformer pulls ahead.** The held out supplier capacity disturbance (285 slipped) only exists in test. There the dashboard caught 9.1%, logistic regression 12.3%, and the transformer 17.9, 22.8 and 27.4%, ahead of both on every seed with every interval above 0. That's the clearest case for the learned model: it learned what a slip looks like downstream better than a linear model did.

**Calibration passes on one disturbance and not the other.** After temperature scaling, expected calibration error on test is 0.013 to 0.018 for the engineering change disturbance, under the 0.05 bar, and 0.074 to 0.094 for the supplier one, over it. More of the supplier stages slip, and a temperature fit on one mix doesn't carry over.

**Attribution points at the symptoms, not the root.** For the engineering change slips the transformer catches on test, Teamcenter (the true root) comes out on top for only 12 to 37% of them, and Opcenter for the rest. For the supplier slips, Dynamics 365 (that root) never comes out on top, partly because the generator barely shows that disturbance there (see the [realism gaps](docs/systems/realism-gaps.md)). Scrambling each system's channels on validation says the same thing: losing Opcenter costs 7.5 points of recall, losing Teamcenter 3.4, and losing Dynamics 365 nothing. The model leans on the downstream symptoms both disturbances share.

**The gate barely helps, and cost alignment works.** The gate's 5 day window, picked on validation by a rule set in advance, raises the share of flags that actually slip from about 44% to 49% on the engineering change disturbance, but drops about half the caught slips. Cost alignment finds cost running high at a cell whose own flow looks healthy on 29 to 46% of caught slips, against under 2% of stages that didn't slip.

**Lead time.** Scored on a window that slides back over the same 60 days the dashboard watches, the median lead from the first flag to the slip is 41 to 47 working days for the transformer, 41 for the dashboard and 42 for logistic regression on the engineering change disturbance. On the stages each one catches, none of them is clearly earlier.

**Advisories.** Every stage the seed 0 model flagged on test, 178 for one disturbance and 82 for the other, got exported as an advisory with every field filled and no causal wording, and most of them formed before the dashboard's first alarm. They're in `ui/advisories.json`. The full tables, including the supplier disturbance with and without the gate, are in the [build log](docs/build-log.md), and `python -m scripts.final_table` prints them from the saved run. `python -m scripts.test_report` prints the calibration tables and the other checks, but it needs the saved scores, which aren't in the repo, so run the test run first.

**What the ablations show on validation.** Recall falls steadily with fewer slipped stages to learn from: 23% with 10, 28% with 30 and 32% with 100, against 40% with all 857, so pretraining is worth trying after v1. Shuffling each window's days costs 4.9 points on average, but one seed went up while the other two fell about 9, so order helps somewhat and not reliably. The full table is in the [build log](docs/build-log.md).

## Floor commitments

1. Catch disturbances that span systems and stay under every single system's threshold, which dashboards miss on the same data.
2. Train, validation, calibration and test data are generated separately and never overlap. Test gets measured once, and labels are never a model input. The dashboard's normal ranges come from 100 undisturbed runs on train seeds, which never touch validation, calibration or test.
3. Attribution shows importance, not cause, and the output says so.
4. The system advises. It never acts.
5. The advisory is clear and honest, and never sounds more certain than it is.

## Setup

Everything runs on a regular laptop CPU. You don't need a GPU.

**What you need**

- Python 3.13 (check with `python3 --version`)
- git
- About 1 GB of free disk space, mostly for PyTorch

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

On Windows, activate it with `.venv\Scripts\activate` instead. You'll need to activate it again every time you open a new terminal.

**3. Install the dependencies**

```bash
pip install -r requirements.txt
```

On Linux, the default PyTorch download includes GPU libraries you won't use. To skip them, install the CPU build first (the first line reads the pinned version from `requirements.txt`), then the rest:

```bash
pip install "$(grep -i '^torch==' requirements.txt)" --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements.txt
```

**4. Run the tests**

```bash
pytest -q
```

This takes a minute or two. Everything should pass, plus 1 known failure marked `xfail`. That one is on purpose: it records a check the generator still fails, and the build log explains why.

If you see `ModuleNotFoundError`, the virtual environment isn't active, so a different Python is running the tests. Run `source .venv/bin/activate` and try again. If you use conda and it still fails, `python -m pytest -q` makes sure the environment's own pytest runs.

**5. Look at the results (optional)**

The test run is already saved in `runs/`, so you can print the final tables right away, in a few seconds:

```bash
python -m scripts.final_table
```

To see the advisories in the interface, start a small local server and open [localhost:8000](http://localhost:8000):

```bash
python -m http.server 8000 --directory ui
```

It replays all 260 real advisories from the test run on a 3D floor. Solid blue zones are the ones the model read, and the dashed orange zone is the one it infers is affected. You'll need an internet connection, since the 3D library loads from the web. Press Ctrl+C to stop the server.

**6. Reproduce everything from scratch (optional)**

One command reproduces every validation number except the ablations:

```bash
python -m scripts.reproduce_val
```

Everything is seeded, so you should get the same numbers I did. The first time takes about 20 minutes, since it also simulates the data and saves it in `runs/data/`. After that it takes about 6. Add `ablations` to the end to run those too, which takes about 40 minutes more.

You can also run any step on its own. They're listed in an order that works, and all of them need the first one:

| Command | What it does | First run |
| --- | --- | --- |
| `python -m scripts.train_transformer 0 1 2` | Builds the train and validation data, then trains one model per seed | about 15 minutes |
| `python -m scripts.gate1` | Prints the Gate 1 table on validation, the one that didn't pass | seconds |
| `python -m scripts.calibrate` | Builds the calibration split, fits a temperature per seed, and prints calibration error before and after | a few minutes |
| `python -m scripts.attribution` | Prints which systems each model's flags leaned on | about 2 minutes |
| `python -m scripts.ablations` | Trains 21 more models with parts of the data removed or scrambled | about 40 minutes |
| `python -m scripts.gate_window` | Picks the corroboration gate's window on validation | a few minutes |
| `python -m scripts.cost_alignment` | Reports cost alignment on validation | a few minutes |
| `python -m scripts.logistic_baseline` | Fits the logistic regression baseline and compares it on validation | seconds |
| `python -m scripts.final_table` | Prints the final test tables from the saved test run | seconds |

The test split only gets opened once, by `python -m scripts.test_run`. That run is already saved, so the script refuses to run again. To redo it, delete its folder in `runs/` (the one ending in `test-run-s0`), then run `python -m scripts.test_run` and `python -m scripts.export_advisories`. Building both copies of the test split takes about 25 minutes the first time.

**Looking at the data**

These print the numbers behind each day's decisions, so you don't have to take the build log's word for them:

- `python -m scripts.d2_diagnostics`: the generator's timing, flow and nominal slip rate
- `python -m scripts.d3_diagnostics`: how big the disturbance is and whether it stays under every limit
- `python -m scripts.d4_diagnostics dashboard`: how the two dashboard charts compare on validation
- `python -m scripts.d6_diagnostics`: each split's slip rate, and how every channel differs between stages that slipped and stages that didn't

## Repository layout

```
contracts/     frozen contracts (contracts.toml), the config loader and the Advisory output record
generator/     the four system process model, both disturbances, labels and the locked split loader
model/         attention, the transformer and its training loop, calibration, attribution and the ablation transforms
gate/          the corroboration gate and cost alignment
evaluation/    run records, control limits, the evaluation harness, the dashboard and logistic baselines, and the final table
export/        building and checking advisories
ui/            the interface, and the advisories exported from the test run that it replays
tests/         one test file per module, from the contracts up to the gate and cost alignment
scripts/       one command for every validation number, training, Gate 1, calibration, attribution, ablations, the gate, cost alignment, the logistic baseline, the one test run, the advisory export, the final table, and diagnostics
runs/          one folder per run, including the one test run, plus the gate's chosen window. Weights, scores and data stay local
docs/
  design-rationale.md    what I decided, what I rejected, and why
  two-week-plan.md       the day by day build plan and the requirement map
  results.md             what held up on test, what didn't, and what I learned
  architecture.md        frozen contracts and the dated decision log
  build-log.md           one entry per day: built, decided, expected vs actual, learned
  data-dictionary.md     every signal, which system it comes from, and who's allowed to read it
  systems/               where the generator differs from real systems
  preregistration.md     how results will be judged, frozen Dec 4 before any model exists
```

## Frozen contracts

Every module reads one config, [`contracts/contracts.toml`](contracts/contracts.toml), frozen on Dec 1, 2026. The short version:

- **Model inputs:** six daily channels over a 60 working day window. That's Dynamics 365 receipt lateness and variance, Opcenter dwell, cycle time and work in progress, and Teamcenter engineering change churn
- **Kept from the model:** Epsilon3 requalifications only go to the gate, daily cost per cell only goes to cost alignment, and the labels are never an input. Whether a stage slipped is what the models train on, and where the trouble started and what it affected are only used for evaluation
- **The question:** 21 working days before a stage's planned completion, will it finish more than 5 working days late?
- **The bar:** recall (the share of slips caught) at a 5% false alarm ceiling, with 95% bootstrap confidence intervals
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
- [x] Real advisories in the interface

## Links

- [Results and what I learned](docs/results.md)
- [Design rationale](docs/design-rationale.md)
- [Two week build plan](docs/two-week-plan.md)
- [Architecture and decision log](docs/architecture.md)
- [Build log](docs/build-log.md)
- [Data dictionary](docs/data-dictionary.md)
- [Realism gaps](docs/systems/realism-gaps.md)
- [Preregistration](docs/preregistration.md)
- [Manufacturing Systems walkthrough](https://williamopyrchal.com/manufacturing_systems_walkthrough), the domain background this project builds on
