# Results and What I Learned

December 15, 2026

The [design rationale](design-rationale.md) is what I believed in August, before anything was built. This is what happened when I tested it. The rules for judging it were [frozen](preregistration.md) before any model existed, and the models were measured on the test data once, on December 11.

## The short version

- **The main claim holds on test.** The transformer caught 42 to 46% of the stages that later slipped, against 32% for a dashboard that watches each system separately. All 3 training seeds passed.
- **It's close.** The same check failed on validation three days earlier. The transformer was ahead there too, but not by enough to rule out luck.
- **A simple model ties it.** Logistic regression on a few summary numbers caught 42%, so the signal across systems is real, but finding it didn't take a transformer.
- **The transformer did best on a problem it never trained on.** It caught 18 to 27% of those slips, against 9% for the dashboard and 12% for logistic regression.
- **Its explanations point at symptoms.** They usually name the system where the trouble shows up, not the one where it started.

All of this is on synthetic data from a generator I wrote. It says nothing yet about a real factory.

## Results on test

There are two versions of the test data, each with 2,000 stages. In one, the trouble starts with a burst of engineering changes, which is what the models trained on. In the other, a supplier slowly loses capacity, which no model saw before. Every cutoff was set on validation to flag at most 5% of the stages that don't slip.

| Slips caught | Engineering changes (172 slips) | Supplier losing capacity (285 slips) |
| --- | --- | --- |
| Dashboard | 32.0% | 9.1% |
| Logistic regression | 41.9% | 12.3% |
| Transformer, seed 0 | 43.6% | 17.9% |
| Transformer, seed 1 | 42.4% | 22.8% |
| Transformer, seed 2 | 45.9% | 27.4% |

**Against the dashboard.** A seed passes if the 95% interval for its lead stays above 0. On engineering changes the leads were +11.6 points (+4.1 to +19.2), +10.5 (+1.8 to +19.2) and +14.0 (+5.4 to +22.7), so all 3 passed. They all passed on the supplier version too. The transformer didn't win by flagging more, since the dashboard had the higher false alarm rate in both versions.

**On validation, the same check failed.** The leads were +3.2, +7.7 and +7.1 points, and every interval dipped below 0. The preregistration makes test the final answer, but a result that fails once and passes once is close to the line.

**Against logistic regression.** On engineering changes the transformer's lead was +1.7, +0.6 and +4.1 points, and no interval cleared 0. On the supplier version it was +5.6, +10.5 and +15.1, and all of them did. Logistic regression also flagged slightly fewer stages there (1.6% false alarms against 1.8 to 2.3%), so a little of that lead may come from the cutoff.

**Warning time.** From first flag to slip, the median was 41 to 47 working days for the transformer, 41 for the dashboard and 42 for logistic regression on engineering changes. None of them is clearly earlier.

**Confidence.** The bar was a calibration error that drops after scaling and lands at 0.05 or less. Engineering changes passed on every seed: 0.233, 0.292 and 0.196 fell to 0.018, 0.015 and 0.013, and every 95% interval stayed at 0.030 or under. The supplier version dropped too, but missed the bar at 0.094, 0.074 and 0.078. It missed in one direction, with confidence that was too low. On seed 0, stages given 30 to 40% really slipped 64% of the time.

**Explanations.** For the engineering change slips it caught, the transformer pointed at Teamcenter, where the trouble starts, 36.8, 16.4 and 11.9% of the time. It pointed at Opcenter for the rest. For the supplier slips it never pointed at Dynamics 365, the true source, but that's partly my generator's doing. Losing capacity barely shows up in the Dynamics 365 data it produces (see [realism gaps](systems/realism-gaps.md)). I also expected attribution to peak in the order the trouble spreads: Teamcenter, then Dynamics 365, then Opcenter. That didn't show up on any seed.

**The gate.** Only passing flags backed by a requalification raised the share that really slipped from about 44% to 49% on engineering changes, and from about 63% to 72% on the supplier version. The price was steep. It dropped a little under half of the caught slips in the first and about 6 in 10 in the second.

**Cost alignment.** It found cost running high at a cell that looked healthy on 29 to 46% of caught slips, against under 2% of the stages that didn't slip. 83 to 96% of the cells it named were ones the disturbance had really hit. The inferred zone in seed 0's advisories was right for 91% of the engineering change slips and 86% of the supplier ones.

The full tables are in the [build log](build-log.md). `python -m scripts.final_table` prints them from the saved run, and `python -m scripts.test_report` prints the rest: calibration tables, how often the gate passes, and how often the named cells are right.

## How the rationale's ideas held up

| What I believed in August | What happened |
| --- | --- |
| Reading the systems together catches slips a dashboard misses | **Held up on test.** Logistic regression also reads across systems, and it beat the dashboard by about 10 points |
| The order and timing of events carry the meaning, so attention is the right tool | **Mostly didn't hold up.** Shuffling the days cost 4.9 points on average on validation, but one seed improved. A model with no attention tied it |
| A corroborating event should raise the hit rate | **Technically true, barely useful.** Most false alarms come from disturbed stages that still finished on time, and they have the same requalifications |
| One model can give both the prediction and the reason for it | **Half true.** The explanation matches what the model used, but what it used is mostly symptoms |
| Scarce labels are the biggest risk | **Held up.** With 100 slips to learn from instead of 857, the share caught fell from 40% to 32% on validation |
| Cost should surface at a healthy looking cell without being scripted | **Held up for real slips.** A milder supply cut I built as a separate check never triggered it, and that's still a known failure in the tests |
| A second, different disturbance is the real test | **Held up, and it was the most useful test I ran.** It showed where the transformer is worth having and where its confidence breaks |

## What I learned

**Build the simple model first.** Logistic regression was first on my cut list, and I almost dropped it. Without it I would have credited attention for a result that a few averages and slopes can match.

**A good explanation of a model isn't an explanation of the world.** My attribution code matches a trusted library and passes its sanity checks, and it still points away from the root cause. That's why the advisories say what moved together and never what caused the slip.

**Confidence doesn't travel.** The probabilities were accurate on the kind of trouble the model knew and wrong on the kind it didn't. A real factory would be new trouble all the time.

**Writing predictions down kept me honest.** I was 80% sure the final claim would fail on test, and I was wrong about which system mattered most. Without the predictions in the log, I'd probably remember having known it all along.

**Freezing the rules early made the result mean something.** After the validation check failed, it would have been easy to keep adjusting until it passed. I tried one logged fix, it didn't help, and I reported the failure.

## What these results can't tell you

- **The data is synthetic.** I wrote the generator, so the models may be learning its habits. The gaps I know about are in [realism gaps](systems/realism-gaps.md).
- **The two disturbances aren't fully different.** They start in different systems, but both reach the floor through supplier requalifications and missing parts. The supplier result shows the model handles a new cause, not a whole new kind of trouble.
- **It still misses most slips.** Even the best seed caught fewer than half.

## What comes next

1. **Pretraining.** Let the model learn what normal looks like from unlabeled data first, since more slips to learn from clearly helped.
2. **A disturbance that doesn't go through receipts,** to see whether the supplier result holds up.
3. **Confidence that adjusts to new conditions,** since one fixed correction didn't carry over.
4. **A better gate.** It needs evidence that separates stages that slip from stages that still finish on time.
5. **A cutoff based on what a missed slip and a false alarm really cost,** instead of a fixed 5%.
