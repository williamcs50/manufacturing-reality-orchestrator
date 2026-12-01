# Architecture

The frozen contracts live in `contracts/contracts.toml`; every module reads them from there. Any change after Dec 1, 2026 gets a dated entry in the decision log below.

## Frozen contracts (Dec 1, 2026)

| Section | Key | Value | Meaning |
| --- | --- | --- | --- |
| channels | `model` | `receipt_lateness`, `receipt_variance`, `dwell`, `cycle_time`, `wip`, `eco_churn` | The six model inputs, in this fixed order: the last dimension of the (B, 60, 6) input |
| channels | `systems` | D365, D365, Opcenter, Opcenter, Opcenter, Teamcenter | Maps each channel to its system, so attribution can be summed by system |
| channels | `gate_events` | `requalification` | Epsilon3, read only by the corroboration gate; never a model input |
| channels | `cost` | `labor`, `idle_time`, `expedite_freight` | Daily cost per cell, read only by cost alignment; never a model input |
| labels | `fields` | `slipped`, `slip_size`, `root`, `onset`, `affected_cells` | Used by the eval harness only; never a model input |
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
| evaluation | `ece_max` | 0.05 | Calibration passes if ECE on test, after temperature scaling, is at most 0.05 |
| splits | `train`, `val`, `calibrate`, `test` | Seeds 0–9,999; 10,000–11,999; 12,000–13,999; 14,000–15,999 | Disjoint seed ranges, inclusive. Test is opened once, on D9 |
| decisions | `sparse_routing` | `eco_churn_to_model_requal_to_gate` | ECO churn is a model input; requalifications go to the gate only |
| decisions | `gate_window_days` | `open` | Decided on D6 from val only |
| decisions | `held_out_disturbance` | `d365_supplier_capacity_loss` | One supplier gradually loses capacity; no ECO churn; requalifications at a lower rate than the ECO-churn disturbance |
| decisions | `training_seeds` | 0, 1, 2 | Every claim must hold on all 3 seeds; all 3 run on test and are reported |
| decisions | `gate1_test` | `paired_bootstrap_recall_difference_ci_above_zero` | Beats the dashboard if the 95% paired bootstrap CI of the recall difference lies above 0 |

The output record, `Advisory`, is defined in `contracts/advisory.py`.

## Decision log

**2026-11-30 · Training objective.** Binary classification per stage: at 21 working days before planned completion, predict whether the stage finishes more than 5 working days late. Attribution is integrated gradients plus GradientShap on the same trained model, so nothing is trained jointly. This closes the rationale's open question about joint training.

**2026-11-30 · ECO churn feeds the model; requalifications feed only the gate.** Teamcenter and Epsilon3 both emit discrete events, so each could be either a model input or corroborating evidence for the gate. Two alternatives were rejected. Sending both to the gate would mean attribution could never point at Teamcenter, losing the ECO churn → supplier variance → dwell chain. Sending both to the model would leave the gate only re-checking what the model already read. So the model reads ECO churn as a sixth daily channel, and only the corroboration gate reads requalifications. In the generator, requalifications follow ECOs, so the gate's added value is measured on val (pass rate, hit rate with and without it), not assumed. This departs from the design rationale, which had all discrete events corroborating.

**2026-11-30 · Pretraining deferred.** The rationale proposed pretraining on unlabeled streams to cope with scarce labels. Synthetic data gives plenty of labels, so v1 skips it. The Dec 10 label-count test (10, 30, 100, all positives) decides: if recall collapses at 10 to 30 positives, pretraining is the first post-v1 item.

**2026-11-30 · Cost alignment in v1.** A deterministic step lines a flagged stage up with cost rising at a cell on its routing whose own flow channels stay inside their limits. Cost is never a model input. Its evidence is the share of flagged stages with a cost effect, against the same share on non-slipping stages.

**2026-11-30 · The held-out disturbance.** Its root goes in a system the model reads, so the attribution-root check applies. Because the gate requires a requalification, it is reported with and without the gate.

**2026-12-01 · Contracts frozen** as listed above, in `contracts/contracts.toml`.

**2026-12-01 · ECO churn as a trailing 20-day count.** `eco_churn` counts ECO releases on the stage's part families over the last 20 working days, not per day. A daily count is mostly zeros; the trailing count behaves like the other dense channels for both the model and the dashboard baseline. The plan's contracts table is updated to match.

**2026-12-01 · Split sizes.** Train has 10,000 stages; val, calibrate and test have 2,000 each. At a slip rate near 10%, that gives about 200 slipped stages per split, enough for usable confidence intervals on recall at the ceiling.

**2026-12-01 · No generator code exists.** The case study's scenario is hand-scripted. D2 builds the generator from scratch, as the plan already scopes it. The logistic baseline is cut only if D2 runs past 5:30.

**2026-12-01 · The interface is a prototype.** It exists with scripted values. Its code moves into `ui/`, and D9 replaces the scripted values with real exported advisories.

**2026-12-01 · Labels, calibration and attribution recorded in the config.** The label fields are listed so a test can check that they never reach the model. Temperature scaling and the two attribution methods are named, and the method names are the keys of `Advisory.attribution_by_system`.

**2026-12-01 · `affected_cells` label added.** The case study labels each stage with its downstream cost and WIP anomalies, not only the slip. `affected_cells` records the routing cells where the disturbance's effect appeared, so `Advisory.zone_inferred_affected` and cost alignment can be checked against ground truth. Eval only, like the other labels.

**2026-12-01 · Held-out disturbance: supplier capacity loss.** One D365 supplier of a long-lead part family gradually loses capacity. No ECO churn. Some orders move to an alternate source that must be qualified, so B produces requalifications at a lower rate than the ECO-churn disturbance and the gate can still corroborate it. B differs from A in root system and in having no ECO churn, but shares A's downstream path from receipts on, so it tests whether the model learned the downstream signature of a slip rather than "ECO churn is high." Written before the ECO-churn disturbance exists.

**2026-12-01 · Gate 1 judged by a paired bootstrap.** "Beats the dashboard" means the 95% CI of the transformer's recall minus the dashboard's recall, resampling the same stages for both, lies entirely above 0. This replaces "CIs that don't overlap," which ignores that both methods are scored on the same stages.

**2026-12-01 · Calibration bar: ECE ≤ 0.05 on test.** "ECE falls after scaling" alone can pass while a stated 64% still doesn't mean about 64%. The rationale promises that the stated confidence means something, so calibration must also reach ECE at most 0.05 on test.

**2026-12-01 · All 3 seeds must pass.** The transformer is trained with seeds 0, 1 and 2, fixed before training. Gate 1 and the final claim hold only if the paired test passes on every seed. All 3 run on test and are reported. Picking the best seed after seeing val would be a quiet form of tuning, and an average can hide one bad seed.

**2026-12-01 · The primary comparison is ungated, and judged on the ECO-churn disturbance.** The transformer alone is compared with the dashboard, since both are single detectors on the same 6 channels; the gate's effect is reported separately. The claim is judged on the ECO-churn disturbance. B gets the same paired test and is reported as the generalization result, without being required to pass. Bootstrap CIs use 2,000 resamples. If Gate 1 fails on val, changes are allowed and logged, and test still opens once.

**2026-12-01 · Disturbances named by what they are.** "Disturbance A" and "Disturbance B" became the ECO-churn disturbance (training) and the supplier-capacity disturbance (held out), so a first-time reader doesn't need a key. The config key `disturbance_b_root` became `held_out_disturbance`. No values changed.
