# Manufacturing Reality Orchestrator — Two-Week Build & Learning Plan

Nov 30, 2026 · William Opyrchal

## Where you stand and what two weeks buys

The case study page describes an interface and a four-system generator as built, so the first job was getting that code into the repo or confirming it had to be written. D1 settled it: no generator code exists, and the interface is a prototype with scripted values. The window runs from Mon Nov 30 (a planning day, from 11:30) through Sat Dec 12: nine weekdays at 9:00 to 5:30, plus two Saturday mornings at 9:30 to 12:30. After lunches, that is about 81 hours. Tuesday to Friday are assumed to match Monday's hours.

The win condition is one sentence you can defend with numbers: on the same held-out synthetic data, the orchestrator flags stages that later slip at a higher hit rate than per-system dashboards, at a pre-registered false-alarm ceiling, and you report honestly how it does on a second disturbance it never trained on. Everything in the plan either produces that sentence or teaches you why it is true.

| Keep (non-negotiable) | Shrink | Defer to roadmap |
| --- | --- | --- |
| Per-system dashboard baseline on the same data | Disturbances: one root disturbance (ECO churn) for training; the supplier-capacity disturbance only as a held-out test | Self-supervised pretraining on unlabeled streams (reason logged on D1; the Dec 10 label-count test decides) |
| Disjoint train / val / calibrate / test splits, test touched once | Baselines: per-system SPC plus one cross-system logistic regression | Learned influence topology between systems |
| One transformer giving both the forward prediction and its attribution | Hyperparameter search: 3 seeds, no sweeps | Threshold tuned against a real human-cost function |
| Deterministic corroboration gate, kept separate from the model | Interface: replay real exported outputs in the existing Three.js view, not live inference | A real (non-synthetic) data feed |
| Calibrated confidence (temperature scaling) | Systems study: 45 minutes a day, one system at a time | Higher-fidelity process model |
| Deterministic cost alignment at a healthy-looking cell | Attribution methods: integrated gradients plus GradientShap, nothing wider | A richer set of disturbances beyond these two (the case study's next step) |

**Decided Nov 30: the training objective.** The training objective is binary classification per stage. At a prediction point 21 working days before planned completion, the model sees the history up to that point and predicts whether the stage finishes more than 5 working days late. Attribution is integrated gradients run on that same trained model afterward, so there is nothing to train jointly. That closes the rationale's open question about joint training. Label scarcity is tested directly by training on 10, 30, 100 and all positives, rather than assumed.

**Decided Nov 30: ECO churn feeds the model; requalifications feed only the gate.** The model reads Teamcenter ECO churn as a sixth daily channel, beside the five Dynamics 365 and Opcenter streams. Only the gate reads Epsilon3 requalifications. This stays closest to the rationale. The model can learn the churn → variance → dwell chain, and the gate checks a record from a system the model never reads. In the generator, requalifications follow ECOs, so the gate's added value is measured on val, not assumed. The cost: attribution covers three systems, and the Epsilon3 tile in the interface shows gate evidence rather than an attribution weight. Log this in the decision log on D1.

## The two weeks at a glance

Gate 1 lands Tue Dec 8; the test split opens once, on Fri Dec 11.

| | Mon | Tue | Wed | Thu | Fri | Sat |
| --- | --- | --- | --- | --- | --- | --- |
| **Week 1: build the test bench** | Nov 30 · Plan: planning day, no code *(half day)* | Dec 1 · D1 · P0: contracts + repo, README | Dec 2 · D2 · P0: nominal generator | Dec 3 · D3 · P0: disturbances + splits | Dec 4 · D4: baselines + eval harness | Dec 5 · Review: attention by hand *(half day)* |
| **Week 2: from model to result** | Dec 7 · D5 · P1: transformer model | Dec 8 · D6 · P2: evaluate + gate **◆ Gate 1: beats the dashboard on val** | Dec 9 · D7 · P3: calibration + attribution | Dec 10 · D8 · P4: ablations, 3 seeds each | Dec 11 · D9 · P5: **test run, once** + export | Dec 12 · P6: ship v1 + teach-back *(half day)* |

Everything before Gate 1 earns a fair comparison. Everything after it makes that comparison trustworthy and visible.

## Architecture at a glance

v1 is one pipeline cut by kind of work, as the rationale argues. The generator feeds the dense streams and Teamcenter ECO churn to the transformer, and Epsilon3 requalifications to the gate. It also emits a daily cost per cell, which only the cost alignment reads. The model's calibrated probability and its attribution meet the gate's verdict and any cost effects in one advisory. Labels never reach the model. The baselines read the same model inputs, and the eval harness scores everything side by side. The model never sees the requalifications the gate checks.

```mermaid
flowchart TB
    GEN["Generator: four-system process model<br/>disturbance injected at the root; the rest emerges"]
    LAB["Labels<br/>slipped, root, onset — to eval only"]
    DENSE["Model inputs: detect<br/>D365 receipts · Opcenter dwell, cycle time, WIP · Teamcenter ECO churn"]
    SPARSE["Gate evidence: corroborate<br/>Epsilon3 requalifications, unseen by the model"]
    COST["Cell cost: bookkeeping only<br/>Opcenter labor and idle time · D365 expedite freight"]

    subgraph LEARNED["Learned: one trained model"]
        TF["Transformer<br/>60 working days × 6 channels → slip logit"]
        IG["Attribution<br/>IG + GradientShap, share by system"]
        TS["Temperature scaling<br/>calibrated p"]
    end

    subgraph DET["Deterministic: bookkeeping"]
        GATE["Corroboration gate<br/>a flag passes only with a requal in window"]
        ALIGN["Cost alignment<br/>cost moving at a healthy-looking cell"]
        Q["Ranked advisory queue<br/>Advisory JSON → Three.js interface"]
    end

    BASE["Baselines on the same model inputs<br/>per-system SPC (the dashboard) · logistic"]
    EVAL["Eval harness<br/>recall at 5% false alarms · lead time · ECE"]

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
```

## Frozen contracts (D1)

These values freeze on Tue Dec 1, and the code reads them from one config. The numbers are proposed starting values. Change them on D1, then log every later change in the decision log with a date.

| Contract | Value | Used by |
| --- | --- | --- |
| Model channels, fixed order | D365: `receipt_lateness`, `receipt_variance` · Opcenter: `dwell`, `cycle_time`, `wip` · Teamcenter: `eco_churn` (ECO releases on the stage's part families over the last 20 working days) | generator, model, baselines, interface |
| Gate events | Epsilon3: `requalification` (with part family and timestamp); never a model input | generator, corroboration gate, interface |
| Unit of prediction | One build stage of one serial number (SN × stage) | generator, labels, queue |
| Time step | 1 working day | generator, data loaders |
| Input window | The 60 working days ending at the prediction point | model, baselines |
| Prediction point | 21 working days before planned stage completion | labels, eval harness |
| Slip label | Actual completion more than 5 working days after planned | generator, eval harness |
| Model | 2 transformer blocks, 4 heads, d = 64, CLS token, one logit; loss is BCE with `pos_weight` | model |
| Cost signal | Daily cost per cell: Opcenter labor and idle time, D365 expedite freight. Bookkeeping only, never a model input | generator, cost alignment, interface |
| Cost effect | A cell on the stage's routing whose daily cost runs more than 2 SD above its own baseline in the flag window, while none of its Opcenter channels crosses a control limit (threshold fixed in the pre-registration) | cost alignment, eval harness |
| Advisory (output) | `stage_id`, `rank`, `p_calibrated`, `attribution_by_system` (integrated gradients and GradientShap), `gate_passed`, `gate_evidence`, `cost_effects`, `zones_read_from`, `zone_inferred_affected` (drawn as inferred), `look_here`, `description` (correlational wording), `inferred_slip_window` (labeled an estimate) | model, gate, cost alignment, eval harness, interface |
| False-alarm ceiling | At most 5% of non-slipping stages flagged | eval harness, threshold |
| Primary metric | Recall at the ceiling, with a 95% bootstrap CI; lead time is secondary | eval harness |
| Splits | Train / val / calibrate / test from disjoint seed ranges and separate parameter draws | generator, loaders |
| Which sparse system goes where | Decided Nov 30: ECO churn into the model, requalifications to the gate only | model, gate, interface |
| Gate window | Open: decide on Tue Dec 8 (D6) from val only | gate |
| The supplier-capacity disturbance root | In a system the model reads (D365, Opcenter or Teamcenter), so the attribution-root check applies to it too | generator, eval harness |

## How to learn while you build

Build the core by hand, predict before you run, and be able to explain every line AI wrote. One instrument tracks all of it: the ledger in `docs/build-log.md` with three columns (hand-built, delegated and explainable, delegated and not yet understood).

**The daily loop (9:00 to 5:30)**

1. **9:00 Systems study, 45 min.** One manufacturing system or one integration topic a day (named in the day tables). Write one page to `docs/systems/<name>.md`: what the system is the record of, its key objects, what timestamps and events it emits, how the generator models it, and one way the generator is unrealistic.
2. **9:45 Exit test first, 15 min.** Write the day's pass/fail test before any implementation code.
3. **Predict, 2 min, before every run.** Write the number you expect in the day's Expected vs actual table in `docs/build-log.md`. Surprises are where the learning is.
4. **10:00 to 12:15 Build block 1.** The day's hand-built piece, in deep work.
5. **12:15 Lunch, away from the screen.** Start a training run before you go.
6. **1:00 to 4:15 Build block 2.** Pair-programmed and delegated work.
7. **4:15 Review the code AI wrote today, 45 min.** Go through every delegated and paired change listed in today's build-log ledger, in order. (1) Run it: the tests pass, plus one manual check that the output looks right (a plot, a printed shape, a case where you know the answer). (2) Read every line and write its docstring in your own words. (3) Paste the diff and ask Claude to quiz you on it, not explain it. Code that fails or that you can't explain doesn't get committed. Revert it, or log it in the not-yet-understood column, and it's the first task tomorrow.
8. **5:00 to 5:30 Commit and overflow.** Use conventional commit prefixes (`feat:`, `fix:`, `refactor:`, `docs:`, `test:`, `ci:`, `chore:`), and log in the build log which pieces were hand-built, paired or delegated. Use the time only to finish the exit test, never to start something new.

**Saturday (9:30 to 12:30):** a 1-hour weekly review (reread the log, redo one hand-built piece from memory), then one focused block. No new phase starts on a Saturday.

**Who writes what**

| Hand-build (Claude explains and reviews, never writes) | Pair (you write the skeleton, Claude fills or reviews) | Delegate (Claude writes, you prove you understand it) |
| --- | --- | --- |
| Scaled dot-product attention, once from scratch | Generator couplings and disturbance injection | Plotting, CLI and config loading |
| The eval metric: recall at the false-alarm ceiling, lead time | The training loop | Data loaders and batching |
| Temperature scaling | Ablation runs | Bootstrap confidence intervals |
| Integrated gradients | The transformer module after the hand-written attention | JSON export and Three.js wiring |
| The corroboration gate | Per-system SPC baseline | README formatting, CI setup, test scaffolding |
| Cost alignment | Advisory description templates | GradientShap through Captum |

**The merge rule for delegated code.** Merge it only after it passes the 4:15 review and, without looking, you can (1) say in one sentence what it does and write that sentence as its docstring, (2) say what breaks for one bad input, and (3) say why one specific line is there. If you can't, ask Claude to explain it or rewrite it more simply, and don't merge yet.

**Rules that protect the deadline and the learning**

- The not-yet-understood column is empty at the end of each phase, not just at the end.
- Timebox every rabbit hole to 45 minutes, then write the question down and move on. Generator realism and Three.js polish are the likeliest sinks.

## D0 · Mon Nov 30: planning day (11:30 to 5:30)

No implementation code. By 5:30, every decision Tuesday depends on is written down, and the environment imports cleanly.

| Time | Do | Output |
| --- | --- | --- |
| 11:30–12:30 | Confirm the training objective. Draft the pre-registration: slip threshold, prediction point, false-alarm ceiling, primary metric, split seed ranges, and a written spec for the supplier-capacity disturbance with its root in a system the model reads, and whether it produces requalifications, written now, before you know how the ECO-churn disturbance turns out. Also define a cost effect and a healthy-looking cell (see the contracts). | `docs/preregistration.md` (draft; freezes Fri Dec 4) |
| 12:30–1:15 | Lunch | — |
| 1:15–2:15 | Overview of all four systems: what each is the record of, and what it emits. Sort every signal into dense (drifts) or sparse (corroborates). Note where cost lives (Opcenter labor and idle time, D365 expedite freight) and mark it bookkeeping only. | `docs/data-dictionary.md` |
| 2:15–3:00 | Find the generator and interface code from the case study. Read it without changing anything. List what exists, what's missing, and whether D2 is a port or a rewrite. Note whether the case study's "built" list or the README needs correcting. | A gap list in `docs/build-log.md` |
| 3:00–4:00 | **Start the README.** Begin from Claude's draft: thesis, an honest status line (design stage, no model trained), what the system is and isn't, the planned repo map, the two-week roadmap, and links to the rationale, the case study and the textbook. | `README.md`, committed and pushed |
| 4:00–4:30 | Set up the environment: venv, pinned PyTorch, Captum, pytest. | `import torch, captum` runs |
| 4:30–5:10 | Write the `docs/build-log.md` template: one entry per day with Built, Decided, Expected vs actual, Learned, Ledger (hand-built, delegated and explainable, delegated and not yet understood) and Next. | One file, committed |
| 5:10–5:30 | **First AI review.** Check the README draft line by line: is every claim true of the repo as it stands? Fix what isn't, then commit it with a `docs:` prefix, and log it as delegated in the build log. | A README you'd defend |

## Week 1: test bench, baselines, attention by hand (Dec 1 to 5)

Week 1 ends with a test bench you can trust: a coupled four-system generator, a sub-threshold ECO-churn disturbance, disjoint splits, a sealed supplier-capacity disturbance, two baselines to beat, and attention written from scratch. Without the bench, no later number means anything.

| Session | Systems (9:00) | Build | Learn | Exit test (write it first) |
| --- | --- | --- | --- | --- |
| **D1 · Tue Dec 1 — P0 contracts** | **Dynamics 365:** MRP runs, planned vs. actual receipts, lead times | Repo skeleton (`generator/`, `model/`, `evaluation/`, `gate/`, `ui/`, `tests/`, `docs/`), pytest, pinned dependencies, a GitHub Actions job, a `runs/` folder saving config, seed and metrics for every run. Freeze the contracts in one config. The `Advisory` dataclass. `README.md` updated with the repo layout and frozen contracts. `docs/architecture.md` with the contracts and a dated decision log. Bring the generator and interface code into the repo. Log two decisions: ECO churn into the model with requalifications to the gate only, and pretraining deferred (synthetic data gives plenty of labels; the Dec 10 label-count test decides, and if recall collapses at 10 to 30 positives, pretraining is the first post-v1 item). | ISA-95 levels 3 and 4: where ERP stops and MES starts. *Manufacturing Systems walkthrough*: [The layers that emerge (ch. 7)](https://williamopyrchal.com/manufacturing_systems_walkthrough#ch-07), [How the layers exchange data (ch. 22)](https://williamopyrchal.com/manufacturing_systems_walkthrough#ch-22) | Contract tests pass: a dummy batch has shape (B, 60, 6), an `Advisory` round-trips through JSON, and `architecture.md` lists every frozen contract. |
| **D2 · Wed Dec 2 — P0 nominal generator** | **Opcenter:** operations, dwell, WIP, where SPC lives | Nominal process model *(pair)*: supplier receipts with variance, routing operations with cycle time and dwell, WIP, ECO releases and requalifications as random events. Couplings: ECO → revision → supplier requalification lag → receipt variance → starvation and dwell downstream. Stage completion comes out of the process, never drawn directly. A daily cost per cell (labor, idle time, expedite freight), driven by the same couplings and never fed to the model. Run-to-run variation; seeded. | Little's law. Why dwell rises nonlinearly as utilization approaches 1. | Lagged cross-correlation shows the designed couplings at the designed lags. Little's law holds on nominal runs within 10%. A starved cell's cost rises while its own flow channels stay inside their limits. Seeded runs reproduce exactly. |
| **D3 · Thu Dec 3 — P0 disturbances + splits** | **Teamcenter:** ECO lifecycle, BOM revisions, effectivity | The ECO-churn disturbance *(pair)*: elevated ECO churn on one long-lead part family, injected at the root only, so propagation comes from the couplings. Labels: slipped, slip size, root, onset. Disjoint splits from separate seed ranges and parameter draws. Build the supplier-capacity disturbance to Monday's spec, generate test copies only, and lock the test loader behind a flag only the D9 script sets. | Shortcut learning: how a model can latch onto a quirk of the generator | In at least 80% of disturbed stages, no single channel, `eco_churn` included, crosses its per-system control limit before the prediction point. Split seeds never overlap (asserted). The test loader refuses without the flag. |
| **D4 · Fri Dec 4 — Baselines + eval harness** | **Epsilon3:** procedures, nonconformances, requalification | Eval harness *(hand)*: recall at the false-alarm ceiling, lead time, bootstrap CI. Baseline 1, "the dashboard": EWMA or CUSUM per channel, flag if any fires *(pair)*. Baseline 2: cross-system logistic regression on windowed features *(delegate)*. Before 5:00, freeze `docs/preregistration.md` with the final disturbance magnitudes, before any model exists. | Precision-recall vs. ROC for rare events. EWMA and CUSUM. | The harness reports all metrics for both baselines on val. The dashboard baseline misses most disturbed stages at the ceiling. If it catches them, the ECO-churn disturbance is too obvious: retune on val, one 45-minute timebox. |
| **Sat Dec 5 · 9:30–12:30 — Review + attention by hand** | *Manufacturing Systems walkthrough*: [Space, rockets and satellites (ch. 32)](https://williamopyrchal.com/manufacturing_systems_walkthrough#ch-32), 30 min | 1-hour weekly review. Then scaled dot-product attention from scratch in plain PyTorch tensors *(hand)*, checked against `nn.MultiheadAttention`. Pure learning block, no deadline pressure. | Q, K, V; attention as a soft lookup | Hand-written attention matches the library to 1e-5 on random inputs, masks included. |

## Week 2: model, gate, calibration, attribution, ship (Dec 7 to 12)

Week 2 builds the model on the bench, then turns a working detector into a result you can defend. It beats the dashboard, its confidence means something, its attribution is checked against ground truth, and it shows up in the interface. The test split is opened exactly once, on Fri Dec 11.

| Session | Systems (9:00) | Build | Learn | Exit test (write it first) |
| --- | --- | --- | --- | --- |
| **D5 · Mon Dec 7 — P1 model** | **Digital thread:** trace one ECO from Teamcenter to D365 to Opcenter to Epsilon3. Do the generator's couplings match? | Morning: a walking skeleton, the smallest model that takes one batch through to an `Advisory`. Afternoon: the full transformer *(pair, with your Saturday attention inside)*: a per-timestep linear embedding of the 6 channels, learned positions, CLS token, 2 blocks, one logit, BCE with `pos_weight`. Overfit 32 samples before training on everything. | Class imbalance and `pos_weight`. Reading a loss curve. | Overfits 32 samples to near-zero loss. On full data, val loss falls and the model beats predicting the base rate. |
| **D6 · Tue Dec 8 — P2 evaluate + gate** | *Manufacturing Systems walkthrough*: [Cross-cutting subsystems: quality (ch. 23)](https://williamopyrchal.com/manufacturing_systems_walkthrough#ch-23), reread: where requalifications come from | Train 3 seeds. Run the harness against both baselines on val. Corroboration gate *(hand)*: a pure function that passes a flag only if an Epsilon3 requalification on the stage's part family falls in the window. Pick its window from val, log the choice, and measure hit rate with and without it. Late afternoon: cost alignment *(hand)*: for each flagged stage, list the cells on its routing that show a cost effect in the same window. | Variance across seeds. Why a deterministic layer stays outside the model. | **Gate 1:** the transformer's recall at the ceiling beats the dashboard baseline on val: the 95% paired bootstrap CI of the recall difference lies above 0, on all 3 seeds, transformer ungated. Report the logistic baseline beside it either way. Miss it: spend D7 morning fixing and cut the attention comparison. Cost alignment reports the share of flagged ECO-churn-disturbance stages with a cost effect at a healthy-looking cell, and the same share on non-slipping stages. |
| **D7 · Wed Dec 9 — P3 calibration + attribution** | Write `docs/systems/realism-gaps.md`: where the generator departs from the real systems | Morning: temperature scaling *(hand)* on the calibrate split, a reliability diagram, ECE with a bootstrap CI; set the flag threshold from the ceiling. Afternoon: integrated gradients *(hand, ~20 lines)*, checked against Captum, summed per system, compared with the generator's true root, and summed per system per week, to check that Teamcenter's attribution peaks before D365's, which peaks before Opcenter's; GradientShap from Captum *(delegate)* beside it, with how closely the two agree on each system's share; a model-randomization sanity check; a comparison with raw attention weights. | Calibration vs. accuracy. Attribution axioms. SHAP values. Why attention weights aren't an explanation. | ECE falls after scaling (on test it must be at most 0.05, checked on D9). Your IG matches Captum to 1e-4, and attributions sum to F(x) − F(baseline). The share of correctly flagged stages whose top system is the true root is reported, whatever it is, along with IG–GradientShap agreement and the peak order by system (the ECO-churn disturbance). |
| **D8 · Thu Dec 10 — P4 ablations** | Reread the system note you understand least (from `docs/build-log.md`) | Write a prediction for each first. Label-count curve: train on 10, 30, 100 and all positives. Shuffled time order: if shuffling doesn't hurt, the rationale's claim that order matters is in trouble. Drop one system at a time (if time). 3 seeds each *(pair)*. | How an ablation turns a claim into a test | An ablation table with mean ± spread, and a one-paragraph verdict for each, including the ones that go against the thesis. |
| **D9 · Fri Dec 11 — P5 the one test run + export** | — (protect the test run) | Morning: freeze the model, gate and threshold. Run the test split once, on both disturbances. Record the numbers. Afternoon: export `Advisory` JSON from real test stages *(delegate)*, with description templates *(pair)* and the inferred slip window (the middle half of slip sizes among calibration-split stages flagged at similar confidence, labeled an estimate). Replay it in the interface, replacing the illustrative values. | Writing results a skeptic can check: what was held out, what was tuned | A final test table: transformer vs. dashboard vs. logistic on recall at the ceiling, lead time, ECE and attribution-root match, for both disturbances, with the supplier-capacity disturbance reported with and without the gate. No retraining after this. At least one exported stage where the advisory forms before any per-system limit trips. Every exported advisory has every field filled, and no description uses causal words ("caused", "because", "due to"). The interface draws the inferred zone dashed, distinct from the zones read from. |
| **Sat Dec 12 · 9:30–12:30 — P6 ship** | — | 1-hour weekly review. README finished (thesis, status, quickstart, results table, links). A Results section and "What I learned" in the design rationale. Case study status updated with real numbers, failures included, and its "built" list matching the repo. Tag `v1`. Last 30 min: a no-notes teach-back, with Claude interviewing you on the repo. | Explaining the whole system without notes | A stranger can clone, run one command, and reproduce the val numbers. The not-yet-understood column is empty. |

## How the plan meets the design requirements

Every requirement in the design rationale and the case study maps to a day and a test. Items the case study already lists as next steps stay post-v1.

| Requirement | Source | Where | Proven by |
| --- | --- | --- | --- |
| Beat per-system dashboards at a pre-registered false-alarm ceiling, on a test split touched once | Rationale (floor 1); case study | D4, D6, D9 | Final test table with CIs |
| Find the cross-system, sub-threshold pattern with attention over one sequence per stage | Rationale | ECO churn as a model input; D3, D5 | D3 sub-threshold test; D8 shuffled-order and drop-one-system ablations |
| Forward prediction and backward attribution from one trained model | Rationale; case study | D5, D7 | IG matches Captum; attributions sum to F(x) − F(baseline); root match |
| Attribution by SHAP and gradient methods | Case study | D7 | IG–GradientShap agreement reported |
| Attribution shown as a chain over time (ECO churn → supplier variance → mill dwell) | Case study | D7 | Peak order of attribution by system (the ECO-churn disturbance) |
| Importance, not cause, stated in the output | Rationale (floor 3) | D9 | No causal words in any description |
| Deterministic corroboration by a discrete event | Rationale; case study | D6 | Hit rate with and without the gate |
| Deterministic cost alignment at a healthy-looking cell | Rationale | D2, D6 | Share of flagged stages with a cost effect, against the same share on non-slipping stages |
| Calibrated confidence by temperature scaling on a held-apart split | Rationale | D7 | ECE and reliability diagram |
| Disjoint splits, test touched once, labels kept out of the model | Rationale (floor 2) | D3 | Asserted seed ranges; flag-locked test loader |
| One root disturbance whose downstream effects emerge from the couplings | Rationale; case study | D2, D3 | Lagged correlation at the designed lags |
| A second, structurally different disturbance | Rationale | D3 built, D9 tested | The supplier-capacity disturbance row in the final table, with and without the gate |
| Advises, never acts | Rationale (floor 4) | All | Output is read-only JSON; no write path to any planning system |
| Legible interface: certainty, system tiles, zones in two roles, queue, description, place to look, planned vs. inferred schedule | Rationale (floor 5); case study | D9 | Every field filled in every exported advisory |
| Pretrain on unlabeled data, then fine-tune on scarce labels | Rationale | Deferred, logged D1 | D8 label-count curve |
| Richer disturbances, human-cost threshold, learned influence topology | Case study (next steps) | Post-v1 | — |

## Done, risks, and what to cut

v1 is done when every box below is ticked. If you fall behind, cut from the top of the cut list and never touch the five floor commitments.

**Definition of done**

- [ ] The final test table shows the transformer's recall at the pre-registered ceiling against the dashboard baseline, with CIs, on the ECO-churn disturbance
- [ ] The supplier-capacity disturbance results are reported, whatever they show
- [ ] Flags pass through the deterministic gate, and its effect on hit rate is measured
- [ ] The calibration check passes on the calibrate split, and ECE on test is at most 0.05
- [ ] Attribution (integrated gradients and GradientShap) is reported against the generator's true root and framed as importance, not cause
- [ ] Cost alignment reports cost effects at healthy-looking cells
- [ ] Every advisory carries the interface fields: zones read from and inferred affected, a place to look, a correlational description and an estimated slip window
- [ ] The interface replays real exported advisories, not scripted values
- [ ] The repo reproduces the val numbers from one command, and the README states status honestly
- [ ] The ledger's not-yet-understood column is empty

**Risks**

| Risk | Early sign | Response |
| --- | --- | --- |
| The generator code from the case study isn't usable | Nov 30's 2:15 read-through | D2 becomes a rewrite: cut the logistic baseline to win back time |
| Disturbance too obvious or too faint | D4: the dashboard catches everything, or later the model catches nothing | Retune magnitudes on val only, one 45-minute timebox, then pick the middle setting |
| Generator realism eats Week 1 | D2 runs past 5:30 | Freeze at "plausible and coupled". Realism gaps go in a doc, and fidelity goes on the roadmap |
| The model learns a generator quirk | Strong on the ECO-churn disturbance, near-chance on the supplier-capacity one | That is a finding, not a failure: report it. Don't tune on the supplier-capacity disturbance |
| Training unstable on rare positives | D5 loss doesn't settle | Normalize per channel, check `pos_weight`, shrink d to 32 |
| Peeking at the test split | Any urge to "just check" before D9 | The loader asserts a flag only the D9 script sets |
| D6 overloaded (evaluation + gate + cost alignment) | Gate not done by 3:00 | Move cost alignment to D8 morning; it is deterministic and needs no retraining |
| D7 overloaded (calibration + attribution) | Calibration not done by lunch | Drop the raw-attention comparison first |
| Interface polish rabbit hole | D9 afternoon runs past 4:15 | Ship one real stage in the interface; polish is post-v1 |
| Delegated code piles up unexplained | The not-yet-understood column grows two days running | Stop delegating until the column is clear |

**Cut list (cut from the top first)**

1. The raw-attention vs. IG comparison on D7 (state it as an open question)
2. The drop-one-system ablation on D8 (keep label count and shuffled order)
3. GradientShap on D7 (then change the case study's wording to "gradient methods")
4. The cross-system logistic baseline (keep the dashboard baseline)
5. Interface integration (ship static plots of real advisories instead; the `Advisory` fields stay)

Never cut: the dashboard comparison, disjoint splits, the single test run, the supplier-capacity disturbance report, calibration, cost alignment.

## Learning resources by session

One reading per slot is enough. Read only until you can state the idea in two sentences, then build. Two of your own books carry most of it:

- **[Manufacturing Systems walkthrough](https://williamopyrchal.com/manufacturing_systems_walkthrough)** (37 chapters): the manufacturing side. It doesn't cover Little's law, nonconformances or requalification in depth, so those slots keep an outside source.
- **[MRO: How It Works](https://williamopyrchal.com/mro_howitworks_book)** (21 short chapters): this project's own explainer. Each day reads the chapters for the piece being built, then checks the book still matches what was decided.

Neither book covers transformers, attribution or calibration in depth, so the ML column fills that gap.

| Session | Manufacturing systems (9:00) | How It Works | ML and methods | Why this one |
| --- | --- | --- | --- | --- |
| D0 (Nov 30) | *Manufacturing Systems walkthrough*: [The layers that emerge (ch. 7)](https://williamopyrchal.com/manufacturing_systems_walkthrough#ch-07), [Execution: MES (ch. 17)](https://williamopyrchal.com/manufacturing_systems_walkthrough#ch-17), [Planning: ERP and MRP (ch. 19)](https://williamopyrchal.com/manufacturing_systems_walkthrough#ch-19), skim | *MRO: How It Works*: [What we are trying to catch (ch. 1)](https://williamopyrchal.com/mro_howitworks_book#ch-01), [The idea (ch. 2)](https://williamopyrchal.com/mro_howitworks_book#ch-02), [The four systems (ch. 4)](https://williamopyrchal.com/mro_howitworks_book#ch-04) | The Annotated Transformer, skim only | Sorts the four systems' signals before the data dictionary |
| D1 | *Manufacturing Systems walkthrough*: [Planning: ERP and MRP (ch. 19)](https://williamopyrchal.com/manufacturing_systems_walkthrough#ch-19), [Material flow through the plant (ch. 24)](https://williamopyrchal.com/manufacturing_systems_walkthrough#ch-24); Microsoft Learn: Dynamics 365 master planning | — | — | Where receipt lateness and lead-time drift come from |
| D2 | *Manufacturing Systems walkthrough*: [Execution: MES (ch. 17)](https://williamopyrchal.com/manufacturing_systems_walkthrough#ch-17), [Operational metrics and vocabulary (ch. 28)](https://williamopyrchal.com/manufacturing_systems_walkthrough#ch-28); Hopp & Spearman, *Factory Physics*, Little's law and variability (not in the walkthrough) | *MRO: How It Works*: [Why we simulate (ch. 3)](https://williamopyrchal.com/mro_howitworks_book#ch-03), [One disturbance, propagating (ch. 5)](https://williamopyrchal.com/mro_howitworks_book#ch-05), [Surfacing where the cause isn't (ch. 6)](https://williamopyrchal.com/mro_howitworks_book#ch-06), [The generator (ch. 7)](https://williamopyrchal.com/mro_howitworks_book#ch-07) | — | Gives dwell and WIP a physical meaning and the couplings a basis |
| D3 | *Manufacturing Systems walkthrough*: [Change and how it propagates (ch. 27)](https://williamopyrchal.com/manufacturing_systems_walkthrough#ch-27), [The process: routings and travelers (ch. 18)](https://williamopyrchal.com/manufacturing_systems_walkthrough#ch-18); Siemens Teamcenter change management docs | *MRO: How It Works*: [Stages, kept apart (ch. 8)](https://williamopyrchal.com/mro_howitworks_book#ch-08) | Geirhos et al. 2020, *Shortcut Learning in Deep Neural Networks* | The root of the ECO-churn disturbance, and the risk your rationale names |
| D4 | *Manufacturing Systems walkthrough*: [Cross-cutting subsystems: quality (ch. 23)](https://williamopyrchal.com/manufacturing_systems_walkthrough#ch-23); Epsilon3 docs on procedures, nonconformances and requalification (thin in the walkthrough) | *MRO: How It Works*: [Why they must be read together (ch. 10)](https://williamopyrchal.com/mro_howitworks_book#ch-10) | Davis & Goadrich 2006, PR vs. ROC curves; Montgomery, *Introduction to Statistical Quality Control*, EWMA/CUSUM chapter | Builds the "dashboard" fairly and sets up the false-alarm framing |
| Sat Dec 5 | *Manufacturing Systems walkthrough*: [Space, rockets and satellites (ch. 32)](https://williamopyrchal.com/manufacturing_systems_walkthrough#ch-32) | *MRO: How It Works*: [Reading the systems as one sequence (ch. 9)](https://williamopyrchal.com/mro_howitworks_book#ch-09), [Attention (ch. 11)](https://williamopyrchal.com/mro_howitworks_book#ch-11) | The Annotated Transformer; Karpathy, "Let's build GPT: from scratch" | Attention written line by line, the model for your hand-built version |
| D5 | *Manufacturing Systems walkthrough*: [How the layers exchange data (ch. 22)](https://williamopyrchal.com/manufacturing_systems_walkthrough#ch-22), [Change and how it propagates (ch. 27)](https://williamopyrchal.com/manufacturing_systems_walkthrough#ch-27) (reread), for the digital thread | *MRO: How It Works*: [The forward prediction (ch. 12)](https://williamopyrchal.com/mro_howitworks_book#ch-12), [How the model learns (ch. 15)](https://williamopyrchal.com/mro_howitworks_book#ch-15), [Precision on sparse labels (ch. 16)](https://williamopyrchal.com/mro_howitworks_book#ch-16) | Vaswani et al. 2017, *Attention Is All You Need*, sections 3.1–3.3 | The block you are assembling, and the ECO traced through all four systems |
| D6 | *Manufacturing Systems walkthrough*: [Cross-cutting subsystems: quality (ch. 23)](https://williamopyrchal.com/manufacturing_systems_walkthrough#ch-23) (reread): where requalifications come from | *MRO: How It Works*: [Corroboration (ch. 14)](https://williamopyrchal.com/mro_howitworks_book#ch-14), [From prediction to a ranked queue (ch. 17)](https://williamopyrchal.com/mro_howitworks_book#ch-17) | — | The gate's events and why a deterministic layer stays outside the model |
| D7 | *Manufacturing Systems walkthrough*: [High-mix, low-volume manufacturing (ch. 33)](https://williamopyrchal.com/manufacturing_systems_walkthrough#ch-33), against which to write the realism gaps | *MRO: How It Works*: [The backward explanation (ch. 13)](https://williamopyrchal.com/mro_howitworks_book#ch-13), [Calibration (ch. 18)](https://williamopyrchal.com/mro_howitworks_book#ch-18), [What the output claims (ch. 19)](https://williamopyrchal.com/mro_howitworks_book#ch-19) | Guo et al. 2017, *On Calibration of Modern Neural Networks*; Sundararajan et al. 2017, *Axiomatic Attribution for Deep Networks*; Lundberg & Lee 2017 (SHAP); Adebayo et al. 2018, *Sanity Checks for Saliency Maps*; Jain & Wallace 2019 and Wiegreffe & Pinter 2019 on attention as explanation | Temperature scaling, integrated gradients, and the debate behind floor commitment three |
| D8 | The system note you understand least | *MRO: How It Works*: [Why they must be read together (ch. 10)](https://williamopyrchal.com/mro_howitworks_book#ch-10), [Precision on sparse labels (ch. 16)](https://williamopyrchal.com/mro_howitworks_book#ch-16), reread against the ablation results | Any short primer on ablation studies; reread Geirhos | Turns the rationale's claims into tests |
| D9 | — | *MRO: How It Works*: [Presenting the advisory (ch. 20)](https://williamopyrchal.com/mro_howitworks_book#ch-20), [The commitments (ch. 21)](https://williamopyrchal.com/mro_howitworks_book#ch-21) | — | The export and the interface checks |
| Post-v1 | — | — | Zerveas et al. 2021, *A Transformer-based Framework for Multivariate Time Series Representation Learning* | Masked pretraining, the deferred answer to sparse labels |
