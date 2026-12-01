# Architecture

The frozen contracts live in `contracts/contracts.toml`; every module reads them from there. Any change after Dec 1, 2026 gets a dated entry in the decision log below.

## Frozen contracts (Dec 1, 2026)

| Section | Key | Value | Meaning |
| --- | --- | --- | --- |
| channels | `model` | `receipt_lateness`, `receipt_variance`, `dwell`, `cycle_time`, `wip`, `eco_churn` | The six model inputs, in this fixed order: the last dimension of the (B, 60, 6) input |
| channels | `systems` | D365, D365, Opcenter, Opcenter, Opcenter, Teamcenter | Maps each channel to its system, so attribution can be summed by system |
| channels | `gate_events` | `requalification` | Epsilon3, read only by the corroboration gate; never a model input |
| channels | `cost` | `labor`, `idle_time`, `expedite_freight` | Daily cost per cell, read only by cost alignment; never a model input |
| labels | `fields` | `slipped`, `slip_size`, `root`, `onset` | Used by the eval harness only; never a model input |
| timing | `unit_of_prediction` | `sn_x_stage` | One build stage of one serial number |
| timing | `time_step` | `working_day` | One input row per working day |
| timing | `input_window_days` | 60 | The model sees the 60 working days ending at the prediction point |
| timing | `prediction_point_days_before_planned` | 21 | Predict 21 working days before planned stage completion |
| timing | `slip_threshold_days` | 5 | Slipped means completion more than 5 working days after planned |
| timing | `eco_churn_trailing_days` | 20 | `eco_churn` counts ECO releases on the stage's part families over the last 20 working days |
| model | `blocks`, `heads`, `d_model` | 2, 4, 64 | Transformer size |
| model | `pooling` | `cls` | A CLS token summarizes the sequence into one logit |
| model | `loss` | `bce_pos_weight` | Binary cross-entropy, weighted toward the rare slips |
| model | `calibration` | `temperature_scaling` | Fit on the calibrate split only |
| model | `attribution` | `integrated_gradients`, `gradient_shap` | Importance, not cause. These names are the keys of `Advisory.attribution_by_system` |
| cost_effect | `sd_above_baseline` | 2.0 | A cell's daily cost more than 2 SD above its own baseline, while none of its Opcenter channels crosses a control limit |
| evaluation | `false_alarm_ceiling` | 0.05 | At most 5% of non-slipping stages flagged |
| evaluation | `primary_metric` | `recall_at_ceiling` | Recall at the ceiling; lead time is secondary |
| evaluation | `bootstrap_ci` | 0.95 | 95% bootstrap confidence intervals |
| splits | `train`, `val`, `calibrate`, `test` | Seeds 0–9,999; 10,000–11,999; 12,000–13,999; 14,000–15,999 | Disjoint seed ranges, inclusive. Test is opened once, on D9 |
| decisions | `sparse_routing` | `eco_churn_to_model_requal_to_gate` | ECO churn is a model input; requalifications go to the gate only |
| decisions | `gate_window_days` | `open` | Decided on D6 from val only |
| decisions | `disturbance_b_root` | `model_read_system` | B's root is in D365, Opcenter or Teamcenter |

The output record, `Advisory`, is defined in `contracts/advisory.py`.

## Decision log

**2026-11-30 · Training objective.** Binary classification per stage: at 21 working days before planned completion, predict whether the stage finishes more than 5 working days late. Attribution is integrated gradients plus GradientShap on the same trained model, so nothing is trained jointly. This closes the rationale's open question about joint training.

**2026-11-30 · ECO churn feeds the model; requalifications feed only the gate.** Teamcenter and Epsilon3 both emit discrete events, so each could be either a model input or corroborating evidence for the gate. Two alternatives were rejected. Sending both to the gate would mean attribution could never point at Teamcenter, losing the ECO churn → supplier variance → dwell chain. Sending both to the model would leave the gate only re-checking what the model already read. So the model reads ECO churn as a sixth daily channel, and only the corroboration gate reads requalifications. In the generator, requalifications follow ECOs, so the gate's added value is measured on val (pass rate, hit rate with and without it), not assumed. This departs from the design rationale, which had all discrete events corroborating.

**2026-11-30 · Pretraining deferred.** The rationale proposed pretraining on unlabeled streams to cope with scarce labels. Synthetic data gives plenty of labels, so v1 skips it. The Dec 10 label-count test (10, 30, 100, all positives) decides: if recall collapses at 10 to 30 positives, pretraining is the first post-v1 item.

**2026-11-30 · Cost alignment in v1.** A deterministic step lines a flagged stage up with cost rising at a cell on its routing whose own flow channels stay inside their limits. Cost is never a model input. Its evidence is the share of flagged stages with a cost effect, against the same share on non-slipping stages.

**2026-11-30 · Disturbance B.** Its root goes in a system the model reads, so the attribution-root check applies. Because the gate requires a requalification, B is reported with and without the gate.

**2026-12-01 · Contracts frozen** as listed above, in `contracts/contracts.toml`.

**2026-12-01 · ECO churn as a trailing 20-day count.** `eco_churn` counts ECO releases on the stage's part families over the last 20 working days, not per day. A daily count is mostly zeros; the trailing count behaves like the other dense channels for both the model and the dashboard baseline. The plan's contracts table is updated to match.

**2026-12-01 · Split sizes.** Train has 10,000 stages; val, calibrate and test have 2,000 each. At a slip rate near 10%, that gives about 200 slipped stages per split, enough for usable confidence intervals on recall at the ceiling.

**2026-12-01 · No generator code exists.** The case study's scenario is hand-scripted. D2 builds the generator from scratch, as the plan already scopes it. The logistic baseline is cut only if D2 runs past 5:30.

**2026-12-01 · The interface is a prototype.** It exists with scripted values. Its code moves into `ui/`, and D9 replaces the scripted values with real exported advisories.

**2026-12-01 · Labels, calibration and attribution recorded in the config.** The label fields are listed so a test can check that they never reach the model. Temperature scaling and the two attribution methods are named, and the method names are the keys of `Advisory.attribution_by_system`.
