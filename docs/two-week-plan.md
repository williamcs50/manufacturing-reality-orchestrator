# Manufacturing Reality Orchestrator: Two Week Build and Learning Plan

Nov 30, 2026 · William Opyrchal · last updated Dec 15, 2026

## Where I stand and what two weeks buys

The original concept describes an interface and a four system generator as if they were built, so my first job was either getting that code into the repo or confirming I had to write it. D1 settled it: there's no generator code, and the interface is a prototype with scripted values. D2 built the nominal generator from scratch. It ran over into Thu Dec 3, and its first run passed 10 of 12 exit tests.

The window runs from Mon Nov 30 (a planning day, starting at 11:30) through Sat Dec 12. That's nine weekdays from 9:00 to 5:30, plus two Saturday mornings from 9:30 to 12:30. After lunches, it comes to about 81 hours.

The win condition is one sentence I can back up with numbers: on the same held out synthetic data, the orchestrator flags stages that later slip at a higher hit rate than dashboards that watch one system at a time, at a false alarm ceiling set in advance, and I report honestly how it does on a second disturbance it never trained on. Everything in this plan either produces that sentence or teaches me why it's true.

| Keep (no matter what) | Shrink | Push to the roadmap |
| --- | --- | --- |
| A dashboard baseline that watches each system separately, on the same data | Disturbances: one root disturbance (engineering change churn) for training, and the supplier capacity disturbance only as a held out test | Self supervised pretraining on unlabeled streams (reason logged on D1, and the Dec 10 label count test decides) |
| Separate train, val, calibrate and test splits, with test opened once | Baselines: statistical process control on each system, plus one logistic regression across systems | A learned map of how the systems influence each other |
| One transformer that gives both the forward prediction and its attribution | Hyperparameter search: 3 seeds, no sweeps | A threshold tuned against a real human cost function |
| A deterministic corroboration gate, kept separate from the model | Interface: replay real exported outputs in the existing Three.js view, not live inference | A real, non synthetic data feed |
| Calibrated confidence (temperature scaling) | Systems study: 45 minutes a day, one system at a time | A more detailed process model |
| Deterministic cost alignment at a cell that looks healthy | Attribution: integrated gradients plus GradientShap, nothing more | More disturbances beyond these two (the original concept's next step) |

**Decided Nov 30: the training objective.** Binary classification per stage. At a prediction point 21 working days before planned completion, the model sees the history up to that point and predicts whether the stage finishes more than 5 working days late. Attribution is integrated gradients run on that same trained model afterward, so nothing has to be trained jointly. That answers the rationale's open question about joint training. Label scarcity gets tested directly, by training on 10, 30, 100 and then all positives, instead of being assumed.

**Decided Nov 30: engineering change churn feeds the model, and requalifications only feed the gate.** The model reads Teamcenter engineering change churn as a sixth daily channel, next to the five Dynamics 365 and Opcenter channels. Only the gate reads Epsilon3 requalifications. This stays closest to the rationale. The model can learn the churn → variance → dwell chain, and the gate checks a record from a system the model never reads. In the generator, requalifications follow engineering changes, so how much the gate adds gets measured on val instead of assumed. The cost is that attribution only covers three systems, and the Epsilon3 tile in the interface shows gate evidence instead of an attribution weight.

## The two weeks at a glance

Gate 1 lands Tue Dec 8, and the test split opens once, on Fri Dec 11.

| | Mon | Tue | Wed | Thu | Fri | Sat |
| --- | --- | --- | --- | --- | --- | --- |
| **Week 1: build the test bench** | Nov 30 · Plan: planning day, no code *(half day)* | Dec 1 · D1 · P0: contracts, repo and README | Dec 2 · D2 · P0: nominal generator | Dec 3 · D3 · P0: finish D2, then disturbances and splits | Dec 4 · D4: baselines and evaluation harness | Dec 5 · Review: attention by hand *(half day)* |
| **Week 2: from model to result** | Dec 7 · D5 · P1: transformer model | Dec 8 · D6 · P2: evaluate and gate **◆ Gate 1: beats the dashboard on val** | Dec 9 · D7 · P3: calibration and attribution | Dec 10 · D8 · P4: ablations, 3 seeds each | Dec 11 · D9 · P5: **the one test run** and export | Dec 12 · P6: ship v1 and teach it back *(half day)* |

Everything before Gate 1 earns a fair comparison. Everything after it makes that comparison trustworthy and visible.

## Architecture at a glance

v1 is one pipeline, split up by kind of work, the way the rationale argues. The generator sends the daily streams and Teamcenter engineering change churn to the transformer, and Epsilon3 requalifications to the gate. It also produces a daily cost per cell, which only cost alignment reads. The model's calibrated probability and its attribution come together with the gate's verdict and any cost effects in one advisory. Labels are never a model input. `slipped` is only what the models train against. The baselines read the same inputs as the model, and the evaluation harness scores everything side by side. The model never sees the requalifications the gate checks.

```mermaid
flowchart TB
    GEN["Generator: four system process model<br/>disturbance injected at the root, the rest emerges"]
    LAB["Labels, never a model input<br/>slipped for training and evaluation<br/>root and onset for evaluation only"]
    DENSE["Model inputs: detect<br/>Dynamics 365 receipts · Opcenter dwell, cycle time, work in progress · Teamcenter engineering change churn"]
    SPARSE["Gate evidence: corroborate<br/>Epsilon3 requalifications, never seen by the model"]
    COST["Cell cost: bookkeeping only<br/>Opcenter labor and idle time · Dynamics 365 expedite freight"]

    subgraph LEARNED["Learned: one trained model"]
        TF["Transformer<br/>60 working days × 6 channels → slip logit"]
        IG["Attribution<br/>integrated gradients and GradientShap, share by system"]
        TS["Temperature scaling<br/>calibrated probability"]
    end

    subgraph DET["Deterministic: bookkeeping"]
        GATE["Corroboration gate<br/>a flag only passes with a requalification in the window"]
        ALIGN["Cost alignment<br/>cost moving at a cell that looks healthy"]
        Q["Ranked advisory queue<br/>Advisory JSON → Three.js interface"]
    end

    BASE["Baselines on the same model inputs<br/>single system dashboard · logistic regression"]
    EVAL["Evaluation harness<br/>recall at 5% false alarms · lead time · calibration error"]

    GEN --> DENSE
    GEN --> SPARSE
    GEN --> COST
    DENSE --> TF
    TF --> IG
    TF --> TS
    TS --> GATE
    SPARSE --> GATE
    GATE --> ALIGN
    COST --> ALIGN
    ALIGN --> Q
    IG -- attribution by system --> Q
    DENSE --> BASE
    BASE --> EVAL
    Q --> EVAL
    LAB --> EVAL
    LAB -. slipped, training target .-> TF
```

## Frozen contracts (D1)

These froze on Tue Dec 1, and the code reads them from one config. Every later change gets a dated entry in the decision log in [architecture.md](architecture.md).

| Contract | Value | Used by |
| --- | --- | --- |
| Model channels, in a fixed order | Dynamics 365: `receipt_lateness`, `receipt_variance` · Opcenter: `dwell`, `cycle_time`, `wip` · Teamcenter: `eco_churn` (engineering change releases on the stage's part families over the last 20 working days) | generator, model, baselines, interface |
| Gate events | Epsilon3: `requalification` (with part family and time). Never a model input | generator, corroboration gate, interface |
| Unit of prediction | One build stage of one serial number | generator, labels, queue |
| Time step | 1 working day | generator, data loaders |
| Input window | The 60 working days that end at the prediction point | model, baselines |
| Prediction point | 21 working days before planned stage completion | labels, evaluation harness |
| Slip label | The stage finishes more than 5 working days after plan | generator, evaluation harness |
| Model | 2 transformer blocks, 4 heads, d = 64, a CLS token, one logit. The loss is binary cross entropy with `pos_weight` | model |
| Cost signal | Daily cost per cell: Opcenter labor and idle time, Dynamics 365 expedite freight. Bookkeeping only, never a model input | generator, cost alignment, interface |
| Cost effect | A cell on the stage's routing whose daily cost is more than 2 standard deviations above its own baseline on at least half the days in the flag window, while its Opcenter channels cross their control limits no more often than on nominal runs | cost alignment, evaluation harness |
| Advisory (output) | `stage_id`, `rank`, `p_calibrated`, `attribution_by_system` (integrated gradients and GradientShap), `gate_passed`, `gate_evidence`, `cost_effects`, `zones_read_from`, `zone_inferred_affected` (drawn as inferred), `look_here`, `description` (correlational wording), `inferred_slip_window` (labeled an estimate) | model, gate, cost alignment, evaluation harness, interface |
| False alarm ceiling | At most 5% of stages that don't slip get flagged | evaluation harness, threshold |
| Main metric | Recall at the ceiling, with a 95% bootstrap confidence interval. Lead time is secondary | evaluation harness |
| Splits | Train, val, calibrate and test, from separate seed ranges and separate parameter draws | generator, loaders |
| Which event system goes where | Decided Nov 30: engineering change churn into the model, requalifications only to the gate | model, gate, interface |
| Gate window | 5 days, picked on Thu Dec 10 (D8), from val only | gate |
| The supplier capacity disturbance's root | In a system the model reads (Dynamics 365, Opcenter or Teamcenter), so the attribution root check applies to it too | generator, evaluation harness |

## How I learn while I build

Build the core by hand, predict before every run, and be able to explain every line I delegated. One thing tracks all of it: the ledger in `docs/build-log.md`, with three columns (built by hand, delegated and I can explain it, delegated and I can't yet).

**The daily loop (9:00 to 5:30)**

1. **9:00 Systems study, 45 min.** One manufacturing system or integration topic a day (named in the day tables). Write one page to `docs/systems/<name>.md`: what the system records, its main objects, what times and events it produces, how the generator models it, and one way the generator is unrealistic.
2. **9:45 Exit test first, 15 min.** Write the day's pass or fail test before any implementation code.
3. **Predict, 2 min, before every run.** Write the number I expect in the day's Expected vs actual table in `docs/build-log.md`. The surprises are where the learning is.
4. **10:00 to 12:15 Build block 1.** The day's hand built piece, in deep work.
5. **12:15 Lunch, away from the screen.** Start a training run before I go.
6. **1:00 to 4:15 Build block 2.** Pair programmed and delegated work.
7. **4:15 Review today's delegated code, 45 min.** Go through every delegated and paired change in today's ledger, in order. (1) Run it: the tests pass, plus one manual check that the output looks right (a plot, a printed shape, a case where I know the answer). (2) Read every line and write its docstring in my own words. (3) Walk through each change and explain every part of it in my own words. Code that fails or that I can't explain doesn't get committed. I revert it or log it in the not yet understood column, and it's the first task tomorrow.
8. **5:00 to 5:30 Commit and overflow.** Use conventional commit prefixes (`feat:`, `fix:`, `refactor:`, `docs:`, `test:`, `ci:`, `chore:`), and log which pieces were hand built, paired or delegated. This time is only for finishing the exit test, never for starting something new.

**Saturday (9:30 to 12:30):** a 1 hour weekly review (reread the log, redo one hand built piece from memory), then one focused block. No new phase starts on a Saturday.

**Who writes what**

| Build by hand (explained and reviewed, but I write it) | Pair (I write the skeleton, the rest gets filled in or reviewed) | Delegate (written for me, and I prove I understand it) |
| --- | --- | --- |
| Scaled dot product attention, once from scratch | Generator couplings and disturbance injection | Plotting, the command line and config loading |
| The evaluation metric: recall at the false alarm ceiling, lead time | The training loop | Data loaders and batching |
| Temperature scaling | Ablation runs | Bootstrap confidence intervals |
| Integrated gradients | The transformer module, after the hand written attention | JSON export and Three.js wiring |
| The corroboration gate | The single system dashboard baseline | README formatting, GitHub Actions setup, test scaffolding |
| Cost alignment | Advisory description templates | GradientShap through Captum |

**The merge rule for delegated code.** Merge it only after it passes the 4:15 review and, without looking, I can (1) say in one sentence what it does and write that sentence as its docstring, (2) say what breaks for one bad input, and (3) say why one specific line is there. If I can't, I get it explained or rewritten more simply, and I don't merge yet.

**Rules that protect the deadline and the learning**

- The not yet understood column is empty at the end of each phase, not just at the very end.
- Every rabbit hole gets 45 minutes. After that, I write the question down and move on. Generator realism and Three.js polish are the most likely ones.

## D0 · Mon Nov 30: planning day (11:30 to 5:30)

No implementation code. By 5:30, every decision Tuesday depends on is written down, and the environment imports cleanly.

| Time | Do | Output |
| --- | --- | --- |
| 11:30 to 12:30 | Confirm the training objective. Draft the preregistration: slip threshold, prediction point, false alarm ceiling, main metric, split seed ranges, and a written spec for the supplier capacity disturbance with its root in a system the model reads and whether it produces requalifications, written before I know how the ECO churn disturbance turns out. Also define a cost effect and a cell that looks healthy (see the contracts). | `docs/preregistration.md` (draft, freezes Fri Dec 4) |
| 12:30 to 1:15 | Lunch | |
| 1:15 to 2:15 | Overview of all four systems: what each one records and what it produces. Sort every signal into daily streams (they drift) or events (they corroborate). Note where cost lives (Opcenter labor and idle time, Dynamics 365 expedite freight) and mark it as bookkeeping only. | `docs/data-dictionary.md` |
| 2:15 to 3:00 | Look for the generator and interface code from the original concept. Read it without changing anything. List what exists, what's missing, and whether D2 is a port or a rewrite. Note whether the README needs fixing. | A gap list in `docs/build-log.md` |
| 3:00 to 4:00 | **Start the README** from a delegated draft: the thesis, an honest status line (design stage, no model trained), what the system is and isn't, the planned repo map, the two week roadmap, and links to the rationale and the textbook. | `README.md`, committed and pushed |
| 4:00 to 4:30 | Set up the environment: a venv, pinned PyTorch, Captum and pytest. | `import torch, captum` runs |
| 4:30 to 5:10 | Write the `docs/build-log.md` template: one entry per day with Built, Decided, Expected vs actual, Learned, Ledger (built by hand, delegated and explainable, delegated and not yet understood) and Next. | One file, committed |
| 5:10 to 5:30 | **First review.** Check the README draft line by line: is every claim true of the repo right now? Fix what isn't, commit it with a `docs:` prefix, and log it as delegated in the build log. | A README I'd stand behind |

## Week 1: test bench, baselines, attention by hand (Dec 1 to 5)

Week 1 ends with a test bench I can trust: a coupled four system generator, an ECO churn disturbance that stays under every single system's limits, separate splits, a sealed supplier capacity disturbance, two baselines to beat, and attention written from scratch. Without the bench, no number after it means anything.

| Session | Systems (9:00) | Build | Learn | Exit test (write it first) |
| --- | --- | --- | --- | --- |
| **D1 · Tue Dec 1 · P0 contracts** | **Dynamics 365:** material planning runs, planned vs. actual receipts, lead times | Repo skeleton (`generator/`, `model/`, `evaluation/`, `gate/`, `ui/`, `tests/`, `docs/`), pytest, pinned dependencies, a GitHub Actions job, and a `runs/` folder that saves the config, seed and metrics for every run. Freeze the contracts in one config. The `Advisory` dataclass. `README.md` updated with the repo layout and frozen contracts. `docs/architecture.md` with the contracts and a dated decision log. Confirm whether any generator or interface code exists (none did). Log two decisions: engineering change churn into the model with requalifications only to the gate, and pretraining on hold (synthetic data gives plenty of labels, the Dec 10 label count test decides, and if recall falls apart at 10 to 30 positives, pretraining is the first thing after v1). | ISA-95 levels 3 and 4: where enterprise planning stops and manufacturing execution starts. *Manufacturing Systems walkthrough*: [The layers that emerge (ch. 7)](https://williamopyrchal.com/manufacturing_systems_walkthrough#ch-07), [How the layers exchange data (ch. 22)](https://williamopyrchal.com/manufacturing_systems_walkthrough#ch-22) | Contract tests pass: a dummy batch has shape (B, 60, 6), an `Advisory` survives a round trip through JSON, and `architecture.md` lists every frozen contract. |
| **D2 · Wed Dec 2 · P0 nominal generator** | **Opcenter:** operations, dwell, work in progress, where statistical process control lives | Nominal process model *(pair)*: supplier receipts with variance, routing operations with cycle time and dwell, work in progress, and engineering change releases and requalifications as random events. Couplings: engineering change → revision → supplier requalification lag → receipt variance → starvation and dwell downstream. Stage completion comes out of the process and is never drawn directly. A daily cost per cell (labor, idle time, expedite freight), driven by the same couplings and never fed to the model. Varies from run to run, and seeded. | Little's law. Why dwell rises nonlinearly as utilization gets close to 1. | Lagged cross correlation shows the designed couplings at the designed lags. Little's law holds on nominal runs within 10%. A starved cell's cost rises while its own flow channels stay inside their limits. Seeded runs reproduce exactly. |
| **D3 · Thu Dec 3 · P0 disturbances and splits** | **Teamcenter:** the engineering change lifecycle, bill of materials revisions, effectivity | First, finish D2: fix its two failing exit tests and decide what a stage is, since the labels depend on it. Then the ECO churn disturbance *(pair)*: more engineering changes than normal on one long lead part family, injected only at the root, so everything downstream comes from the couplings. Labels: slipped, slip size, root, onset. Separate splits from separate seed ranges and parameter draws. Build the supplier capacity disturbance to Monday's spec, generate test copies only, and lock the test loader behind a flag only the D9 script sets. | Shortcut learning: how a model can latch onto a quirk of the generator | In at least 80% of disturbed stages, no single channel, `eco_churn` included, crosses its control limit before the prediction point. Split seeds never overlap (asserted). The test loader refuses to run without the flag. |
| **D4 · Fri Dec 4 · Baselines and evaluation harness** | **Epsilon3:** procedures, nonconformances, requalification | Evaluation harness *(hand)*: recall at the false alarm ceiling, lead time, bootstrap confidence interval. Baseline 1, "the dashboard": an exponentially weighted moving average or a cumulative sum per channel, flagging if any one fires *(pair)*. Baseline 2: logistic regression across systems on features over the window *(delegate)*. Before 5:00, freeze `docs/preregistration.md` with the final disturbance magnitudes, before any model exists. | Precision and recall vs. ROC curves for rare events. Exponentially weighted moving averages and cumulative sums. | The harness reports every metric for both baselines on val. The dashboard misses most disturbed stages at the ceiling. If it catches them, the ECO churn disturbance is too obvious, so retune on val within one 45 minute timebox. |
| **Sat Dec 5 · 9:30 to 12:30 · Review and attention by hand** | *Manufacturing Systems walkthrough*: [Space, rockets and satellites (ch. 32)](https://williamopyrchal.com/manufacturing_systems_walkthrough#ch-32), 30 min | 1 hour weekly review. Then scaled dot product attention from scratch in plain PyTorch tensors *(hand)*, checked against `nn.MultiheadAttention`. Just a learning block, no deadline pressure. | Queries, keys and values. Attention as a soft lookup | My attention matches the library to 1e-5 on random inputs, masks included. |

## Week 2: model, gate, calibration, attribution, ship (Dec 7 to 12)

Week 2 builds the model on top of the bench, then turns a working detector into a result I can defend. It beats the dashboard, its confidence means something, its attribution gets checked against ground truth, and it shows up in the interface. The test split gets opened exactly once, on Fri Dec 11.

| Session | Systems (9:00) | Build | Learn | Exit test (write it first) |
| --- | --- | --- | --- | --- |
| **D5 · Mon Dec 7 · P1 model** | **Digital thread:** follow one engineering change from Teamcenter to Dynamics 365 to Opcenter to Epsilon3. Do the generator's couplings match? | Morning: a walking skeleton, the smallest model that takes one batch all the way to an `Advisory`. Afternoon: the full transformer *(pair, with my Saturday attention inside)*: a linear embedding of the 6 channels at each time step, learned positions, a CLS token, 2 blocks, one logit, binary cross entropy with `pos_weight`. Overfit 32 samples before training on everything. | Class imbalance and `pos_weight`. Reading a loss curve. | Overfits 32 samples to almost zero loss. On the full data, val loss falls and the model beats just predicting the base rate. |
| **D6 · Tue Dec 8 · P2 evaluate and gate** | *Manufacturing Systems walkthrough*: [Cross-cutting subsystems: quality (ch. 23)](https://williamopyrchal.com/manufacturing_systems_walkthrough#ch-23), reread: where requalifications come from | Train 3 seeds. Run the harness against both baselines on val. Corroboration gate *(hand)*: a pure function that only passes a flag if an Epsilon3 requalification on the stage's part family lands in the window. Pick its window from val, log the choice, and measure hit rate with and without it. Late afternoon, cost alignment *(hand)*: for each flagged stage, list the cells on its routing that show a cost effect in the same window. | Variance across seeds. Why a deterministic layer stays outside the model. | **Gate 1:** the transformer's recall at the ceiling beats the dashboard on val. The 95% paired bootstrap confidence interval of the recall difference sits above 0, on all 3 seeds, with the transformer running without the gate. Report the logistic baseline next to it either way. If it misses, spend D7 morning fixing it and cut the attention comparison. Cost alignment reports the share of flagged ECO churn disturbance stages with a cost effect at a cell that looks healthy, and the same share on stages that don't slip. |
| **D7 · Wed Dec 9 · P3 calibration and attribution** | Write `docs/systems/realism-gaps.md`: where the generator differs from the real systems | Morning: temperature scaling *(hand)* on the calibrate split, a reliability diagram, and expected calibration error with a bootstrap confidence interval. Set the flag threshold from the ceiling. Afternoon: integrated gradients *(hand, about 20 lines)*, checked against Captum, added up per system, compared with the generator's true root, and added up per system per week, to check that Teamcenter's attribution peaks before Dynamics 365's, which peaks before Opcenter's. GradientShap from Captum *(delegate)* next to it, with how closely the two agree on each system's share. A sanity check that randomizes the model. A comparison with raw attention weights. | Calibration vs. accuracy. The axioms behind attribution. SHAP values. Why attention weights aren't an explanation. | Expected calibration error drops after scaling (on test it has to be 0.05 or less, checked on D9). My integrated gradients match Captum to 1e-4, and the attributions add up to F(x) minus F(baseline). The share of correctly flagged stages whose top system is the true root gets reported, whatever it is, along with how well integrated gradients and GradientShap agree and the peak order by system (for the ECO churn disturbance). |
| **D8 · Thu Dec 10 · P4 ablations** | Reread the system note I understand least (from `docs/build-log.md`) | Write a prediction for each one first. Label count curve: train on 10, 30, 100 and then all positives. Shuffled time order: if shuffling doesn't hurt, the rationale's claim that order matters is in trouble. Drop one system at a time (if there's time). 3 seeds each *(pair)*. | How an ablation turns a claim into a test | An ablation table with mean ± spread, and a one paragraph verdict for each, including the ones that go against the thesis. |
| **D9 · Fri Dec 11 · P5 the one test run and export** | Nothing (protect the test run) | Morning: freeze the model, gate and threshold. Run the test split once, on both disturbances. Record the numbers. Afternoon: export `Advisory` JSON from real test stages *(delegate)*, with description templates *(pair)* and the inferred slip window (the middle half of slip sizes among calibration stages flagged at similar confidence, labeled an estimate). Replay it in the interface, replacing the made up values. | Writing results a skeptic can check: what was held out, and what was tuned | A final test table: transformer vs. dashboard vs. logistic regression on recall at the ceiling, lead time, expected calibration error and attribution root match, for both disturbances, with the supplier capacity disturbance reported with and without the gate. No retraining after this. At least one exported stage where the advisory forms before any single system's limit trips. Every exported advisory has every field filled, and no description uses causal words ("caused", "because", "due to"). The interface draws the inferred zone dashed, so it looks different from the zones that were read. |
| **Sat Dec 12 · 9:30 to 12:30 · P6 ship** | Nothing | 1 hour weekly review. README finished (thesis, status, quickstart, results table, links). A Results section and "What I learned" in the design rationale. Tag `v1`. Last 30 min: a teach back with no notes, with someone interviewing me on the repo. | Explaining the whole system without notes | A stranger can clone the repo, run one command, and reproduce the val numbers. The not yet understood column is empty. |

## How the plan meets the design requirements

Every requirement in the design rationale and the original concept maps to a day and a test. Anything the original concept already lists as a next step stays after v1.

| Requirement | Source | Where | Proven by |
| --- | --- | --- | --- |
| Beat single system dashboards at a false alarm ceiling set in advance, on a test split opened once | Rationale (floor 1), original concept | D4, D6, D9 | The final test table with confidence intervals |
| Find the pattern that spans systems and stays under every threshold, using attention over one sequence per stage | Rationale | Engineering change churn as a model input, D3, D5 | The D3 test that disturbances stay under the limits, plus the D8 shuffled order and drop one system ablations |
| Forward prediction and backward attribution from one trained model | Rationale, original concept | D5, D7 | Integrated gradients match Captum, attributions add up to F(x) minus F(baseline), and the root match |
| Attribution with SHAP and gradient methods | Original concept | D7 | How well integrated gradients and GradientShap agree |
| Attribution shown as a chain over time (engineering change churn → supplier variance → mill dwell) | Original concept | D7 | The peak order of attribution by system (ECO churn disturbance) |
| Importance, not cause, stated in the output | Rationale (floor 3) | D9 | No causal words in any description |
| Deterministic corroboration by a discrete event | Rationale, original concept | D6 | Hit rate with and without the gate |
| Deterministic cost alignment at a cell that looks healthy | Rationale | D2, D6 | The share of flagged stages with a cost effect, compared with the same share on stages that don't slip |
| Calibrated confidence through temperature scaling on its own split | Rationale | D7 | Expected calibration error and the reliability diagram |
| Separate splits, test opened once, labels kept out of the model | Rationale (floor 2) | D3 | Asserted seed ranges and a test loader locked behind a flag |
| One root disturbance whose downstream effects come from the couplings | Rationale, original concept | D2, D3 | Lagged correlation at the designed lags |
| A second disturbance that works differently | Rationale | Built D3, tested D9 | The supplier capacity disturbance row in the final table, with and without the gate |
| Advises, never acts | Rationale (floor 4) | All | The output is read only JSON, with no way to write to any planning system |
| A clear interface: certainty, system tiles, zones in two roles, the queue, a description, a place to look, planned vs. inferred schedule | Rationale (floor 5), original concept | D9 | Every field filled in every exported advisory |
| Pretrain on unlabeled data, then fine tune on scarce labels | Rationale | On hold, logged D1 | The D8 label count curve |
| More disturbances, a human cost threshold, a learned influence map | Original concept (next steps) | After v1 | Nothing yet |

## Done, risks, and what to cut

v1 is done when every box below is ticked. If I fall behind, I cut from the top of the cut list and never touch the five floor commitments.

**Definition of done**

- [x] The final test table shows the transformer's recall at the ceiling set in advance against the dashboard, with confidence intervals, on the ECO churn disturbance
- [x] The supplier capacity disturbance results are reported, whatever they show
- [x] Flags go through the deterministic gate, and its effect on hit rate is measured
- [x] The calibration check passes on the calibrate split, and expected calibration error on test is 0.05 or less. Passed on ECO churn, the disturbance the claim is judged on, at 0.013 to 0.018. Missed on supplier capacity at 0.074 to 0.094, and reported. The fit was checked on val, since calibrate is what it was fit on
- [x] Attribution (integrated gradients and GradientShap) is reported against the generator's true root and framed as importance, not cause
- [x] Cost alignment reports cost effects at cells that look healthy
- [x] Every advisory carries the interface fields: zones read from and the inferred affected zone, a place to look, a correlational description and an estimated slip window
- [x] The interface replays real exported advisories, not scripted values
- [x] The repo reproduces the val numbers from one command, and the README states the status honestly
- [x] The ledger's not yet understood column is empty

**Risks**

| Risk | Early sign | Response |
| --- | --- | --- |
| No usable generator code from the original concept | Confirmed Dec 1: none exists | D2 became a rewrite and ran over into Dec 3. I kept the logistic baseline anyway (logged Dec 3), and it's now first on the cut list |
| The disturbance is too obvious or too faint | D4: the dashboard catches everything, or later the model catches nothing | Retune magnitudes on val only, within one 45 minute timebox, then pick the middle setting |
| Generator realism eats Week 1 | D2 runs past 5:30 (it did) | Freeze it at "plausible and coupled." Realism gaps go in a doc, and more detail goes on the roadmap |
| The model learns a quirk of the generator | Strong on the ECO churn disturbance, near chance on the supplier capacity one | That's a finding, not a failure, so report it. Never tune on the supplier capacity disturbance |
| Training is unstable on rare positives | D5 loss doesn't settle | Normalize each channel, check `pos_weight`, shrink d to 32 |
| Peeking at the test split | Any urge to "just check" before D9 | The loader asserts a flag only the D9 script sets |
| D6 is overloaded (evaluation, gate and cost alignment) | The gate isn't done by 3:00 | Move cost alignment to D8 morning. It's deterministic and needs no retraining |
| D7 is overloaded (calibration and attribution) | Calibration isn't done by lunch | Drop the raw attention comparison first |
| Interface polish turns into a rabbit hole | D9 afternoon runs past 4:15 | Ship one real stage in the interface. Polish comes after v1 |
| Delegated code piles up unexplained | The not yet understood column grows two days in a row | Stop delegating until the column is clear |

**Cut list (cut from the top first)**

1. The logistic regression baseline, if D4 runs late (keep the dashboard)
2. The comparison of raw attention with integrated gradients on D7 (state it as an open question)
3. The drop one system ablation on D8 (keep label count and shuffled order)
4. GradientShap on D7
5. Interface integration (ship static plots of real advisories instead, and keep the `Advisory` fields)

Never cut: the dashboard comparison, separate splits, the single test run, the supplier capacity disturbance report, calibration, or cost alignment.

## Learning resources by session

One reading per slot is enough. I read only until I can state the idea in two sentences, then build. Two of my own books carry most of it:

- **[Manufacturing Systems walkthrough](https://williamopyrchal.com/manufacturing_systems_walkthrough)** (37 chapters): the manufacturing side. It doesn't go deep on Little's law, nonconformances or requalification, so those slots keep an outside source.
- **[MRO: How It Works](https://williamopyrchal.com/mro_howitworks_book)** (21 short chapters): this project's own explainer. Each day I read the chapters for the piece I'm building, then check the book still matches what was decided.

Neither book goes deep on transformers, attribution or calibration, so the machine learning column fills that gap.

| Session | Manufacturing systems (9:00) | How It Works | Machine learning and methods | Why this one |
| --- | --- | --- | --- | --- |
| D0 (Nov 30) | *Manufacturing Systems walkthrough*: [The layers that emerge (ch. 7)](https://williamopyrchal.com/manufacturing_systems_walkthrough#ch-07), [Execution: MES (ch. 17)](https://williamopyrchal.com/manufacturing_systems_walkthrough#ch-17), [Planning: ERP and MRP (ch. 19)](https://williamopyrchal.com/manufacturing_systems_walkthrough#ch-19), skim | *MRO: How It Works*: [What we are trying to catch (ch. 1)](https://williamopyrchal.com/mro_howitworks_book#ch-01), [The idea (ch. 2)](https://williamopyrchal.com/mro_howitworks_book#ch-02), [The four systems (ch. 4)](https://williamopyrchal.com/mro_howitworks_book#ch-04) | The Annotated Transformer, skim only | Sorts the four systems' signals before the data dictionary |
| D1 | *Manufacturing Systems walkthrough*: [Planning: ERP and MRP (ch. 19)](https://williamopyrchal.com/manufacturing_systems_walkthrough#ch-19), [Material flow through the plant (ch. 24)](https://williamopyrchal.com/manufacturing_systems_walkthrough#ch-24), and Microsoft Learn: Dynamics 365 master planning | | | Where receipt lateness and lead time drift come from |
| D2 | *Manufacturing Systems walkthrough*: [Execution: MES (ch. 17)](https://williamopyrchal.com/manufacturing_systems_walkthrough#ch-17), [Operational metrics and vocabulary (ch. 28)](https://williamopyrchal.com/manufacturing_systems_walkthrough#ch-28), and Hopp & Spearman, *Factory Physics*, on Little's law and variability (not in the walkthrough) | *MRO: How It Works*: [Why we simulate (ch. 3)](https://williamopyrchal.com/mro_howitworks_book#ch-03), [One disturbance, propagating (ch. 5)](https://williamopyrchal.com/mro_howitworks_book#ch-05), [Surfacing where the cause isn't (ch. 6)](https://williamopyrchal.com/mro_howitworks_book#ch-06), [The generator (ch. 7)](https://williamopyrchal.com/mro_howitworks_book#ch-07) | | Gives dwell and work in progress a physical meaning, and gives the couplings a basis |
| D3 | *Manufacturing Systems walkthrough*: [Change and how it propagates (ch. 27)](https://williamopyrchal.com/manufacturing_systems_walkthrough#ch-27), [The process: routings and travelers (ch. 18)](https://williamopyrchal.com/manufacturing_systems_walkthrough#ch-18), and the Siemens Teamcenter change management docs | *MRO: How It Works*: [Stages, kept apart (ch. 8)](https://williamopyrchal.com/mro_howitworks_book#ch-08) | Geirhos et al. 2020, *Shortcut Learning in Deep Neural Networks* | The root of the ECO churn disturbance, and the risk my rationale names |
| D4 | *Manufacturing Systems walkthrough*: [Cross-cutting subsystems: quality (ch. 23)](https://williamopyrchal.com/manufacturing_systems_walkthrough#ch-23), and the Epsilon3 docs on procedures, nonconformances and requalification (thin in the walkthrough) | *MRO: How It Works*: [Why they must be read together (ch. 10)](https://williamopyrchal.com/mro_howitworks_book#ch-10) | Davis & Goadrich 2006, on precision and recall vs. ROC curves, and Montgomery, *Introduction to Statistical Quality Control*, the chapter on exponentially weighted moving average and cumulative sum charts | Builds the "dashboard" fairly and sets up the false alarm framing |
| Sat Dec 5 | *Manufacturing Systems walkthrough*: [Space, rockets and satellites (ch. 32)](https://williamopyrchal.com/manufacturing_systems_walkthrough#ch-32) | *MRO: How It Works*: [Reading the systems as one sequence (ch. 9)](https://williamopyrchal.com/mro_howitworks_book#ch-09), [Attention (ch. 11)](https://williamopyrchal.com/mro_howitworks_book#ch-11) | The Annotated Transformer, and Karpathy, "Let's build GPT: from scratch" | Attention written line by line, the model for my hand built version |
| D5 | *Manufacturing Systems walkthrough*: [How the layers exchange data (ch. 22)](https://williamopyrchal.com/manufacturing_systems_walkthrough#ch-22), [Change and how it propagates (ch. 27)](https://williamopyrchal.com/manufacturing_systems_walkthrough#ch-27) (reread), for the digital thread | *MRO: How It Works*: [The forward prediction (ch. 12)](https://williamopyrchal.com/mro_howitworks_book#ch-12), [How the model learns (ch. 15)](https://williamopyrchal.com/mro_howitworks_book#ch-15), [Precision on sparse labels (ch. 16)](https://williamopyrchal.com/mro_howitworks_book#ch-16) | Vaswani et al. 2017, *Attention Is All You Need*, sections 3.1 to 3.3 | The block I'm putting together, and one engineering change followed through all four systems |
| D6 | *Manufacturing Systems walkthrough*: [Cross-cutting subsystems: quality (ch. 23)](https://williamopyrchal.com/manufacturing_systems_walkthrough#ch-23) (reread): where requalifications come from | *MRO: How It Works*: [Corroboration (ch. 14)](https://williamopyrchal.com/mro_howitworks_book#ch-14), [From prediction to a ranked queue (ch. 17)](https://williamopyrchal.com/mro_howitworks_book#ch-17) | | The gate's events, and why a deterministic layer stays outside the model |
| D7 | *Manufacturing Systems walkthrough*: [High-mix, low-volume manufacturing (ch. 33)](https://williamopyrchal.com/manufacturing_systems_walkthrough#ch-33), to write the realism gaps against | *MRO: How It Works*: [The backward explanation (ch. 13)](https://williamopyrchal.com/mro_howitworks_book#ch-13), [Calibration (ch. 18)](https://williamopyrchal.com/mro_howitworks_book#ch-18), [What the output claims (ch. 19)](https://williamopyrchal.com/mro_howitworks_book#ch-19) | Guo et al. 2017, *On Calibration of Modern Neural Networks*; Sundararajan et al. 2017, *Axiomatic Attribution for Deep Networks*; Lundberg & Lee 2017 (SHAP); Adebayo et al. 2018, *Sanity Checks for Saliency Maps*; Jain & Wallace 2019 and Wiegreffe & Pinter 2019 on attention as explanation | Temperature scaling, integrated gradients, and the debate behind floor commitment three |
| D8 | The system note I understand least | *MRO: How It Works*: [Why they must be read together (ch. 10)](https://williamopyrchal.com/mro_howitworks_book#ch-10), [Precision on sparse labels (ch. 16)](https://williamopyrchal.com/mro_howitworks_book#ch-16), reread against the ablation results | Any short primer on ablation studies, and a reread of Geirhos | Turns the rationale's claims into tests |
| D9 | | *MRO: How It Works*: [Presenting the advisory (ch. 20)](https://williamopyrchal.com/mro_howitworks_book#ch-20), [The commitments (ch. 21)](https://williamopyrchal.com/mro_howitworks_book#ch-21) | | The export and the interface checks |
| After v1 | | | Zerveas et al. 2021, *A Transformer-based Framework for Multivariate Time Series Representation Learning* | Masked pretraining, the answer I put on hold for sparse labels |
