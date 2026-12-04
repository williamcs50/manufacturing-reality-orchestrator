# Architecture

All the frozen contracts live in `contracts/contracts.toml`, and every module reads them from there. Any change after Dec 1, 2026 gets a dated entry in the decision log below.

## Frozen contracts (Dec 1, 2026)

| Section | Key | Value | Meaning |
| --- | --- | --- | --- |
| channels | `model` | `receipt_lateness`, `receipt_variance`, `dwell`, `cycle_time`, `wip`, `eco_churn` | The six model inputs, always in this order. They're the last dimension of the (B, 60, 6) input |
| channels | `systems` | D365, D365, Opcenter, Opcenter, Opcenter, Teamcenter | Which system each channel comes from, so attribution can be added up by system |
| channels | `gate_events` | `requalification` | Comes from Epsilon3 and is only read by the corroboration gate. Never a model input |
| channels | `cost` | `labor`, `idle_time`, `expedite_freight` | Daily cost per cell, only read by cost alignment. Never a model input |
| labels | `fields` | `slipped`, `slip_size`, `root`, `onset`, `affected_cells` | Only used by the evaluation harness. Never a model input |
| timing | `unit_of_prediction` | `sn_x_stage` | One build stage of one serial number |
| timing | `time_step` | `working_day` | One input row per working day |
| timing | `input_window_days` | 60 | The model sees the 60 working days that end at the prediction point |
| timing | `prediction_point_days_before_planned` | 21 | Predict 21 working days before the stage's planned completion |
| timing | `slip_threshold_days` | 5 | A stage counts as slipped if it finishes more than 5 working days after plan |
| timing | `eco_churn_trailing_days` | 20 | `eco_churn` counts engineering change order releases on the stage's part families over the last 20 working days |
| model | `blocks`, `heads`, `d_model` | 2, 4, 64 | Transformer size |
| model | `pooling` | `cls` | A CLS token summarizes the whole sequence into one logit |
| model | `loss` | `bce_pos_weight` | Binary cross entropy, weighted toward the rare slips |
| model | `calibration` | `temperature_scaling` | Fit on the calibrate split only |
| model | `attribution` | `integrated_gradients`, `gradient_shap` | Importance, not cause. These names are the keys of `Advisory.attribution_by_system` |
| cost_effect | `sd_above_baseline` | 2.0 | A cell's daily cost is more than 2 standard deviations above its own baseline on at least half the days in the window, while its Opcenter channels cross their control limits no more often than on nominal runs |
| cost_effect | `min_day_share` | 0.5 | The share of window days that have to be above the 2 standard deviation line to count as a cost effect (added Dec 2) |
| evaluation | `false_alarm_ceiling` | 0.05 | At most 5% of stages that don't slip get flagged |
| evaluation | `primary_metric` | `recall_at_ceiling` | Recall at the ceiling. Lead time is secondary |
| evaluation | `bootstrap_ci` | 0.95 | 95% bootstrap confidence intervals |
| evaluation | `ece_max` | 0.05 | Calibration passes if expected calibration error on test, after temperature scaling, is 0.05 or less |
| splits | `train`, `val`, `calibrate`, `test` | Seeds 0 to 9,999, 10,000 to 11,999, 12,000 to 13,999 and 14,000 to 15,999 | Separate seed ranges, ends included. Test gets opened once, on D9 |
| decisions | `sparse_routing` | `eco_churn_to_model_requal_to_gate` | Engineering change churn is a model input, and requalifications only go to the gate |
| decisions | `gate_window_days` | `open` | Decided on D6, using val only |
| decisions | `held_out_disturbance` | `d365_supplier_capacity_loss` | One supplier slowly loses capacity, with no engineering change churn and fewer requalifications than the ECO churn disturbance |
| decisions | `training_seeds` | 0, 1, 2 | Every claim has to hold on all 3 seeds. All 3 run on test and get reported |
| decisions | `gate1_test` | `paired_bootstrap_recall_difference_ci_above_zero` | The transformer beats the dashboard if the 95% paired bootstrap confidence interval of the recall difference sits above 0 |

The output record, `Advisory`, is defined in `contracts/advisory.py`.

## Decision log

**2026-11-30 · Training objective.** Binary classification per stage. At 21 working days before planned completion, predict whether the stage finishes more than 5 working days late. Attribution uses integrated gradients plus GradientShap on that same trained model, so nothing has to be trained jointly. That answers the rationale's open question about joint training.

**2026-11-30 · Engineering change churn feeds the model, and requalifications only feed the gate.** Teamcenter and Epsilon3 both produce discrete events, so either one could be a model input or evidence for the gate. I rejected two other options. Sending both to the gate would mean attribution could never point at Teamcenter, and I'd lose the engineering change → supplier variance → dwell chain. Sending both to the model would leave the gate just rechecking what the model already saw. So the model reads engineering change churn as a sixth daily channel, and only the gate reads requalifications. In the generator, requalifications follow engineering changes, so how much the gate actually adds gets measured on val (pass rate, and hit rate with and without it) instead of assumed. This is a change from the design rationale, where every discrete event went to corroboration.

**2026-11-30 · Pretraining is on hold.** The rationale suggested pretraining on unlabeled streams because labels would be scarce. Synthetic data gives plenty of labels, so v1 skips it. The Dec 10 label count test (10, 30, 100, then all positives) decides. If recall falls apart at 10 to 30 positives, pretraining is the first thing after v1.

**2026-11-30 · Cost alignment is in v1.** A deterministic step matches a flagged stage with cost rising at a cell on its routing whose own flow channels stay inside their limits. Cost is never a model input. The evidence is the share of flagged stages with a cost effect, compared with the same share on stages that don't slip.

**2026-11-30 · The held out disturbance.** Its root goes in a system the model reads, so the attribution root check still applies. The gate needs a requalification to pass anything, so this disturbance gets reported with and without the gate.

**2026-12-01 · Contracts frozen** as listed above, in `contracts/contracts.toml`.

**2026-12-01 · Engineering change churn is a trailing 20 day count.** `eco_churn` counts engineering change releases on the stage's part families over the last 20 working days, not per day. A daily count would be almost all zeros. The trailing count behaves like the other daily channels, for both the model and the dashboard baseline. The plan's contracts table was updated to match.

**2026-12-01 · Split sizes.** Train has 10,000 stages, and val, calibrate and test have 2,000 each. With a slip rate around 10%, that's about 200 slipped stages per split, which is enough for useful confidence intervals on recall at the ceiling.

**2026-12-01 · There's no generator code yet.** The case study's scenario was scripted by hand. D2 builds the generator from scratch, which is how the plan already scoped it. The logistic baseline only gets cut if D2 runs past 5:30.

**2026-12-01 · The interface is a prototype.** It runs on scripted values. Its code moves into `ui/`, and D9 swaps the scripted values for real exported advisories.

**2026-12-01 · Labels, calibration and attribution go in the config.** The label fields are listed so a test can check they never reach the model. Temperature scaling and both attribution methods are named, and those method names are the keys of `Advisory.attribution_by_system`.

**2026-12-01 · Added the `affected_cells` label.** The case study labels each stage with its downstream cost and work in progress problems, not just the slip. `affected_cells` records the routing cells where the disturbance showed up, so `Advisory.zone_inferred_affected` and cost alignment can be checked against the truth. Like the other labels, it's only used for evaluation.

**2026-12-01 · The held out disturbance is a supplier losing capacity.** One Dynamics 365 supplier of a long lead part family slowly loses capacity, with no engineering change churn. Some orders move to a backup supplier that has to be qualified first, so this disturbance still produces requalifications, just fewer than the ECO churn disturbance, and the gate can still back it up. It differs from the ECO churn disturbance in its root system and in having no engineering change churn, but it follows the same downstream path from receipts onward. That tests whether the model learned what a slip looks like downstream, rather than just "engineering change churn is high." I wrote this before the ECO churn disturbance existed.

**2026-12-01 · Gate 1 uses a paired bootstrap.** "Beats the dashboard" means the 95% confidence interval of the transformer's recall minus the dashboard's recall, resampling the same stages for both, sits entirely above 0. This replaces "confidence intervals that don't overlap," which ignores that both methods are scored on the same stages.

**2026-12-01 · Calibration bar: expected calibration error of 0.05 or less on test.** "The error drops after scaling" can pass while a stated 64% still doesn't mean about 64%. The rationale promises the confidence actually means something, so calibration also has to get expected calibration error to 0.05 or less on test.

**2026-12-01 · All 3 seeds have to pass.** The transformer is trained with seeds 0, 1 and 2, picked before training. Gate 1 and the final claim only hold if the paired test passes on every seed. All 3 run on test and get reported. Picking the best seed after looking at val would be a sneaky form of tuning, and an average can hide one bad seed.

**2026-12-01 · The main comparison runs without the gate, and it's judged on the ECO churn disturbance.** The transformer alone goes up against the dashboard, since both are single detectors on the same 6 channels. The gate's effect gets reported separately. The claim is judged on the ECO churn disturbance. The supplier capacity disturbance gets the same paired test and is reported as the generalization result, but it doesn't have to pass. Bootstrap confidence intervals use 2,000 resamples. If Gate 1 fails on val, changes are allowed and logged, and test still only opens once.

**2026-12-01 · The disturbances are named by what they are.** "Disturbance A" and "Disturbance B" became the ECO churn disturbance (training) and the supplier capacity disturbance (held out), so someone reading this for the first time doesn't need a key. The config key `disturbance_b_root` became `held_out_disturbance`. No values changed.

**2026-12-02 · The generator steps one working day at a time and tracks every part.** Each day runs in the same order: receive, process, move, measure. That matches the frozen time step of one working day, keeps seeded runs easy to reproduce, and lets stage completion come out of the process. I ruled out a discrete event simulation because the model never sees anything finer than a day. I ruled out statistical sampling because the couplings would end up drawn by hand. Daily arrivals and daily capacity are both random, so dwell climbs steeply as a cell gets close to fully loaded. Nothing happens inside a day, and that goes in `docs/systems/realism-gaps.md` on D7.

**2026-12-02 · One line with 4 cells, 3 part families and 3 suppliers.** The cells run in a row: receiving, machining (the bottleneck), heat treat and assembly. Each family comes from one supplier. Assembly needs all 3 families, so if one runs short, assembly starves. It's small enough to debug by eye, and it still has a downstream cell that can look healthy while its cost moves.

**2026-12-02 · Designed lags of 5, 5 and 5 working days.** Engineering change release → requalification → receipt variance → dwell at assembly, each with ±1 day of jitter. Engineering change to variance is 10 days, which is two working weeks and matches the rationale's "weeks later." The whole chain is 15 days, well inside the 60 day window, and each gap is a full week, so attribution week by week can put the systems in order on D7. The requalification sits inside the chain so the gate has a real event to check. The lags and the jitter are stored in `GeneratorConfig`, and the tests read them from there. The lag test cross correlates the raw daily engineering change releases, not the trailing `eco_churn` channel, which would smear the peak over 20 days. It allows ±2 days.

**2026-12-02 · A run is four pandas tables.** `family_daily`, `cell_daily`, `events` and `stages`, built once at the end of the run. The daily loop itself is plain Python and NumPy. Named columns make the tests and plots easier to read. Tensors only get made in the data loader on D5.

**2026-12-02 · A run is 260 working days after a 40 day warmup.** That's about one factory year of settled data. The warmup is dropped from every table, and on D3 any stage whose 60 day window overlaps it gets dropped too.

**2026-12-02 · The statistical exit tests use 10 fixed seeds.** The lag and Little's law tests pool 10 runs that are generated once and shared. A fixed list of seeds makes the tests deterministic, so their result only changes when the generator changes.

**2026-12-02 · Control limits are the mean ± 3 standard deviations, from one shared function.** `control_limits()` computes them per channel and per cell or family, from nominal data after the warmup, never from val or test. The D2 starvation test, the D3 sub threshold test and the D4 dashboard all use it. Limits get checked over an event window instead of a whole run, because nominal data crosses ±3 standard deviations on about 0.27% of days. Known gap: the D4 dashboard will use an exponentially weighted moving average or a cumulative sum, which catch small steady shifts that ±3 standard deviations misses. So passing D3 doesn't mean the dashboard can't see a disturbance, and D4's exit test checks that. Open item for Fri Dec 4: make `control_limits()` support whatever rule the dashboard uses, so the D3 test and the D4 dashboard always apply the same rule to the ECO churn disturbance.

**2026-12-02 · The starvation test cuts one family's receipts by 30%, on and off, for 20 days.** Assembly is the cell that starves. A full stop would collapse its work in progress, which would cross a limit on its own. A partial cut is also the more realistic case. The cut was fixed before the first run, and if it has to change, the new value and the reason get logged. "Cost rises" uses the frozen `sd_above_baseline` of 2.0, the same rule cost alignment uses on D6.

**2026-12-02 · Cost effect, an on and off cut, and separate random streams.** A cost effect means daily cost more than 2 standard deviations above the nominal baseline mean on at least half the days in the window. That matches the preregistration's wording about daily cost, and one spike isn't enough to meet it. The preregistration now says exactly that, and the share is a new contract key, `min_day_share`, so D6's cost alignment reads the same number. I rejected using the window's average cost above 2 standard deviations, because it's stricter than the wording. The supply cut gets an `active_share` field. On each day in the window, the cut is on with that probability, drawn from the seed, so the test states the on and off pattern instead of hiding it in the generator. The test uses 0.75, so the cut is on about 3 days out of 4. That's still on and off, and comfortably above the `min_day_share` of 0.5, so the result doesn't hinge on whether cost carries over to days the cut is off. `min_day_share` is the D6 contract and never gets lowered to make a test pass. The test window starts `variance_to_dwell_lag` days after the cut, since that's how long a shortage takes to reach assembly. Each part of the generator draws from its own random stream spawned from the seed, so a supply cut doesn't reshuffle the randomness anywhere else. Nominal and starved runs then only differ where the cut actually hits, and the flow check stays a strict "no more crossings than nominal" without a made up margin. Little's law counting: work in progress is the number of parts in the cell at the end of the day, and time in cell is completion day minus arrival day, so a part shows up in work in progress on exactly as many days as its time in cell.

**2026-12-03 · The generator's starting values are untuned first guesses.** Arrival rate, utilization per cell, cycle hours, labor and cost rates, engineering change rate, supplier disruption, planning replenishment and planned lead time are all `GeneratorConfig` fields, picked by reasoning, not fitted. Any change after a test result gets a dated entry. Machining starts at 0.85 utilization: high enough for queues to grow nonlinearly, and below 0.9 so the ECO churn disturbance can push it up without going past 1. At assembly, work in progress, completions and time in cell all count parts, so Little's law compares like with like.

**2026-12-03 · The variance → dwell lag is set to the measured 9.** *Superseded below.* Nothing schedules this lag, so I set it to what 10 nominal seeds measured instead of the guessed 5. Later runs showed that number kept moving, so this was the wrong fix.

**2026-12-03 · Expedite freight is only charged for units blocked by a missing part.** It used to be charged for any unused assembly capacity, even when nothing was missing, which made nominal cost noisy and hid real shortages. Now it counts the units assembly could have built if its scarcest family had kept up with its fullest one. That's near 0 in nominal runs and jumps during a shortage. The cut, `min_day_share` and the test didn't change.

**2026-12-03 · Suppliers have a capacity, and the supply cut lowers it.** `scripts/d2_diagnostics.py` showed the starved cell never ran short: assembly built 4.49 units a day during the cut against 4.50 nominal, because planning just ordered more. A real supplier that loses capacity can't ship more because you order more. So each supplier now has a capacity of `supplier_capacity` (1.15) times the normal rate, planning's order is capped at it, and the cut lowers it. 1.15 means suppliers run about 87% loaded, like the cells. With much more headroom, planning could catch up on days the cut is off and cancel it out. I rejected turning planning off during the cut (unrealistic) and making the cut bigger (that tunes the test).

**2026-12-03 · Idle time is charged at the crew's real cost, and assembly's crew is steadier.** An idle slot now costs the cell's daily labor divided by its mean capacity (about 400 at assembly) instead of a flat 150, since the crew gets paid either way. `idle_cost_per_slot` is gone because it's derived now. Assembly's daily capacity was a Poisson draw that swung about ±45%, so it's now a normal draw with a 10% spread (`assembly_capacity_sd`). Cells 0 to 2 keep Poisson capacity, since that randomness is what builds queues.

**2026-12-03 · D2's last two exit tests are known failures, not forced passes.** Even after the fixes above, the starved cell's cost only cleared 2 standard deviations on 11.5% of days. Scratch experiments with safety stock expedite rules got 13 to 20%, and a half capacity cut got 31% but pushed work in progress across its limit. Normal runs already have real shortages, and in this generator a starved cell's cost doesn't react more than its flow does. I stopped there instead of tuning the generator until the payoff case appeared, since cost alignment on D6 is supposed to find it, not have it built in. Both tests got `xfail(strict=True)` with the finding as the reason. The lag half of this entry is superseded below.

**2026-12-03 · Four fixes from the code review of `simulate.py`.**
1. `receipt_variance` is now the spread of log(received ÷ planned) over the last 10 days (`receipt_variance_window_days`). Before, it reported the supplier's internal spread with almost no noise, so the model could read the hidden disruption directly.
2. Each family gets its own random stream for quantities. Poisson draws use a varying amount of randomness, so once a cut changed family 0's orders, every family's draws drifted.
3. `cycle_time` now carries signal. At receiving and machining (`slowed_cells`) it rises by `disruption_cycle_effect` (5%) per unit of average disruption among the parts processed that day. Before, it was pure noise.
4. Cleanups: `variance_to_dwell_lag` became `expected_variance_to_dwell_lag`, `n_suppliers` is gone, and the `simulate` docstring is corrected.

**2026-12-03 · Open: what a stage is.** *Settled in the next entry.* A stage ran from its first part receipt to assembly with a 12 day plan, so the 21 day prediction point fell before the stage even started.

**2026-12-03 · Decided: what a stage is.**
1. One serial number's assembly stage, built from 40 units. That matches the contract's unit of prediction.
2. A new serial number every 10 working days, about 4 in progress at once, sharing assembly. That keeps the line's load at 4 units a day.
3. The planned end is set at release: 40 units at 1 a day plus a margin. Nothing that happens later goes into it, so the label can't measure itself. The prediction point lands around day 19.
4. The margin is tuned so about 5% of nominal stages slip, leaving most slips to the disturbance.
5. One stage per seed, as the contract's split sizes imply. No two splits share a run, and each run is either nominal or disturbed.

Still open: what share of seeds get the ECO churn disturbance, tuned on val by Fri Dec 4.

**2026-12-03 · Each stage installs at most 1 unit a day.** Without a limit, assembly would finish a 40 unit stage in about 9 days. So each serial number has its own build station that takes at most `units_per_day_per_stage` (1) a day. Stages take at least 40 days and can't finish early. When supply runs short, the oldest stages get their units first and the newest slip. Assembly only builds units a stage is waiting for, and expedite is capped by that too. New fields: `units_per_stage` (40), `release_interval_days` (10), `units_per_day_per_stage` (1) and `planning_margin_days`. `planned_lead_days` is gone.

**2026-12-03 · Planning margin tuned to 0, and the slip rate test gets its own 50 seeds.** On 10 seeds the slip rate looked like 10.5%, but slips bunch up: one seed had 10 of 20 stages slip, and six had none. Across 1,000 stages on other seeds, a margin of 0 gave 3.8%, and every larger margin gave less. 0 is the closest to the 5% target, and a negative margin would plan faster than the line can build. The slip test now uses its own seeds (200 to 249, not used for tuning) with the same 3 to 8% range. The bunching is also why one stage per seed matters.

**2026-12-03 · The logistic baseline stays, but it's now first on the cut list.** The Dec 1 rule said to cut it if D2 ran past 5:30, which it did. I'm keeping it because D3 caught up, it's about an hour of delegated work, and without it a reviewer could fairly ask whether plain logistic regression does just as well. It's the first thing to cut if D4 runs late.

**2026-12-03 · A stage's 6 channels come from its critical family and the cells where each one means something.** Family 0 is every stage's critical, long lead family. `receipt_lateness`, `receipt_variance` and `eco_churn` come from family 0, `wip` from assembly, and `cycle_time` from machining (`dwell` moved there too, below). I rejected averaging across families and cells, which dilutes a one family disturbance to a third of its size, and taking the worst family each day, which turns noise into signal. Both disturbances hit family 0, so they differ only in root system. The root family never varies in v1.

**2026-12-03 · Two fixes to stage bookkeeping, from the second code review.** A stage now takes only the units it still needs and finishes at 40 or more, so it can't overshoot and silently vanish. Stages still open at the end of a run are kept with `actual_end` empty and count as slipped once they're more than 5 days late by the last day, since those are often the worst slips. A new test checks that open stages are kept.

**2026-12-03 · `dwell` is read at the mill, to match the case study.** The case study's chain ends at "mill dwell," but I was reading dwell at assembly. It now comes from machining (`mill_cell`, renamed from `cycle_time_cell`), and `wip` stays at assembly, matching "work in process building at a downstream cell that still reads nominal." Bursty arrivals build a queue at the bottleneck, not three cells later behind the buffers. The starved cell test now uses its own `SHORTAGE_TRANSIT_DAYS`.

**2026-12-03 · The variance → dwell lag is real at the mill, at about 4 days.** After the move, the lag test passed unexpectedly, and `strict=True` flagged it. The peak landed at 3, 29, 3 and 5 days on sets of 10 runs, and at 5 and 3 on sets of 50, so the coupling is real but needs more runs to see. The queue takes a few days to build, so `expected_variance_to_dwell_lag` is now 4, with ±2 tolerance. Unlike this morning's 9, these numbers hold steady across independent sets. The test uses fresh seeds 3000 to 3049 and is no longer a known failure.

**2026-12-03 · The starved cell window uses the measured transit, and its known failure reason is corrected.** Parts take about 2.7 days to reach assembly (seeds 5000 to 5049), so `SHORTAGE_TRANSIT_DAYS` is 3. The xfail reason now says what I actually found: the buffers absorb the cut, flow stays inside its limits, and cost is the half that fails.

**2026-12-03 · "Under the limit" means the screen would miss it at its own false alarm rate.** Plain ±3 standard deviations on every day can't work. A window has 360 values, so about 62% of normal stages would cross somewhere. So limits are set wide enough that only 5% of nominal stages cross (`false_alarm_ceiling`), and at least 80% of disturbed stages have to stay under. That matches the case study's "every system sits within its own acceptable window." Refined in the next entry.

**2026-12-03 · The sub threshold check is a ±k standard deviation screen per system, calibrated on its own runs.** After review, each channel gets its own width, set so it alone crosses on 5% ÷ 6 of nominal windows, so the burstiest channel can't widen everyone's limit. Limits are calibrated on about 1,000 windows from seeds 6000 to 6099, used for nothing else. I call it "a ±k standard deviation per system screen at 5% stage level false alarms," not the dashboard, since Friday's dashboard may work differently. It's `screen_limits()` in `evaluation/limits.py`, and on random data it alarms on 4.9% of windows. Also from the review: `pick_stage` raises a readable error when nothing fits, and windows come from a general `window_ending()`.

**2026-12-03 · The ECO churn disturbance, first version.** `EcoChurnDisturbance` multiplies family 0's engineering change rate by `disturbance_rate_multiplier` (3.0) for `disturbance_days` (30). Nothing else is touched, so everything downstream comes from the chain. It draws no random numbers, so a disturbed run matches its nominal twin until the onset. `plan_disturbance` sets the onset 10 to 40 days (`disturbance_lead_days`) before the picked stage's prediction day, using a fifth random stream, and `target_prediction_day` finds that day from the release schedule without simulating.

**2026-12-03 · `receipt_lateness` was leaking the hidden disruption, so it's noisier and its jump is smaller.** It crossed its screen about as often as `eco_churn`, the root itself, because it jumped 2 days per unit of disruption against 0.3 days of noise. Now `bump_lateness` is 0.5 and the noise is 1 day, in a new field `lateness_noise_days` that replaces a number hard coded in `simulate.py`. I made this change for realism, before rerunning the size grid.

**2026-12-03 · The disturbance stays at 3× for 30 days for now, and its slip effect is a known failure until Friday.** On val, 3× for 30 days keeps 84% of disturbed stages under every screen but only lifts slips from 6% to 9%. 4× lifts slips to 15%, but only 70% stay under, because `eco_churn` crosses on 23% of stages. No size does both. Three extra slips in a hundred is weak signal, and the preregistration's 10% overall target isn't reachable at this size. The plan for Friday is to make each requalification lower supplier output for a while, so the disturbance slips more stages without more churn. The slip test is `xfail(strict=True)` until then.

**2026-12-03 · Splits come from one function, and the test split is locked behind an environment variable.** `split_seeds(name)` in `generator/splits.py` returns each split's contract range, both ends included. Asking for `"test"` raises `LockedSplitError` unless `MRO_OPEN_TEST_SPLIT` is `"1"`, which only the D9 script sets. Setting an environment variable is a deliberate act, while a function argument can be passed by accident. The lock guards who asks for test seeds, so the D5 data loader has to get every seed through `split_seeds`.

**2026-12-03 · How the five labels are filled in.** `stage_labels` returns exactly the contract's fields, for evaluation only.
1. `slipped`: finished more than 5 days late, or still open and already past that at the end of the run.
2. `slip_size`: actual end minus planned end, or a lower bound for a stage still open.
3. `root`: "Teamcenter, family 0" or "Dynamics 365, family 0", or `None` for a nominal stage.
4. `onset`: the disturbance's onset day, or `None`.
5. `affected_cells`: by design for v1, receiving and machining, plus assembly if the stage slipped. It gets refined on D6.

**2026-12-03 · The held out supplier capacity disturbance, built to the Dec 1 spec.** `SupplierCapacityDisturbance` lowers family 0's supplier capacity step by step to `supplier_capacity_floor` (60%) over `supplier_loss_days` (30), then holds it there. While it drops, backup requalifications happen at `backup_requal_rate` (5% a day, about 1.5 total, against about 3 extra from the ECO churn disturbance), each feeding the usual chain. Engineering changes aren't touched, and the backup requalifications use a sixth random stream, so every earlier stream stays the same. `plan_supplier_disturbance` calls `require_test_unlocked()`, so it only exists in test copies. Its tests set the flag only to plan, on seeds 7000 to 7049. The numbers are first guesses, since it's reported, not tuned.

**2026-12-04 · A requalification now lowers its supplier's capacity for a while.** Before, a requalification only made a supplier's deliveries lumpier, with the same average output. D3 showed that in this generator, losing capacity is what slips stages, while lumpiness mostly gets absorbed: the supplier capacity disturbance slipped 36% of stages, the ECO churn disturbance only 9%. In reality a supplier being requalified often ships less while it gets qualified. So each unit of supplier disruption now cuts that supplier's capacity by `disruption_capacity_effect` (15%), on top of the lumpiness. One requalification takes capacity to 85%, and it recovers as the disruption fades 10% a day. Capacity never goes below 0. This touches the nominal generator too, since ordinary engineering changes cause requalifications, so nominal slips will rise and the planning margin gets retuned toward 5%. The point is that the ECO churn disturbance can slip more stages without raising the churn count, which is closer to the case study's modest churn with large downstream effects. 15% is a first guess.
