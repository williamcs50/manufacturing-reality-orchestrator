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
| cost_effect | `sd_above_baseline` | 2.0 | A cell's daily cost more than 2 SD above its own baseline on at least half the days in the window, while its Opcenter channels cross their control limits no more often than on nominal runs |
| cost_effect | `min_day_share` | 0.5 | The share of window days that must be above the 2 SD line for a cost effect (added Dec 2) |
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

**2026-12-01 · The primary comparison is ungated, and judged on the ECO-churn disturbance.** The transformer alone is compared with the dashboard, since both are single detectors on the same 6 channels; the gate's effect is reported separately. The claim is judged on the ECO-churn disturbance. The supplier-capacity disturbance gets the same paired test and is reported as the generalization result, without being required to pass. Bootstrap CIs use 2,000 resamples. If Gate 1 fails on val, changes are allowed and logged, and test still opens once.

**2026-12-01 · Disturbances named by what they are.** "Disturbance A" and "Disturbance B" became the ECO-churn disturbance (training) and the supplier-capacity disturbance (held out), so a first-time reader doesn't need a key. The config key `disturbance_b_root` became `held_out_disturbance`. No values changed.

**2026-12-02 · The generator steps one working day at a time and tracks each unit.** Each day runs in a fixed order: receive, process, move, measure. This matches the frozen 1-working-day time step, keeps seeded runs simple to reproduce, and lets stage completion come out of the process. A discrete-event simulation was rejected because the model never sees anything finer than a day. Statistical sampling was rejected because the couplings would be drawn by hand. Daily arrivals and daily capacity are both random, so dwell rises steeply as utilization nears 1. Nothing happens within a day; that goes in `docs/systems/realism-gaps.md` on D7.

**2026-12-02 · One line: 4 cells, 3 part families, 3 suppliers.** Cells in series: receiving, machining (the bottleneck), heat treat, assembly. Each family comes from one supplier. Assembly needs all 3 families, so a short family starves it. Small enough to debug by eye, with a downstream cell that can look healthy while its cost moves.

**2026-12-02 · Designed lags: 5, 5 and 5 working days.** ECO release → requalification → receipt variance → dwell at assembly, each ±1 day of jitter. ECO to variance is 10 days, two working weeks, which matches the rationale's "weeks later." The whole chain is 15 days, well inside the 60-day window, and each gap is a full week, so week-by-week attribution can order the systems on D7. The requalification sits inside the chain so the gate has a real event to corroborate. The lags and the jitter are stored in `GeneratorConfig`; tests read them from there. The lag test cross-correlates raw daily ECO releases, not the trailing `eco_churn` channel, which would smear the peak over 20 days, and allows ±2 days.

**2026-12-02 · A run is four pandas tables.** `family_daily`, `cell_daily`, `events` and `stages`, built once at the end of the run; the daily loop itself is plain Python and NumPy. Named columns make tests and plots readable. Tensors are made only in the data loader on D5.

**2026-12-02 · A run is 260 working days after a 40-day warm-up.** About one factory year of settled data. The warm-up is dropped from every table, and on D3 any stage whose 60-day window overlaps it is dropped too.

**2026-12-02 · Statistical exit tests use 10 fixed seeds.** The lag and Little's law tests pool 10 runs generated once and shared. A fixed seed list makes the tests deterministic: they change result only when the generator changes.

**2026-12-02 · Control limits are mean ± 3 SD, from one shared function.** `control_limits()` computes them per channel, per cell or family, from nominal post-warm-up data, never from val or test. The D2 starvation test, the D3 sub-threshold test and the D4 dashboard all use it. Limits are checked over an event window, not a whole run: nominal data crosses ±3 SD on about 0.27% of days. Known gap: D4's EWMA or CUSUM catches small sustained shifts that ±3 SD misses, so passing D3 doesn't mean the dashboard can't see a disturbance. D4's exit test checks that. Open item for Fri Dec 4: have `control_limits()` support whichever rule the dashboard uses, so the D3 sub-threshold test and the D4 dashboard always apply the same rule to the ECO-churn disturbance.

**2026-12-02 · The starvation fixture cuts one family's receipts by 30%, intermittently, for 20 days.** Assembly is the starved cell. A full stop would collapse its WIP, which crosses a limit by itself. A partial cut is also the realistic case. The cut is fixed before the first run; if it has to change, the new value and the reason are logged. "Cost rises" uses the frozen `sd_above_baseline` of 2.0, the same rule cost alignment uses on D6.

**2026-12-02 · Cost effect, intermittent cut and separate random streams.** A cost effect means daily cost more than 2 SD above the nominal baseline mean on at least half the days in the window. That reads like the pre-registration's "daily cost runs above," and one spike can't satisfy it; the pre-registration now says so exactly, and the share is a new contract key, `min_day_share`, so D6's cost alignment reads the same number. The window mean above 2 SD was rejected as stricter than the wording. The supply cut gets an `active_share` field: on each day in the window, the cut is on with that probability, drawn from the seed, so the test states the intermittency instead of hiding it in the generator. The fixture uses 0.75, the cut on about 3 days in 4: still intermittent, and safely above `min_day_share` of 0.5, so the test doesn't pass or fail on whether cost carries over to off-days. `min_day_share` is the D6 contract and is never lowered to fit a test. The test window starts `variance_to_dwell_lag` days after the cut, the time a shortage takes to reach assembly. Each part of the generator draws from its own random stream, spawned from the seed, so a supply cut doesn't reshuffle noise elsewhere. Nominal and starved runs then differ only by the cut's effects, and the flow check stays a strict "no more crossings than nominal" with no invented margin. Little's law counting: WIP is units in the cell at end of day, and time in cell is completion day minus arrival day, so a unit appears in WIP on exactly as many days as its time in cell.

**2026-12-03 · Generator starting values are untuned first guesses.** Arrival rate, utilization per cell, cycle hours, labor and cost rates, ECO rate, supplier disruption, MRP replenishment and planned lead time are all fields of `GeneratorConfig`. They were picked by reasoning, not fitted. Any change after a test result gets a dated entry with the reason. Machining's utilization starts at 0.85: high enough that queues grow nonlinearly, and below 0.9 so the ECO-churn disturbance can push its load up without passing 1, after which the queue never recovers. At assembly, WIP, completions and time in cell count parts, not finished units, so Little's law compares like with like.

**2026-12-03 · Open: what a stage is.** A stage now runs from its earliest part receipt to assembly, planned at 12 days, so the 21-day prediction point would fall before the stage starts. The plan is longer stages: each serial number's stage needs many assembled units, and several serial numbers share assembly at once, so a stage spans weeks. Planned end must come from a plan, not from what happens: units needed divided by assembly's planned rate for that serial number, plus a planning margin, with planned length around 40 working days. The margin sets the nominal slip rate, so pick a target (for example, 5 to 10% of nominal stages slip by more than 5 days), tune the margin to it on nominal runs, and log both. To be settled before the ECO-churn disturbance and the labels.
