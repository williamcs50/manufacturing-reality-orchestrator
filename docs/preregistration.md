# Preregistration

**Status: draft, last updated Dec 3, 2026. It freezes Fri Dec 4, 2026 at 5:00 PM**, before any model exists. After that, every change is an amendment (see the end).

Everything the result gets judged on is written here before the data, the ECO churn disturbance or any model exists, so I can't tune the test to fit the result. The values match [`contracts/contracts.toml`](../contracts/contracts.toml), and the definitions match [data-dictionary.md](data-dictionary.md).

## 1. Hypothesis

On the same held out synthetic data, the transformer catches more of the stages that later slip than the single system dashboard baseline does, at a 5% false alarm ceiling.

## 2. Definitions

| Term | Definition |
| --- | --- |
| Unit of prediction | One build stage of one serial number |
| Prediction point | 21 working days before the stage's planned completion, on the simulated factory's calendar |
| Input | The 60 working days that end at the prediction point, with 6 daily channels: `receipt_lateness`, `receipt_variance`, `dwell`, `cycle_time`, `wip` and `eco_churn` |
| Slipped | The stage actually finishes more than 5 working days after its planned completion, on the simulated factory's calendar |
| Flag | A stage whose calibrated probability is at or above the threshold set by the false alarm ceiling |

How long a stage lasts, and how its planned completion is set, is still being decided (see the Dec 3 entry in [architecture.md](architecture.md)). Planned stages will run well over 21 working days, so the prediction point lands inside the stage. That gets settled before the freeze.

## 3. The bar

- **False alarm ceiling:** at most 5% of stages that don't slip get flagged. Every method's threshold is set on val to hit this ceiling, so all methods get compared at the same false alarm rate.
- **Main metric:** recall at the ceiling, with a 95% bootstrap confidence interval (2,000 resamples, fixed now).
- **What gets compared:** the transformer on its own, without the gate, against the dashboard. Both are single detectors reading the same 6 channels. The gate's effect is reported separately (section 8) and never mixed into the main comparison.
- **Secondary metrics:** lead time (working days between the first flag and the slip) and expected calibration error.
- **How "beats the dashboard" is judged:** a paired bootstrap over stages. Each resample draws the same stages for both methods and computes the transformer's recall minus the dashboard's recall, each at its own threshold. The transformer wins if the 95% confidence interval of that difference sits entirely above 0. Pairing compares both methods on the exact same stages, which makes it a sharper and more correct test than checking whether two separate intervals overlap.
- **Seeds:** the transformer gets trained with 3 seeds, picked before training: 0, 1 and 2. Every claim has to hold on **all 3 seeds**, each judged by its own paired test. No seed gets picked or dropped after seeing results. All 3 run on test, and all 3 get reported.
- **Gate 1 (D6, on val):** the transformer beats the dashboard by the paired test above, on all 3 seeds. The logistic baseline gets reported next to them either way.
- **If Gate 1 fails on val:** changes are allowed, since val is the development split. Each change gets logged with its date and reason, and test still only opens once.
- **The final claim (D9, on test):** the same paired test on the test split, on all 3 seeds, for the ECO churn disturbance. That's the disturbance the claim is judged on.
- **The supplier capacity disturbance (D9, on test):** the same paired test, on all 3 seeds, reported as the generalization result. It doesn't have to pass. If a model trained only on the ECO churn disturbance misses the supplier capacity one, that's a finding, not a failed claim.

## 4. Baselines

| Baseline | Definition |
| --- | --- |
| **The dashboard** (main) | An exponentially weighted moving average or a cumulative sum on each of the 6 model channels separately, `eco_churn` included. A stage gets flagged if any channel's chart fires before the prediction point. Its threshold is set to the same 5% ceiling on val. Which of the two charts to use gets picked on val, then fixed |
| **Logistic regression** | Logistic regression across all systems, on summary features of the same 6 channels over the window |

Both read exactly the same inputs as the transformer, so the comparison is on the same data.

## 5. Splits and the test rule

| Split | Seeds (ends included) | Stages | Used for |
| --- | --- | --- | --- |
| Train | 0 to 9,999 | 10,000 | Fitting the model and the logistic baseline |
| Val | 10,000 to 11,999 | 2,000 | Every choice: thresholds, the gate window, which dashboard chart to use, and Gate 1 |
| Calibrate | 12,000 to 13,999 | 2,000 | Temperature scaling only |
| Test | 14,000 to 15,999 | 2,000 | The final claim, opened once |

- The splits come from separate seed ranges and separate parameter draws.
- The test loader refuses to run unless a flag is set, and only the D9 script sets it.
- Test gets opened **once**, on Fri Dec 11. Nothing gets retrained or retuned after that.
- The supplier capacity disturbance only exists in test copies.

## 6. The ECO churn disturbance (training)

- **Root:** more engineering change orders than normal on one long lead part family in Teamcenter.
- **Injection:** only at the root. Everything downstream (the requalification lag, receipt variance, starvation, dwell and cost) comes from the generator's own couplings, never drawn in by hand.
- **Staying under the limits:** in at least 80% of disturbed stages, no single channel, `eco_churn` included, crosses its control limit before the prediction point.
- **Magnitudes:** *filled in by Fri Dec 4, from val only, before any model exists.* If the dashboard catches most disturbed stages, the disturbance is too obvious, and I retune it on val within one 45 minute timebox.
- **Slip rate:** *filled in by Fri Dec 4.* The target is about 10% of stages slipping, which gives about 200 slipped stages per split of 2,000. In nominal runs, the slip rate is set by the planning margin on each stage's planned completion.

## 7. The supplier capacity disturbance (held out)

I wrote this before the ECO churn disturbance existed, so it can't be shaped by how that one turns out.

- **Root and mechanism: a supplier losing capacity (Dynamics 365).** One supplier of a long lead part family slowly loses capacity, so its deliveries come later and less evenly. There's no engineering change, and engineering change churn stays at its normal rate.
- **How it spreads:** late, uneven receipts → starvation at the cells that use the part → rising dwell and work in progress downstream → cost at the starved cells. Like the ECO churn disturbance, only the root gets injected, and everything downstream comes from the generator's couplings.
- **Requalifications: yes, but fewer than the ECO churn disturbance.** As capacity drops, some orders move to a backup supplier, which has to be qualified before it's used. So it produces Epsilon3 requalifications, just less often than the ECO churn disturbance, where every engineering change can trigger one. The gate can still back it up, but it'll pass fewer of its flags.
- **How it's different from the ECO churn disturbance:** a different root system (Dynamics 365 instead of Teamcenter) and no engineering change churn. It follows the same downstream path from receipts onward. So it tests whether the model learned what a slip looks like downstream, instead of just "engineering change churn is high." It doesn't test a brand new path.
- **Expected attribution:** Dynamics 365 is the top system. Expected peak order: Dynamics 365 before Opcenter, with Teamcenter low the whole time.

## 8. The gate and cost alignment

- **Corroboration gate:** only passes a flag if an Epsilon3 requalification on the stage's part families lands in the window. The window length gets picked on val only, on D6, and logged with the reason. Reported for both disturbances: hit rate with and without the gate, and how often the gate passes.
- **Cost effect:** a cell on the stage's routing whose daily cost is more than 2 standard deviations above its own baseline mean on at least half the days in the flag window, while its Opcenter channels cross their control limits no more often than on nominal runs over the same days. The baseline mean, standard deviation and limits come from nominal data only, as sample statistics (`ddof=1`).
- **Cost alignment's evidence:** the share of flagged slipping stages with a cost effect, compared with the same share on stages that don't slip, plus how often the cells it names are in the stage's `affected_cells` label. No pass bar.
- **Inferred affected zone:** the share of flagged slipping stages whose `zone_inferred_affected` is in `affected_cells`. No pass bar.

## 9. Calibration and attribution

- **Calibration:** temperature scaling, fit on the calibrate split only. It passes if expected calibration error drops after scaling and is 0.05 or less on test, meaning stated and actual slip rates agree within about 5 points on average. Expected calibration error gets reported on test with a 95% bootstrap confidence interval and a reliability diagram.
- **Attribution:** integrated gradients and GradientShap on the trained model, added up by system. None of these have a pass bar. Each one gets reported whatever it shows:
  - the share of correctly flagged stages whose top system is the true root, for both disturbances
  - the peak order by system: Teamcenter before Dynamics 365 before Opcenter for the ECO churn disturbance, and Dynamics 365 before Opcenter for the supplier capacity disturbance
  - how closely integrated gradients and GradientShap agree
  - a sanity check that randomizes the model's weights
- Attribution is reported as importance, not cause.

## 10. Ablations (D8, on val)

Each one gets a written prediction first, runs on 3 seeds, and is reported as mean ± spread:

- **Label count:** train on 10, 30, 100 and then all positives. If recall falls apart at 10 to 30, pretraining becomes the first thing after v1.
- **Shuffled time order:** if shuffling doesn't hurt, the claim that order matters is wrong.
- **Dropping one system at a time** (if there's time).

## 11. Always reported

- The supplier capacity disturbance's results, with and without the gate, whatever they show.
- Every ablation, including the ones that go against the hypothesis.
- Gate 1's result, pass or fail.
- Any metric that misses its bar.

## 12. Advisory checks (D9)

Floor commitment 5 says the advisory has to be clear and honest. Every advisory exported from the test run has to pass all three:

- every field of `Advisory` is filled in
- no `description` uses causal words ("caused", "because", "due to")
- the interface draws `zone_inferred_affected` as inferred (dashed), so it looks different from the zones that were actually read

## Amendments

None yet. After the freeze, every change goes here with its date, what changed, why, and whether I'd seen any results when I made it.
