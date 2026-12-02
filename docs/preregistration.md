# Pre-registration

**Status: draft, Dec 1, 2026. Freezes Fri Dec 4, 2026 at 5:00 PM**, before any model exists. After the freeze, every change is an amendment (see the end).

Everything the result will be judged on is written here before the data, the ECO-churn disturbance or any model exists, so the test can't be tuned to the result. Values match [`contracts/contracts.toml`](../contracts/contracts.toml); definitions match [data-dictionary.md](data-dictionary.md).

## 1. Hypothesis

On the same held-out synthetic data, the transformer flags stages that later slip at a higher recall than the per-system dashboard baseline, at a 5% false-alarm ceiling.

## 2. Definitions

| Term | Definition |
| --- | --- |
| Unit of prediction | One build stage of one serial number |
| Prediction point | 21 working days before planned stage completion, in the simulated factory's calendar |
| Input | The 60 working days ending at the prediction point, 6 daily channels: `receipt_lateness`, `receipt_variance`, `dwell`, `cycle_time`, `wip`, `eco_churn` |
| Slipped | Actual completion more than 5 working days after planned, in the simulated factory's calendar |
| Flag | A stage whose calibrated probability is at or above the threshold set by the false-alarm ceiling |

## 3. The bar

- **False-alarm ceiling:** at most 5% of non-slipping stages flagged. Every method's threshold is set on val to meet this ceiling, so all methods are compared at the same false-alarm rate.
- **Primary metric:** recall at the ceiling, with a 95% bootstrap confidence interval (2,000 resamples, fixed now).
- **What is compared:** the transformer alone, ungated, against the dashboard. Both are single detectors reading the same 6 channels. The corroboration gate's effect is reported separately (section 8), never folded into the primary comparison.
- **Secondary metrics:** lead time (working days between the first flag and the slip) and expected calibration error (ECE).
- **How "beats the dashboard" is judged:** a paired bootstrap over stages. Each resample draws the same stages for both methods and computes the transformer's recall minus the dashboard's recall, at each method's own threshold. The transformer beats the dashboard if the 95% confidence interval of that difference lies entirely above 0. Pairing compares both methods on the same stages, so it's a sharper and more correct test than checking whether two separate intervals overlap.
- **Seeds:** the transformer is trained with 3 seeds, fixed before training: 0, 1 and 2. Every claim must hold on **all 3 seeds**, each judged by its own paired test. No seed is picked or dropped after seeing results. All 3 run on test, and all 3 are reported.
- **Gate 1 (D6, on val):** the transformer beats the dashboard by the paired test above, on all 3 seeds. The logistic baseline is reported beside them either way.
- **If Gate 1 fails on val:** changes are allowed, because val is the development split. Each change is logged with its date and reason, and test still opens once.
- **The final claim (D9, on test):** the same paired test on the test split, on all 3 seeds, for the ECO-churn disturbance. The claim is judged on the ECO-churn disturbance.
- **The supplier-capacity disturbance (D9, on test):** the same paired test, on all 3 seeds, reported as the generalization result. It is not required to pass: a model trained only on the ECO-churn disturbance failing the supplier-capacity one is a finding, not a failed claim.

## 4. Baselines

| Baseline | Definition |
| --- | --- |
| **The dashboard** (primary) | EWMA or CUSUM on each of the 6 model channels separately, including `eco_churn`. A stage is flagged if any channel's chart fires before the prediction point. Its threshold is set to the same 5% ceiling on val. Chosen between EWMA and CUSUM on val, then fixed |
| **Logistic regression** | Cross-system logistic regression on windowed summary features of the same 6 channels |

Both read exactly the inputs the transformer reads, so the comparison is on the same data.

## 5. Splits and the test rule

| Split | Seeds (inclusive) | Stages | Used for |
| --- | --- | --- | --- |
| Train | 0–9,999 | 10,000 | Fitting the model and logistic baseline |
| Val | 10,000–11,999 | 2,000 | Every choice: thresholds, the gate window, the EWMA/CUSUM choice, Gate 1 |
| Calibrate | 12,000–13,999 | 2,000 | Temperature scaling only |
| Test | 14,000–15,999 | 2,000 | The final claim, opened once |

- Splits come from disjoint seed ranges and separate parameter draws.
- The test loader refuses to run unless a flag that only the D9 script sets is present.
- Test is opened **once**, on Fri Dec 11. Nothing is retrained or retuned after.
- The supplier-capacity disturbance exists in test copies only.

## 6. The ECO-churn disturbance (training)

- **Root:** elevated ECO churn on one long-lead part family in Teamcenter.
- **Injection:** at the root only. Effects downstream (requalification lag, receipt variance, starvation, dwell, cost) come from the generator's own couplings, never drawn in by hand.
- **Sub-threshold requirement:** in at least 80% of disturbed stages, no single channel, `eco_churn` included, crosses its per-system control limit before the prediction point.
- **Magnitudes:** *filled in by Fri Dec 4, from val only, before any model exists.* If the dashboard catches most disturbed stages, the disturbance is too obvious and is retuned on val, one 45-minute timebox.
- **Slip rate:** *filled in by Fri Dec 4.* Target about 10% of stages slipping, which gives about 200 slipped stages per 2,000-stage split.

## 7. The supplier-capacity disturbance (held out)

Written now, before the ECO-churn disturbance exists, so it can't be shaped by how the ECO-churn disturbance turns out.

- **Root and mechanism: supplier capacity loss (Dynamics 365).** One supplier of a long-lead part family gradually loses capacity, so its deliveries arrive later and less evenly. There is no engineering change: ECO churn stays at its nominal rate.
- **Propagation:** late and uneven receipts → starvation at the cells that consume the part → rising dwell and WIP downstream → cost at the starved cells. As with the ECO-churn disturbance, only the root is injected; everything downstream comes from the generator's couplings.
- **Requalifications: yes, at a lower rate than the ECO-churn disturbance.** As capacity drops, some orders move to an alternate source, which must be qualified before use. So it produces Epsilon3 requalifications, but less often than the ECO-churn disturbance, where every ECO revision can trigger one. The gate can corroborate the supplier-capacity disturbance, though it will pass fewer of its flags than the ECO-churn disturbance's.
- **How it differs from the ECO-churn disturbance:** a different root system (D365, not Teamcenter) and no ECO churn. It shares the ECO-churn disturbance's downstream path from receipts onward. So it tests whether the model learned the downstream signature of a slip rather than "ECO churn is high." It does not test a completely new propagation path.
- **Expected attribution:** top system D365. Expected peak order: D365 before Opcenter, with Teamcenter low throughout.

## 8. The gate and cost alignment

- **Corroboration gate:** passes a flag only if an Epsilon3 requalification on the stage's part families falls in the window. The window length is chosen on val only, on D6, and logged with its reason. Reported: hit rate with and without the gate, and the gate's pass rate, for both disturbances.
- **Cost effect:** a cell on the stage's routing whose daily cost is more than 2 SD above its own baseline mean on at least half the days in the flag window, while its Opcenter channels cross their control limits no more often than on nominal runs over the same days. Baseline mean, SD and limits come from nominal data only, as sample statistics (ddof=1).
- **Cost alignment's evidence:** the share of flagged slipping stages with a cost effect, against the same share on non-slipping stages, and how often the cells it names are in the stage's `affected_cells` label. No pass bar.
- **Inferred affected zone:** the share of flagged slipping stages whose `zone_inferred_affected` is in `affected_cells`. No pass bar.

## 9. Calibration and attribution

- **Calibration:** temperature scaling, fit on the calibrate split only. Pass condition: ECE falls after scaling, and ECE on test is at most 0.05, so stated and actual slip rates agree within about 5 points on average. ECE is reported on test with a 95% bootstrap CI, with a reliability diagram.
- **Attribution:** integrated gradients and GradientShap on the trained model, summed by system. No pass bar for any of these. Each is reported whatever it shows:
  - the share of correctly flagged stages whose top system is the true root, for both disturbances
  - the peak order by system: for the ECO-churn disturbance, Teamcenter before D365 before Opcenter; for the supplier-capacity disturbance, D365 before Opcenter
  - agreement between integrated gradients and GradientShap
  - a model-randomization sanity check
- Attribution is reported as importance, not cause.

## 10. Ablations (D8, on val)

Each with a written prediction first, 3 seeds each, mean ± spread:

- **Label count:** train on 10, 30, 100 and all positives. If recall collapses at 10 to 30, pretraining becomes the first post-v1 item.
- **Shuffled time order:** if shuffling doesn't hurt, the claim that order matters fails.
- **Drop one system at a time** (if time allows).

## 11. Always reported

- The supplier-capacity disturbance's results, ungated and gated, whatever they show.
- Every ablation, including those that go against the hypothesis.
- Gate 1's result, pass or fail.
- Any metric that misses its bar.

## 12. Advisory checks (D9)

Floor commitment 5: the advisory is legible and honest. Every advisory exported from the test run must pass all three:

- every field of `Advisory` is filled
- no `description` uses causal words ("caused", "because", "due to")
- The interface draws `zone_inferred_affected` as inferred (dashed), distinct from the zones read from

## Amendments

None yet. After the freeze, every change is listed here with its date, what changed, why, and whether any result had been seen when it was made.
