# Build Log

One entry per session, newest first. Full decision entries live in [architecture.md](architecture.md). Each day's ledger shows where things stood that day. Everything still open was walked through on Dec 14.

## Wed Dec 16, 2026 · Cleanup after v1

### Fixed
- The docs said labels are only used for evaluation. That was never quite true: they're never a model input, but `slipped` is what the models train on, and `slip_size` sets each advisory's slip window. The README, architecture.md, the data dictionary, the plan and one docstring now say so. Only the wording changed, not the code or any result
- One docstring style, specific type hints and American spelling across the repo, and far fewer comments in `ui/index.html`

### Ledger
- **Built by hand:** nothing new
- **Delegated, can explain:** nothing new
- **Delegated, not yet understood:** nothing

### Next
Nothing is left for v1. The ideas for after it are at the end of [results.md](results.md)

## Tue Dec 15, 2026 · Closing out v1

I checked the repo against the two week plan and the design rationale. The research was done, but a few items on the plan's v1 checklist were still open, so today went to finishing them. **v1 is tagged** at `d787584`, with every box in the definition of done ticked and the tests passing on GitHub Actions.

### Built
- `scripts/reproduce_val.py`: one command that reproduces every val number, which the plan's definition of done asks for. It runs the val scripts in the order they depend on each other, stops at the first one that fails, and never opens test. The ablations only run when asked for, since they take about 40 minutes. 5 tests, run red first. I checked it in a fresh clone with only the cached data copied in, where it retrained all 3 seeds and matched the numbers in this log in about 6 minutes. Then I ran it with nothing cached: a fresh clone, a fresh install and freshly simulated data. It took 19 minutes and every line of results came out the same
- `docs/results.md`: the results, how each of the rationale's ideas held up, what I learned and what comes next. It also reports the attribution peak order on test, which the preregistration promised and no doc had yet. The expected order didn't show up on any seed for ECO churn. For supplier capacity, D365 peaked before Opcenter on seed 2 only
- `docs/systems/realism-gaps.md`: where the generator differs from real systems, with the gaps that affect the results first. It was due on D7
- A check in `scripts/d3_diagnostics.py` of how far the supplier capacity disturbance moves each channel, with and without its backup requalifications
- `ui/index.html`: my prototype interface, now replaying the 260 real advisories instead of scripted values. The inferred zone is dashed and the zones the model read are solid. 12 checks in `tests/test_interface.py`, run red first against the scripted page. I also stepped through every advisory and every tour step in a browser with no errors
- `scripts/test_report.py`: the test results the preregistration promised that no doc had yet. I found them by checking every reporting promise in it, one by one. It reads the saved scores and never opens test. 2 tests, run red first

| Copy | Seed | Calibration error before | After, with its 95% interval | Gate passes | Named cells in `affected_cells` | Same top system as GradientShap |
| --- | --- | --- | --- | --- | --- | --- |
| ECO churn | 0 | 0.233 | 0.018 (0.012 to 0.030) | 50.0% of 178 flags | 96.0% of 25 | 97.1% |
| ECO churn | 1 | 0.292 | 0.015 (0.011 to 0.028) | 51.6% of 157 | 83.3% of 24 | 100% |
| ECO churn | 2 | 0.196 | 0.013 (0.009 to 0.026) | 47.7% of 176 | 91.7% of 24 | 98.5% |
| Supplier capacity | 0 | 0.109 | 0.094 (0.080 to 0.108) | 30.5% of 82 | 95.8% of 24 | 100% |
| Supplier capacity | 1 | 0.191 | 0.074 (0.061 to 0.087) | 32.4% of 105 | 87.9% of 33 | 100% |
| Supplier capacity | 2 | 0.098 | 0.078 (0.065 to 0.092) | 36.4% of 118 | 93.9% of 33 | 100% |

Seed 0's inferred zones were in `affected_cells` for 90.7% of 75 caught ECO churn slips and 86.3% of 51 caught supplier slips.

### Decided
- v1's definition of done is met, so all 10 boxes in the plan are ticked. The calibration box has a note, since the supplier capacity copy missed the bar
- The interface starts from the prototype's own file instead of a rebuilt copy, so the layout matches. I tried a simpler 2D page first and dropped it
- Results and What I learned go in `docs/results.md`, not in the design rationale like the plan said. The rationale stays as I wrote it in August
- The plan's one page per system notes are cut from v1. The data dictionary already covers what they would have said

### Found
- The supplier capacity disturbance barely shows up in D365, the system it starts in. Losing capacity alone raised slips from 12% to 20% on 50 seeds, but moved receipt lateness by 0.00 and receipt variance by −0.02 standard deviations. So attribution never naming D365 on test is partly built into the generator, not only a failure of the model. No number changes, only how I read that one
- On the supplier capacity copy, the confidence is too low, not only off. On seed 0, stages given 30 to 40% slipped 64.1% of the time
- On 1 of the 260 advisories, two cells tie on high cost days, and the export names one in the description and the other as the inferred zone. I left it, since both cells did have a cost effect

### Fixed
- `docs/data-dictionary.md` still described suppliers the way they worked before D4. It now says they can make 1.35 times their normal rate, not 1.15, and that a disruption cuts their capacity
- The README said the logistic baseline takes a few minutes. It takes seconds once the data is cached
- D7 said every system's attribution peaked in the last week or two. The saved runs, and today's rerun, show Opcenter peaking in week 9 of 12 on seeds 0 and 1, so I corrected the three sentences in D7 that relied on it. No number changed, and the conclusion that the expected order didn't show up still holds

### Ledger
- **Built by hand:** nothing new
- **Delegated, can explain:** `scripts/reproduce_val.py` and its 5 tests, `print_supplier_visibility` in `scripts/d3_diagnostics.py`, how `ui/index.html` turns an advisory into what's on screen, `tests/test_interface.py`, and `scripts/test_report.py` with its 2 tests and `named_cells_affected`, after walking through each one
- **Delegated, not yet understood:** nothing

### Next
v1 is finished, so nothing is left on the plan's definition of done. The ideas for after v1 are at the end of [results.md](results.md)

## Mon Dec 14, 2026 · Walkthroughs

The plan's ship day says the not yet understood column should be empty, so today I'm working through every delegated file still in it, oldest and most central first, then polishing the README, architecture.md and this log so a new reader can follow them.

### Ledger
- **Built by hand:** nothing new
- **Delegated, can explain:** everything listed under Moved
- **Delegated, not yet understood:** nothing
- **Moved:** from not yet understood to can explain, after walking through each one and answering a question on each part
  - `generator/simulate.py`, in six parts. It's been waiting since D2
  - The D4 generator change that lets a requalification cut its supplier's capacity, with the cut fading over the following weeks, so a burst of engineering changes can actually leave assembly short of parts. The D4 entry calls it option 2
  - `evaluation/dashboard.py`, including `dashboard_scores`, and `tests/test_dashboard.py`
  - `bootstrap_ci`, `recall_at_threshold` and `lead_times`, and `tests/test_harness.py`, including the paired interval tests and the no slips guard
  - The fully hidden row check and the projection lines in `model/attention.py`, and the attention tests with `matched_pair`
  - The transformer tests. They now read the window length and channel count from the contracts instead of repeating 60 and 6
  - The original `generator/loader.py` and its tests, which now read the channel count from the contracts too
  - `scripts/train_transformer.py`. Dropout and weight decay each have one named home now, next to the model and the optimizer, instead of being set to 0 in three places
  - `scripts/d6_diagnostics.py`
  - `calibration_windows` and its test. Walking through it showed the calibration seeds sit inside train, not outside every split as D3 said. No result changes, since nothing scored shares a seed with them, so I fixed the docstring and added a dated correction under the D3 entry in architecture.md. A new test in `tests/test_contracts.py` keeps the calibration seeds out of val, calibrate and test. It passed right away, since it guards something already true, so I checked it catches an overlap by pointing it at seeds inside val
  - `generator/measure.py`. The 3 day shortage transit is now worked out from the number of cells, and the generator tests import its lag and event constants instead of repeating them
  - The fingerprint check and its 6 tests. One gap I found: the fingerprint only covers the generator settings, not the contracts, so a changed window length would still read the old cached data. The transformer would fail on shape, but the dashboard and logistic baseline would run on the old windows. The contracts are frozen, so I'm leaving it as a known gap instead of changing the fingerprint after the test run
  - The D1 items: `tests/test_contracts.py`, `.github/workflows/ci.yml` and the rest of `evaluation/runs.py`
  - The D3 items: `screen_limits`, `scripts/d2_diagnostics.py` and `scripts/d3_diagnostics.py`. The D2 script measured the variance to dwell lag on 10 runs and printed 15, while its test uses 50 runs and gets about 4, so the script now uses the same 50 runs and prints 3. The seed sets the D2 and D3 tests and scripts share now live in `generator/measure.py`, and the supplier capacity disturbance's recipe lives in one function instead of being copied into the D3 script
  - `scripts/d4_diagnostics.py`. The two dashboard kinds and the number of days from the prediction day to the slip day each have one home now, and the dashboard numbers came out the same as the D4 entry
  - The D9 refactor, in four parts: lists derived from the contracts, one owner for each shared value, named random streams, and tests that build their inputs from the rule they test
  - The wording of the D7 predictions. I read all 5 rows and reworded them so a new reader can follow: what each number counts, what fix A and T are, and that the temperature result was underconfidence, not a direction I had backwards
  - The wording of the D8 predictions. Same approach for all 5 rows: "the baseline" became "the full model" so it can't be mistaken for the dashboard, the gate, its window rule and cost alignment are explained where they first appear, and "I had the systems backwards" became "I had the order wrong", since the order wasn't reversed
  - The wording of the D9 predictions. All 3 rows now say what the thesis, the final claim, the two test copies, the root match, an advisory, the place to look and a slip window are where they first appear
  - D9's dated amendment, which lets the advisory export open test without measuring anything new, and the description template, which says what moved together and never what caused the slip, since attribution shows what the model read and not the root

### Polished
- `README.md`: the setup steps are numbered from what you need to reproducing everything, with a table of each command, what it does and how long its first run takes. Terms a new reader meets, like the seeds, the paired interval and recall, are explained where they first show up
- `docs/architecture.md`: entries that a later entry changed now say so, the promised realism gaps file is marked as not written yet, and the test result is called the final claim, since Gate 1 is the val check and it failed
- The build log: the D7, D8 and D9 predictions reworded so a new reader can follow them, "baseline" only means the dashboard or logistic regression now, never the original transformer, and the intro says each day's ledger shows where things stood that day
- The code: every setting that was written inline now has a name in the module that owns it, like the training defaults, the dashboard's weight and slack, and the simulator's two noise levels, and the 4 `__init__` methods without docstrings got one. The generator fingerprint, the saved models and every reported number came out the same

### Closed
- D3 and D4 both asked me to check the 16% nominal slip rate on seeds 7000 to 7049. With option 2 in place, `python -m scripts.d3_diagnostics` gives 12% on those seeds, against 6% on seeds 4000 to 4049, 3% on the first 100 val seeds, and about 4% on the full val split. 50 seeds is too few to explain it, and those seeds are only used by the supplier capacity disturbance's D3 tests, so no reported result depends on them

### Next
1. The interface: draw the inferred zone dashed, and tick the last D9 exit test item

## D9 · Fri Dec 11, 2026 · The one test run and export

**Exit test (D9):** met, with the last item finished on Dec 15. The final claim holds: it passed on test, on all 3 seeds, by the same rule Gate 1 failed on val.
- [x] A final test table of the transformer against the dashboard and logistic regression, on recall at the 5% ceiling, lead time, expected calibration error and attribution root match, for both disturbances (below)
- [x] The supplier capacity disturbance reported with and without the gate (below)
- [x] No retraining after the test run
- [x] At least one exported stage where the advisory forms before any single system's limit trips: 130 of 178 for ECO churn and 73 of 82 for supplier capacity
- [x] Every exported advisory has every field filled, and no description uses causal words ("caused", "because", "due to"): all 260
- [x] The interface draws the inferred zone dashed, so it looks different from the zones that were read. I built a replay of the prototype interface, but its layout came out off from the original, so I took it out. Done on Dec 15

The final claim from the preregistration is Gate 1's paired test on test, on all 3 seeds, for the ECO churn disturbance. Gate 1 failed on val, so before the run I expected it to fail here too. It passed on all 3 seeds. The supplier capacity disturbance is the generalization result and didn't have to pass.

**The final test table.** Test split, 2,000 stages per copy, every threshold set on val, nothing fit on test. Recall is at the 5% false alarm ceiling with its 95% bootstrap interval. False alarms are the rate val's thresholds gave on test. Lead time is the median, over caught slips, of working days from the first flag to the slip day. Calibration error and root match are only for the transformer, since it's the only method that gives a calibrated probability and an attribution. Root match is the share of caught disturbed slips whose top system by integrated gradients is the true root. The last column is the paired interval of the transformer's recall minus the dashboard's.

ECO churn, 172 slipped:

| Method | Recall | False alarms | Lead time | Calibration error | Root match | Minus dashboard |
| --- | --- | --- | --- | --- | --- | --- |
| Dashboard | 32.0% (24.4 to 39.0) | 5.9% | 41 days | | | |
| Logistic regression | 41.9% (34.3 to 49.4) | 5.3% | 42 days | | | |
| Transformer, seed 0 | 43.6% (36.0 to 50.6) | 5.6% | 41 days | 0.018 | 36.8% of 68 | +11.6 (+4.1 to +19.2), passes |
| Transformer, seed 1 | 42.4% (35.5 to 50.0) | 4.6% | 47 days | 0.015 | 16.4% of 61 | +10.5 (+1.8 to +19.2), passes |
| Transformer, seed 2 | 45.9% (39.0 to 52.9) | 5.3% | 45 days | 0.013 | 11.9% of 67 | +14.0 (+5.4 to +22.7), passes |

Supplier capacity, 285 slipped:

| Method | Recall | False alarms | Lead time | Calibration error | Root match | Minus dashboard |
| --- | --- | --- | --- | --- | --- | --- |
| Dashboard | 9.1% (6.0 to 12.6) | 2.5% | 41 days | | | |
| Logistic regression | 12.3% (8.8 to 16.1) | 1.6% | 36 days | | | |
| Transformer, seed 0 | 17.9% (13.7 to 22.5) | 1.8% | 41 days | 0.094 | 0.0% of 44 | +8.8 (+3.5 to +14.1), passes |
| Transformer, seed 1 | 22.8% (17.9 to 27.7) | 2.3% | 41 days | 0.074 | 0.0% of 53 | +13.7 (+8.4 to +19.3), passes |
| Transformer, seed 2 | 27.4% (22.1 to 32.6) | 2.3% | 40.5 days | 0.078 | 0.0% of 66 | +18.2 (+12.6 to +24.0), passes |

Against logistic regression, the transformer was +1.7, +0.6 and +4.1 points on ECO churn, with every paired interval crossing 0, and +5.6, +10.5 and +15.1 on supplier capacity, with every interval above 0. Calibration error passes the 0.05 bar on ECO churn and misses it on supplier capacity.

The gate, at its 5 day window, as the share of the transformer's flags that actually slipped:

| Copy | Seed | Without the gate | With the gate | Caught slips it keeps |
| --- | --- | --- | --- | --- |
| ECO churn | 0 | 42.1% | 48.3% | 57.3% |
| ECO churn | 1 | 46.5% | 49.4% | 54.8% |
| ECO churn | 2 | 44.9% | 48.8% | 51.9% |
| Supplier capacity | 0 | 62.2% | 72.0% | 35.3% |
| Supplier capacity | 1 | 61.9% | 70.6% | 36.9% |
| Supplier capacity | 2 | 66.1% | 74.4% | 41.0% |

Cost alignment found a cost effect on 32.0, 31.5 and 29.1% of caught ECO churn slips and 41.2, 46.2 and 37.2% of caught supplier slips, against 1.7% and 1.8% of stages that didn't slip. Source: `python -m scripts.test_run`, saved to `runs/20261211-121631-test-run-s0`. To check these tables, `python -m scripts.final_table` prints them from the saved run without opening test again.

What test needs before it can open:
- [x] The logistic regression baseline, which has been listed as still to come since D4. It came out level with the transformer on val
- [x] Test copies of the supplier capacity disturbance in the loader
- [x] One script, the only one that sets `MRO_OPEN_TEST_SPLIT`
- [x] Lead time for the transformer, from scoring sliding windows over the same 60 days the dashboard watches

### Built
- `evaluation/logistic.py`: the logistic regression baseline from the preregistration. `summary_features` turns each 60 day window into 4 numbers per channel, and `fit_logistic` fits it with Newton's method in plain numpy. 12 tests, committed red first. `scripts/logistic_baseline.py` fits it on train, compares it on val with the dashboard and every transformer seed, and saves it for the test run
- Test copies of the supplier capacity disturbance. The test split now comes in two copies built from the same 2,000 seeds: the disturbed half gets ECO churn in one and the supplier capacity disturbance in the other, and the nominal half is identical in both. `plan_for` in `generator/loader.py` decides what each seed gets, and the loader and the gate's context both use it, so they always agree. The supplier copy is cached under its own name, the files already on disk keep theirs, and asking for a supplier copy of any split but test is refused. 9 tests, committed red first
- `scripts/test_run.py`: the one test run. It loads everything frozen from earlier days, runs every method on both copies of test, and saves the results and each stage's scores for the advisory export. It refuses to run a second time, and `--dry-run` runs the same code on val without opening test. The dry run reproduced every val number from D6 to D8 exactly
- Lead time from sliding windows. Each stage now also gets a 119 day history ending on its prediction day, built and cached by `load_histories`. Sliding the 60 day window across it gives 60 windows, and the transformer and logistic regression get scored on each one. `first_flag_index` in `evaluation/harness.py` finds the first day a score reaches its threshold, for all three methods. 8 tests, committed red first, including one that checks every history ends with the exact window the model reads. The dry run on val gave the same numbers as before, plus lead time: a median of 39 days for the dashboard, 40 for logistic regression, and 42, 43 and 45.5 for the transformer
- A guard test that scans the repo and fails if any file outside `tests/` besides `generator/splits.py` and `scripts/test_run.py` mentions the test flag. It couldn't go red first, since it guards a rule the code already followed, so I checked it with a throwaway file that set the flag, and it failed and named that file. It now allows exactly two files to set the flag, `scripts/test_run.py` and `scripts/export_advisories.py`, and checks both really do
- `export/advisories.py`: the pieces of an advisory and the checks on it. The slip window, the high cost day share, the cost effect entries, the inferred zone, the gate evidence, the place to look, the description, the causal word check, the missing field check, and whether the model flagged before the dashboard. 30 tests. The first 27 ran red, but I forgot to commit them before the code, so they landed one commit after it
- Slip sizes per stage, cached by `load_slip_sizes`, so the inferred slip window has calibrate's real slip sizes to work from. 3 tests, committed red first
- `scripts/export_advisories.py`: an advisory for every stage seed 0 flagged on test, 178 for ECO churn and 82 for supplier capacity, written to `ui/advisories.json`. It refuses to run until the test run exists, reuses the test run's own scoring code, and stops without writing anything if any advisory fails a check
- `scripts/final_table.py` and `evaluation/final_table.py`: print the final test table from the saved test run, in the build log's own markdown. 6 tests, committed red first, including one that fails if any row in this log stops matching the saved run
- A fix to the place to look. The first export picked it from the single biggest channel, so 55 of the 178 ECO churn advisories said to look at Teamcenter while their description said Opcenter carried the most attribution. `top_channel_in` now picks the biggest channel within the top system, with 3 tests committed red first, and the rerun had 0 disagreements
- No more hard coded copies. Every number or name that repeated a value from the contracts or the generator config now reads it from there, in the code and the tests: the window length, the channel and cost lists, the model's size, the critical family, the split seeds, the false alarm ceiling and the cost effect settings. Values used in more than one script now live in one place, like the resample count in `evaluation/harness.py`, the calibration bins in `model/calibration.py`, the dashboard kind in `evaluation/dashboard.py`, and the random stream numbers in `generator/simulate.py`. Every value came out the same, so no data, model or result changed, and the full suite still passes

### Decided
- The logistic baseline's features are each channel's mean, spread, mean over the last 10 days and slope. The preregistration only said summary features, so I picked these to cover the level, the noise, a late change and a steady drift. The 10 days lives in `evaluation/logistic.py`, and the window length and channels come from the contracts
- It's fit with Newton's method in numpy, not scikit-learn. That avoids a new dependency for one model, needs no learning rate, and gives the same answer every time, so there's one fit instead of one per seed
- A small L2 penalty of 1.0 on standardized features, so a feature that doesn't matter keeps a weight near 0. With 10,000 train stages it barely changes anything else
- Lead time is from the first day a method's score reaches its val threshold, over the same 60 days the dashboard watches, to the slip day. It's only measured on slips caught on the prediction day, so recall and false alarms don't change. A stage that crosses briefly, drops back and crosses again still counts the first crossing, which makes this the generous version. The dashboard gets measured the same way, so the comparison is fair
- Every threshold on test comes from val: the transformer's, the dashboard's and logistic regression's, each at the 5% ceiling on val stages that didn't slip. The temperatures come from the calibrate split. Nothing gets fit on test, so the false alarm rate on test is a result and not a setting
- A second D9 script can open test, but only to export advisories. The preregistration said only one script sets the flag, so this got a dated amendment. The export refuses to run until the test run exists and measures nothing new, so test still only gets measured once
- Advisories come from seed 0 only, the first preregistered seed, since a real deployment would run one model, not an average of three. Every stage it flagged gets exported and checked, not a few hand picked ones
- The inferred slip window is the middle half of slip sizes among the 30 slipped calibrate stages closest in calibrated probability, rounded outward and labeled an estimate
- The inferred zone is the cell cost alignment named with the most high cost days, or assembly when it named none, since that's where a short family leaves a slipping stage waiting
- The place to look comes from the top system's own biggest channel, so it always agrees with the description

### Expected vs actual
Written before each run.

| Expected | Actual | Why |
| --- | --- | --- |
| The logistic baseline on val, fit once on train with 4 summary features per channel (mean, spread, last 10 days and slope), at the 5% ceiling. Recall lands between the dashboard's 34.2% and the transformer's 40.2% average, at about 30 to 38% (60% sure). In the D8 ablation, shuffling the days only cost the transformer 4.9 points, so most of what it uses is levels that summary features keep too. The transformer beats it on average by a few points, but no seed's paired interval for the gap between them stays above 0 (65%). The biggest weights are on recent engineering change churn and on recent dwell or work in progress (55%), since the ablations showed the model leans on Opcenter and Teamcenter and not D365 | One of three right. Recall was 40.0% (32.2 to 47.7%), above my range and level with the transformer's 40.2% average. Against the dashboard it was +5.8 points, with a paired interval of −2.2 to +13.8. Against logistic, the transformer was −2.6, +1.9 and +1.3 points on seeds 0, 1 and 2, and every paired interval crossed 0, so that call was right. The biggest weights were the spread of work in progress (+0.98), its mean (−0.90), the mean of engineering change churn (+0.73), the mean of dwell (−0.71), recent work in progress (+0.61) and the slope of engineering change churn (+0.45). So churn and work in progress were right, but through means, spreads and slopes more than recent levels. Source: `python -m scripts.logistic_baseline` | A linear model on 24 numbers per stage (4 summaries × 6 channels) does as well as the transformer on val. That's the most important result of the project so far, and it goes against the thesis that a slip shows up as a chain of events across systems over time. Whatever the transformer finds, a few summaries of each channel already carry it. The weights describe a shape: work in progress that's low on average but spread out and high at the end means it climbed late in the window, and churn that's high and rising. That fits the shuffle ablation too, since most of the signal is a level or a trend and not a precise order of events across systems |
| The one test run, on both copies of the test split, one with the ECO churn disturbance the model trained on and one with the held out supplier capacity disturbance, 3 seeds, every threshold from val. **ECO churn:** the transformer gets 35 to 45% recall and the dashboard 30 to 38%. The final claim, the preregistered test that the transformer beats the dashboard with a paired interval above 0 on all 3 seeds (the same rule Gate 1 failed on val), fails on test, with at least 2 of 3 seeds' paired intervals crossing 0 (80% sure), so the final claim doesn't hold. Logistic regression lands within 5 points of the transformer, and every interval crosses 0 (70%). Every method's false alarm rate lands at 4 to 6% on test with val's thresholds (75%). Calibration error is 0.05 or less on all 3 seeds, so that bar passes (75%). The root match, the share of caught slips where attribution's top system is the disturbance's root (Teamcenter for ECO churn), is 10 to 35%, with Opcenter on top for most stages (75%). **Supplier capacity:** the transformer drops to about 20 to 35% (55%). It never saw this disturbance, but it leans on the Opcenter symptoms both disturbances share, so it won't collapse. Its paired interval against the dashboard crosses 0 (75%). D365 is the top system for under 10% of caught slips (80%), since scrambling D365 cost nothing in the ablations. The gate keeps under 40% of caught slips, since this disturbance makes fewer requalifications (65%). **Lead time:** on ECO churn the transformer's median lead is 40 to 47 days on every seed, the dashboard's 35 to 43 and logistic regression's 37 to 46 (65%). The transformer's median is longer than the dashboard's on all 3 seeds, but the intervals overlap (60%). On the supplier copy, leads are shorter, about 30 to 40 days, since capacity drains slowly and the symptoms build late (50%) | **Mostly wrong on the headline.** The final claim passed on test, on all 3 seeds. On ECO churn the transformer got 43.6, 42.4 and 45.9% against the dashboard's 32.0%, and the paired intervals were +4.1 to +19.2, +1.8 to +19.2 and +5.4 to +22.7, all above 0, so my 80% call that it would fail was wrong. The recall ranges were close: the dashboard was inside mine, and seed 2 was just above my 45%. Logistic regression got 41.9%, and the transformer was +1.7, +0.6 and +4.1 points ahead with every interval crossing 0, so that call was right. False alarms with val's thresholds were 4.6 to 5.9%, inside my range. Calibration error was 0.018, 0.015 and 0.013, so the 0.05 bar passes on ECO churn. Teamcenter was the top system for 36.8, 16.4 and 11.9% of caught slips, with Opcenter on top for the rest, so seed 0 was just above my range. **Supplier capacity:** the transformer got 17.9, 22.8 and 27.4% against the dashboard's 9.1% and logistic regression's 12.3%, and it beat both on every seed with intervals above 0. So my recall range was right on two seeds, and my call that it wouldn't beat the dashboard was wrong. D365 was never the top system (0% on every seed), as I expected. The gate kept 35.3, 36.9 and 41.0% of caught slips, so under 40% on two seeds. Calibration error was 0.094, 0.074 and 0.078, over the 0.05 bar. **Lead time:** on ECO churn the transformer's median was 41, 47 and 45 days, the dashboard's 41 and logistic regression's 42, all inside my ranges, but seed 0 tied the dashboard instead of beating it. On the supplier copy it was 40.5 to 41 days for the transformer and dashboard and 36 for logistic regression, mostly above my 30 to 40. Source: `python -m scripts.test_run`, saved to `runs/20261211-121631-test-run-s0` | The final claim holds by the preregistered rule, but I have to say it carefully. It failed on val and passed on test, and the point estimates agree: ahead on every seed in both splits, by 3 to 8 points on val and 10 to 14 on test. Test had more slips (172 against 155) and a slightly weaker dashboard, so the line it crossed is within sampling noise. On ECO churn, logistic regression ties the transformer, so the cross system signal is real but attention isn't what finds it. The supplier copy is where the transformer earns its place. It never saw that disturbance and still beat logistic regression by 6 to 15 points, so it learned what a slip looks like downstream better than a linear model did. That's also why attribution never names D365: the model reads the Opcenter symptoms both disturbances share, not the root. Calibration breaks on the supplier copy because 14% of its stages slip against 9% on ECO churn, and a temperature fit on one mix doesn't carry over to another. False alarms are lower on the supplier copy because the nominal stages are the same in both copies and disturbed stages that didn't slip look calmer there |
| The advisory export from the test run, one advisory per flagged stage, the record a planner would actually read, seed 0, both copies. About 175 advisories for ECO churn (about 75 caught slips plus about 102 false alarms, from the test run's recall and false alarm rate) and about 80 for supplier capacity (about 51 plus about 31). Every advisory has every field filled and no causal wording on the first try (85% sure). 70 to 90% of the ECO churn advisories and 85 to 95% of the supplier ones form before the dashboard's first alarm, since the dashboard never alarms on most of what the model flags, especially on the supplier copy where it caught only 9% (65%). Opcenter is the top system for over 80% of advisories in both copies, so the place to look, the system and cell an advisory points a planner to, is mostly machining or assembly (75%). The inferred zone is mostly assembly, from both cost alignment naming it most and assembly being the fallback when no cell shows a cost effect (70%). The top ranked advisory has a calibrated probability of 70 to 90% (55%). Slip windows, how many working days late a flagged stage would likely be if it slips, mostly fall between about 6 and 15 days late, but I'm unsure, since I haven't looked at slip sizes on calibrate yet (50%) | Mostly right, plus a bug I didn't predict. There were 178 advisories for ECO churn and 82 for supplier capacity, and every one had every field filled and no causal wording on the first try. 130 of 178 (73%) and 73 of 82 (89%) formed before the dashboard's first alarm, both inside my ranges. Opcenter was the top system for 128 of 178 (72%) and 78 of 82 (95%), so over 80% was right only for supplier. The place to look was never machining. The first export had a bug: 55 ECO churn advisories pointed at Teamcenter while their description said Opcenter carried the most attribution. After the fix, it's Opcenter at assembly for 128 and 78, Teamcenter for 50 and 4, and 0 disagreements. The inferred zone was assembly for 172 of 178 and 80 of 82. The top ranked advisory was 71% for ECO churn, inside my range, and 62% for supplier, below it. Every slip window fell between 6 and 15 days, most often 7 to 13. Source: `python -m scripts.export_advisories` | The bug came from mixing two levels. The top system adds up its channels, but I picked the place to look from the single biggest channel, and Teamcenter's one channel, engineering change churn, often beats any one of Opcenter's three even when the three together are bigger. A planner would see the description and the place to look disagree, so the fix had to be in the export, not in how I read it. Machining never shows up because work in progress at assembly is the biggest Opcenter channel on almost every stage, which fits the logistic weights and the ablations. The slip windows are narrow and alike because calibrate's slips mostly land a week or two late, so the window says more about slips in general than about this stage. Most advisories form before the dashboard alarms, which is the point the original concept makes, but a lot of that is the dashboard never alarming at all |

### Learned
- A plain linear model on 24 summary numbers per stage tied the transformer on ECO churn, on val and on test. The transformer only pulled ahead on the disturbance it never trained on, so its real edge is generalizing, not finding a pattern a simpler model misses
- When a result sits close to the noise, val and test can land on opposite sides of a pass line. The same rule failed on val as Gate 1 and passed on test as the final claim, but the point estimates agreed on both, which is the part I trust
- A temperature fit on one mix of slips doesn't carry over to a different one. Calibration passed on ECO churn and missed on supplier capacity, where more stages slip
- Attribution reads symptoms, not roots. On the supplier copy D365 never came out on top, because the model leans on the Opcenter symptoms both disturbances share
- Checking that every field is filled isn't enough. The first export passed every check and still had 55 advisories whose place to look disagreed with their own description. Consistency between fields needs its own test
- Running tests red isn't the same as committing them red. I ran the advisory tests red but committed them after the code, so the history doesn't show it. I check `git status` before writing code now

### Ledger
- **Built by hand:** the call to keep lead time instead of cutting it, pulling the window and channel counts from the contracts instead of typing them, catching the uncommitted advisory tests with `git status`, pulling the interface replay when its layout came out off, and the rule that nothing gets hard coded, which turned up the copies fixed above
- **Delegated, can explain:** everything from today and D8 listed under Moved, after a walkthrough of each file where I answered a question on every part
- **Delegated, not yet understood:**
  - The refactor that removed the hard coded copies. I set the rule and checked the results, but haven't walked through every change
  - The wording of today's predictions, the dated amendment, and the description template, which were drafted for me and checked by me before committing
- **Moved:** from not yet understood to can explain, after walking through each one:
  - From today: the logistic baseline (`evaluation/logistic.py`, its tests and `scripts/logistic_baseline.py`), the test copies, histories and slip sizes in `generator/loader.py` with `window_ending`'s new length, `first_flag_index` and the lead time tests, `scripts/test_run.py` and the guard test, `export/advisories.py` with `top_channel_in`, its tests and `scripts/export_advisories.py`, and the final table module, script and tests
  - From D8: `generator/context.py` and its tests, `tests/test_gate.py` and `scripts/gate_window.py`, `nominal_cost_baseline`, the rest of `cost_effect_cells`, `tests/test_cost_alignment.py` and `scripts/cost_alignment.py`, and `tests/test_ablations.py` and `scripts/ablations.py`. The wording of D8's predictions stays not yet understood
  - Out of v1 for now: the interface replay

### Next
1. The interface: draw the inferred zone dashed, so it looks different from the zones that were read, and tick the last exit test item
2. D12 (Sat): ship v1, and decide whether the interface replay comes back after v1

## D8 · Thu Dec 10, 2026 · Ablations

**Exit test (D8):** met. Every ablation had a prediction committed before it ran, and each one gets its verdict in the Why column below, including the ones that go against the thesis. Recall at the 5% ceiling on val, mean over seeds 0, 1 and 2, with the lowest and highest seed:

| Ablation | Recall | Lowest to highest | Change |
| --- | --- | --- | --- |
| Full model, all 857 slips | 40.2% | 37.4 to 41.9% | |
| 10 slips | 23.2% | 19.4 to 27.7% | −17.0 |
| 30 slips | 28.2% | 23.2 to 31.6% | −12.0 |
| 100 slips | 32.0% | 28.4 to 34.2% | −8.2 |
| Shuffled day order | 35.3% | 32.9 to 40.0% | −4.9 |
| D365 scrambled | 40.6% | 38.7 to 41.9% | +0.4 |
| Opcenter scrambled | 32.7% | 32.3 to 32.9% | −7.5 |
| Teamcenter scrambled | 36.8% | 33.5 to 40.6% | −3.4 |

Source: `python -m scripts.ablations`. With 155 slips in val, a single seed's recall is uncertain by about 8 points either way, so only the label count trend and the Opcenter drop are clearly bigger than the noise.

The ablations, from the preregistration:
- label count: train on 10, 30, 100 and then all the slipped stages
- shuffled time order: if shuffling doesn't hurt, the claim that order matters is wrong
- dropping one system at a time, if there's time

Carried over from D7, first thing: walk through `model/calibration.py`, `model/attribution.py` and both scripts. Cost alignment and the corroboration gate also slipped here from D6, along with the starved cell known failure.

### Built
- `model/ablations.py`: three transforms for the ablations. `keep_slips` keeps every stage that didn't slip and a random handful of slips, `shuffle_days` shuffles each window's days with all 6 channels of a day kept together, and `scramble_system` gives every stage one system's channels from another random stage. 11 tests, committed red first. `scripts/ablations.py` trains all 3 seeds for each one and prints the table, saving each run as `ablation-<name>` so the original runs stay the ones everything else reads
- `generator/context.py`: what the gate and cost alignment read about each stage beyond the model's window. That's family 0's requalifications and every cell's daily cost and Opcenter channels over the same 60 days, cached next to the split. 4 tests, committed red first
- `gate_passes` in `gate/corroboration.py`, 7 tests committed red first, and `scripts/gate_window.py`, which picks the window on val by the rule written down beforehand
- `gate/cost_alignment.py`: the nominal cost baseline and `cost_effect_cells`, 11 tests committed red first, and `scripts/cost_alignment.py`, which reports the evidence on val
- The supplier capacity disturbance's root label now says D365, the name the contracts use, not Dynamics 365. Attribution compares a stage's top system against its root by name, so on test the root check for that disturbance would have scored 0% no matter what. A new test checks every root against the contracts' system names, run red first. It only changes the label, not the data or any trained model

### Decided
- The gate's window is 5 days, picked on val by the rule above. It keeps exactly half the caught slips on seed 0 and beats 10 days by only 0.7 points of hit rate, so I'm reporting 10 days next to it. I'm not changing the rule after seeing the results
- The starved cell known failure stays, with a new reason. Cost alignment shows the check works, and D3's supply cut is just too mild to trip it. Making the cut stronger would change the generator's fingerprint after every model was trained, the day before the test run, so it waits until after v1
- Dropping a system scrambles its channels between stages instead of setting them to the train mean. A constant channel has a standard deviation of 0, so normalizing would divide by zero. Scrambling keeps the values and their spread real and only breaks their link to the label
- The gate only looks for requalifications on family 0. That's the family the model's channels come from and where both disturbances hit. Every stage uses all 3 families, and across all 3 a requalification lands in almost every window, so the gate would pass nearly everything and filter nothing
- The gate's window is the last W days up to the prediction day, with W picked on val from 5, 10, 20, 30 and 60. The rule, written before looking: take the W with the highest share of passed flags that actually slip, as long as the gate still keeps at least half of the slips the transformer caught. Without that floor, a tiny window that passes almost nothing could win just by looking precise
- Cost alignment uses the same window as the gate, so every piece of evidence in an advisory covers the same days
- Ablations go first, since they're today's exit test and their training can run while I write the gate and cost alignment by hand. If cost alignment doesn't fit, it moves to D9 morning

### Expected vs actual
Written before each run.

| Expected | Actual | Why |
| --- | --- | --- |
| Label count: training on only 10, 30 or 100 of train's 857 slipped stages, keeping every stage that didn't slip, 3 seeds each, recall at the 5% ceiling on val against the full model's 40.2% average. With 10 slips, recall falls to around 15 to 30%, about the dashboard's level or below, since `pos_weight`, how much each slip counts in the loss, jumps to about 900 and 10 stages dominate the loss (70% sure). With 30 slips it lands at 25 to 35% (55%). With 100 slips it's within 5 points of the full model (50%). If 10 and 30 fall apart, the preregistration makes pretraining the first thing after v1 | Two of three right. With 10 slips recall was 23.2% (19.4 to 27.7% across seeds), and with 30 it was 28.2% (23.2 to 31.6%), both inside my ranges. With 100 it was 32.0% (28.4 to 34.2%), 8.2 points under the full model's 40.2%, so the within 5 points call was wrong. The best epoch was often 1 with few slips. Source: `python -m scripts.ablations labels` | Recall climbs steadily with more slips (23, 28, 32, then 40%) and never really falls apart, but even 100 slips leaves a big gap. The model needs most of its 857 examples. That makes pretraining worth trying after v1, even though the preregistration's trigger, recall falling apart at 10 to 30 slips, wasn't clearly hit. With so few slips, the model learns what it can in one epoch and then starts memorizing them |
| Shuffled time order, 3 seeds, with every window's days shuffled (each day's 6 channels kept together) in both train and val. Recall drops less than 5 points (60% sure). That would go against the thesis that a slip shows up as a chain of events across systems over time, but most of the signal sits in `eco_churn`, a 20 day trailing count, and in `receipt_lateness` levels, and both survive shuffling, since the values stay and only their order is lost | Right on the average, but it hides a split. Recall was 35.3% (32.9 to 40.0%), a drop of 4.9 points. Seed 0 actually went up, from 37.4 to 40.0%, while seeds 1 and 2 both fell about 9 points, to 32.9%. Source: `python -m scripts.ablations shuffle` | Order helps on two seeds out of three, by a fair amount, but not reliably. That's weaker than the thesis claims, since most of what the model uses survives shuffling. It isn't proof that order doesn't matter either. With 155 slips in val, a 5 point average change is inside the noise |
| Scrambling one system at a time, 3 seeds each, by giving every stage that system's channels from another random stage. Teamcenter costs the most, dropping recall to 25 to 32% (65%). D365 costs a few points (55%). Opcenter costs the least, under 3 points (55%), even though attribution put it on top, which would mean its attribution share was inflated by having three channels. All 21 ablation runs (7 ablations × 3 seeds) take about 25 to 35 minutes | Wrong on all three. Scrambling Opcenter cost the most: 32.7% (32.3 to 32.9%), 7.5 points down, with every seed below the full model's lowest seed. Teamcenter cost 3.4 points, at 36.8% (33.5 to 40.6%), not the 25 to 32% I expected. D365 cost nothing, at 40.6% (38.7 to 41.9%). All 21 ablation runs took about 40 minutes. Source: `python -m scripts.ablations` | I had the order wrong. Opcenter is the one result here that's clearly real, since all three seeds moved together, so its top spot in the D7 attribution wasn't just from having three channels. D365 adds nothing the model can't get elsewhere, probably because late receipts already show up downstream in Opcenter's dwell and work in progress. Teamcenter's root signal helps, but less than the downstream symptoms do |
| Picking the window W for the corroboration gate, which only passes a flag if family 0 had a requalification in the last W days, on val, 3 seeds, with W from 5, 10, 20, 30 and 60 days. The rule, set before looking, picks the W with the most flags that slip, as long as it keeps at least half the caught slips. Without the gate, about 40% of the transformer's flags actually slip (the hit rate), about 60 caught slips out of about 152 flags per seed. With the gate at the chosen W, that only rises a few points, to about 42 to 48% (60% sure). Most caught slips are ECO churn stages full of requalifications, but many false alarms are disturbed stages that just didn't slip, and they have the same requalifications, so the gate can't tell them apart. The chosen W is 20 or 30 days (55%), since 5 or 10 days will drop under the floor of keeping half the caught slips, with requalifications lagging engineering changes by about 5 days and the disturbance starting up to 40 days back. At 60 days the gate passes over 90% of flags and barely filters anything (75%) | Two of three right. The rule picked 5 days, not 20 or 30. Without the gate, 38.7, 41.4 and 41.0% of flags slipped. At 5 days the hit rate averaged 45.2%, inside my range, but the gate kept only 50.0, 56.9 and 53.1% of caught slips, so seed 0 sat exactly on the floor. 10 days came second at 44.5% while keeping about 82%. At 60 days it passed every flag. Source: `python -m scripts.gate_window` | The rule did what it said, but it picked a window that's right on the edge, and 10 days was within a point of it while keeping far more slips. I'm keeping 5 days, since changing the rule after looking would be tuning on val, and reporting the near tie next to it. The bigger point is that the gate barely helps here. It buys about 5 points of hit rate by dropping half the caught slips, because the false alarms are mostly disturbed stages too, with the same requalifications |
| Cost alignment, which looks for a cell whose cost runs high while its flow stays inside its normal limits, on val, 3 seeds, in the gate's 5 day window, with the nominal baseline from seeds 6000 to 6099. Cost effects are rare, on under 15% of caught slips (60% sure), since a cell's cost needs to be more than 2 standard deviations above normal on 3 of the 5 days, and D3 already found a starved assembly's cost doesn't clear that on half the days. The share on caught slips is higher than on stages that didn't slip, but within about 5 points (55%). Most of the cells it names are assembly, cell 3, where idle time and expedite freight land (60%), since cells 0 and 1 are slowed and their own flow often crosses its limits, which rules them out. That would mean the starved cell known failure (D3's test that a 20 day supply cut shows up in assembly's cost, which still fails) stays an honest known failure, since cost alignment shows the same weak cost signal (65%) | Mostly wrong, in a good way. 32.8, 32.3 and 28.1% of caught slips had a cost effect (intervals 20.7 to 44.8, 21.5 to 44.6 and 17.2 to 39.1%), against 1.6% of the 1,845 stages that didn't slip, so both the under 15% call and the within 5 points call were wrong. Assembly was named most, 16 to 19 times per seed, then cell 1 six times, so the assembly call was right. 91 to 92% of the named cells were in `affected_cells`, the cells the generator records the disturbance hitting. Each cell's flow crossed its nominal limits on only 2 to 3% of nominal days. Source: `python -m scripts.cost_alignment` | I expected the starved cell finding from D3 to carry over, but it doesn't. D3's supply cut is mild and spread over 20 days, and assembly's buffers absorb it. Right before an ECO churn stage slips, assembly is actually short, so idle time and expedite freight spike over a few days while its flow stays inside its limits. That's exactly the pattern cost alignment looks for, and it almost never shows up on stages that didn't slip. The short 5 day window helps too, since a spike only has to last 3 days. So the known failure stays, but its reason now says the check works and that cut is just too mild |

### Learned
- An ablation can overturn how I read an earlier result. I explained Opcenter's top spot in attribution away as a counting artifact, and scrambling Opcenter showed the model really does depend on it
- The model needs most of its slips. Even 100 of 857 left recall 8 points short, so label scarcity is a real limit and pretraining is worth testing
- An average can hide a split. Shuffling cost 4.9 points on average, but one seed went up and two fell about 9
- A preregistered rule can pick something right on its own edge. The gate's 5 day window kept exactly half the caught slips on one seed. I'd rather report that than quietly change the rule
- A gate only helps if false alarms look different from real hits on what it checks. Here both are mostly disturbed stages with the same requalifications, so the gate barely filters
- Cost alignment worked far better than I expected, because a slip about to happen leaves a short, sharp cost spike at assembly. A finding from one setup (D3's mild supply cut) didn't carry over to another

### Ledger
- **Built by hand:** `gate_passes`, the guard and its message in `cost_effect_cells`, the gate and cost window decisions, and keeping the 5 day window and the known failure instead of changing them after looking
- **Delegated, can explain:** `model/ablations.py`, which I typed from a walkthrough of every line and decision
- **Delegated, not yet understood:**
  - Ablations: `tests/test_ablations.py` and `scripts/ablations.py`
  - Gate: `generator/context.py` and its tests, `tests/test_gate.py`, and `scripts/gate_window.py`
  - Cost alignment: the rest of `cost_effect_cells` (I asked for it to be finished), `nominal_cost_baseline`, `tests/test_cost_alignment.py`, and `scripts/cost_alignment.py`
  - The wording of today's predictions, which were drafted for me and checked by me before committing
- **Moved:** `tests/test_calibration.py`, `scripts/calibrate.py`, the loop in `integrated_gradients`, `system_shares`, `tests/test_attribution.py`, `scripts/attribution.py`, and `latest_run` and `load_trained_model` in `evaluation/runs.py`, from not yet understood to can explain, after walking through each one and explaining every part of it. I also walked through `model/calibration.py`, which was already mine

### Next
1. Walk through `generator/context.py`, the cost alignment code and today's scripts, and the D7 morning cleanup still on the list
2. The one test run on D9, with a prediction first: the final claim, calibration, attribution, the gate and cost alignment on test, for both disturbances
3. Export real advisories for the interface

## D7 · Wed Dec 9, 2026 · Calibration and attribution

**Exit test (D7):** met, on val.
- Calibration error dropped from between 0.21 and 0.31 to between 0.014 and 0.027. The 0.05 bar on test gets checked on D9
- My integrated gradients matched Captum to 1e-4, and the attributions added up to the logit change within 0.022
- The root share got reported, and it isn't great. Teamcenter was on top for 34.0, 16.1 and 9.3% of the caught ECO churn slips, and Opcenter for the rest. The two methods agreed on 98 to 100%, and the expected order of Teamcenter, then D365, then Opcenter didn't show up. D365 and Teamcenter peaked in the last week on every seed, and Opcenter peaked in week 9 of 12 on seeds 0 and 1

Since Gate 1 failed on D6, the morning went to walking through `train.py` and `gate1.py` and trying one fix. The raw attention comparison got cut to make room.

### Built
- Two new tests in `tests/test_train.py`. One checks that the model handed back really is the best epoch and that training stops `patience` epochs later. The other checks that the same seed trains the exact same model. The first one catches a missing `deepcopy`, which I confirmed by turning it off
- `calibration_windows` in `generator/dataset.py`, so the dashboard's calibration windows are built in one place instead of five. Gate 1, the D3 and D4 diagnostics, and two test files all use it now, and Gate 1 no longer imports anything from a test file. A test pins it down, run red first, and Gate 1 reran with exactly the same numbers afterward
- `generator/measure.py`: the measuring helpers (`stage_slipped`, `stage_windows`, `peak_lag`, `requalifications` and a few more) moved out of the test files. The diagnostics scripts used to import them straight from tests, so editing a test could quietly change a diagnostic. Now the tests and the scripts both import from one place, and nothing imports from a test file anymore. It's a move, not new behavior, so the existing tests were the check
- Every training run now saves a fingerprint of the data and its training settings, and Gate 1 refuses to run if any seed was trained on different data or with different settings than the others. 6 tests, run red first. The old runs had no fingerprint, so Gate 1 turned them away, which meant retraining all 3 seeds
- Temperature scaling in `model/calibration.py`: removing the shift `pos_weight` puts on the logits, fitting T on the calibrate split, the calibrated probabilities, and expected calibration error. 6 tests, committed red first. `scripts/calibrate.py` fits T for each seed, reports calibration on val before and after, and saves T next to each run
- Integrated gradients in `model/attribution.py`, checked against Captum to 1e-4, with attributions that add up to the change in the logit, plus `system_shares` to add them up by system. 9 tests, committed red first. `scripts/attribution.py` runs it and GradientShap on the caught ECO churn slips in val, and checks the result against a model with random weights. `latest_run` and model loading moved into `evaluation/runs.py`, since three scripts needed them, and Gate 1 reran with the same numbers

### Decided
- I stopped after one fix. Fix A moved recall by about as much as the seeds already differ from each other, so the obvious lever wasn't the problem. More tries would mean fishing on val, and a pass after five tries wouldn't mean much. Gate 1 gets reported as failed, which the preregistration says happens either way
- The original model is the one I carry forward, with dropout and weight decay back at 0. Its recall on val was a bit higher (40.2% against 38.7% on average), it's simpler, and every earlier number refers to it. The dropout code stays, off by default and tested
- First fix for Gate 1 is dropout and weight decay, because neither one touches the frozen contracts. Shrinking `d_model` to 32 would mean changing a contract, so it only comes up if this doesn't work. Both default to 0 in the code, so the defaults still train exactly like the first runs, and the training script is the one place they're switched on
- When I try a fix for Gate 1, I retrain all 3 seeds before running it. Gate 1 reads each seed's newest run, so retraining only one seed would mix two different setups

### Expected vs actual
Written before each run.

| Expected | Actual | Why |
| --- | --- | --- |
| Retraining seeds 0, 1 and 2 with nothing changed, just so they save a fingerprint and settings: identical numbers. Best val losses of 0.856, 0.841 and 0.816 again, and Gate 1 prints the same table with 0 of 3 seeds passing, since the determinism test says the same seed trains the same model. Written while the retrain was running, before I saw any output | Right on both halves. Every epoch of all 3 seeds matched yesterday exactly, with best val losses of 0.8557, 0.8414 and 0.8156 again. Gate 1 got past the new setup check and printed the same table: dashboard 34.2%, transformer 37.4, 41.9 and 41.3%, 0 of 3 seeds passing. My first retrain only did seed 0, since I left off the seed numbers, so I ran seeds 1 and 2 after | Training is fully repeatable, so any change in Gate 1 from here on comes from a change I made, not from noise between runs. It also shows the new check works both ways: it turned away the old runs, then let through runs saved with a fingerprint and matching settings |
| The first fix tried for Gate 1 (fix A): dropout 0.1 and weight decay 0.01, on all 3 seeds, nothing else changed. The best epochs come later than 3, 7 and 6, since both of these slow down memorizing (70% sure). Best val loss gets a little better than 0.856, 0.841 and 0.816 (55%). Recall at the ceiling goes up a few points on average from 37 to 42% (50%), though regularizing usually helps the loss more than it helps ranking the top 5%, which is what D6 taught me. Gate 1 passes on all 3 seeds (20%). Seed 0 is only 3 points ahead of the dashboard, and dropout rarely adds the 6 or more points it would need, so I expect it to close the gap, not clear it. Training takes about 8 to 10 minutes | Gate 1 still doesn't pass, 0 of 3 seeds passing. Best epochs were 4, 7 and 6, so only seed 0's came later and the 70% call was mostly wrong. Val loss got better on seeds 0 and 1 (0.836 and 0.815) and worse on seed 2 (0.829), a little better on average, so that call was right. Recall went 38.1, 41.9 and 36.1%, against 37.4, 41.9 and 41.3% before. Seed 2 lost 5 points and the average dropped from 40.2 to 38.7%, so the recall call was wrong. The paired intervals for the transformer's lead over the dashboard were −4.0 to +11.9, −1.2 to +16.6 and −6.2 to +10.1. It only took about 4 minutes, not 8 to 10. Source: `python -m scripts.gate1` | Regularizing nudged the loss down and did nothing for recall, the same split I saw on D6. The changes per seed are about as big as the differences between seeds, so this looks like noise, not progress. Overfitting doesn't seem to be what's holding recall back |
| Retraining the original transformer after setting dropout and weight decay back to 0: identical to the first runs. Best val losses of 0.8557, 0.8414 and 0.8156, and Gate 1 prints transformer recall of 37.4, 41.9 and 41.3% again, 0 of 3 seeds passing, since fix A switched the optimizer from Adam to AdamW, and AdamW with no weight decay updates exactly like Adam | Right. Every epoch of all 3 seeds matched the first runs, and Gate 1 printed transformer recall of 37.4, 41.9 and 41.3%, 0 of 3 seeds passing, the same intervals to the decimal | Switching to AdamW didn't change the original transformer at all, so the model carried forward is exactly the one every earlier number describes, and it's now the newest run for each seed, which is what Gate 1 and calibration read |
| Temperature scaling on all 3 seeds, fit on the calibrate split and measured on val. The temperature T, the number each logit gets divided by, lands between 0.8 and 1.5 on every seed, since early stopping on val loss usually stops a model before it gets very overconfident, so I don't expect a big correction. If it's well above 1.5, the model is more overconfident than I thought. Before calibrating, plain sigmoid of the logits has an expected calibration error above 0.25 on every seed, since a `pos_weight` of about 10.7 makes the model act like slips are about 10 times more common than they are, so its average prediction sits far above the real slip rate of about 8.5%. After removing the shift `pos_weight` adds (subtracting log 10.7 from every logit) and dividing by T, it drops below 0.05 on all 3 seeds, with most of the gain coming from removing the shift and less from T. Recall at 5% false alarms doesn't change at all, since calibrating never changes the order of the scores. This is only about val, and the 0.05 bar on test gets checked on D9 | Half right. After calibrating, the error was 0.017, 0.027 and 0.014, all under 0.05, and recall didn't move at all. Removing the shift did most of the work, getting it to 0.015, 0.042 and 0.018 on its own. T came out 0.951, 0.727 and 1.062, so seed 1 missed my range. Before calibrating, the error was 0.241, 0.305 and 0.210, so only seed 1 went over 0.25. Source: `python -m scripts.calibrate` | I expected a little overconfidence, but T under 1 means the model is underconfident, which makes sense since early stopping quits before it gets sure of itself. The error before was lower than I guessed because most stages still got low scores. T helped seeds 1 and 2 a little and made seed 0 a hair worse, which can happen since it's fit on calibrate and measured on val |
| Attribution on val, all 3 seeds, with integrated gradients and GradientShap from a baseline of all zeros (after normalizing, zero is the train average). On correctly flagged stages that had the ECO churn disturbance, Teamcenter, where ECO churn starts, is the top system by integrated gradients on 40 to 70% of them, on every seed (60% sure). `eco_churn` is the root and carries most of the signal, but `receipt_lateness` carries some too, and Opcenter adds up three channels, so even noise gives it a head start. When Teamcenter isn't on top, I expect D365 second. There should be about 40 to 55 of these stages per seed, so the interval will be wide. Integrated gradients and GradientShap pick the same top system on at least 80% of those stages, and their system shares correlate above 0.8, since both average gradients from the same baseline (65%). Added up by week, Teamcenter peaks before D365 on average (55%), and D365 peaking before Opcenter is a coin flip (45%), since dwell only lags variance by about 4 days, which is less than a week. With the weights randomized, Teamcenter's top share falls to about chance, 33% or less, and agreement with the trained model's shares drops sharply (85%). If it doesn't, the attributions describe the inputs and not what the model learned. It takes about 2 minutes | Wrong on the root, right on the checks. Of 114 ECO churn slips, the model caught 53, 56 and 54. Teamcenter was on top for only 34.0, 16.1 and 9.3% of them, and Opcenter for the rest. D365 never came out on top. GradientShap agreed on 100, 98.2 and 100%. The peak order was wrong too. D365 and Teamcenter peaked in week 12, the most recent, on every seed, and Opcenter peaked in week 9 on seeds 0 and 1 and week 12 on seed 2. The model with randomized weights never put Teamcenter on top, so the sanity check passed. Completeness, the check that a stage's attributions add up to its change in score from the baseline, held within 0.022. My first two runs gave slightly different agreement numbers because Captum uses numpy's random generator and I'd only seeded torch's. After seeding both, reruns matched exactly. Source: `python -m scripts.attribution` | Opcenter wins by having three channels, not by any one of them mattering most. Per channel, `eco_churn` was still the biggest input, at 25 to 37% on its own against 16 to 19% for each Opcenter channel. The GradientShap agreement is mostly built in, since with one baseline it's basically a sampled version of integrated gradients. D365 and Teamcenter both peak in the last week, so weekly peaks can't show which of them came first, and Opcenter peaking earlier on two seeds is the opposite of the order I expected. The randomization check is the result I trust most |

### Learned
- Regularizing moved val loss and did nothing for recall, the same gap between loss and ranking that D6 showed. When the change from a fix is about as big as the difference between seeds, I can't tell it apart from noise
- Almost all of the miscalibration came from `pos_weight`, not from the model. Taking off `log(pos_weight)` alone brought the error from between 0.21 and 0.31 to between 0.015 and 0.042, before T did anything
- T under 1 means the model is underconfident, so fitting T spreads its scores out. I expected a little overconfidence, but early stopping quits before a model gets there
- Calibrating never changes which stages rank highest, so recall at the ceiling stayed exactly the same. Calibration is about whether a 30% really means 30%, not about catching more slips
- Expected calibration error weights each bin by how many stages land in it. About 75% of stages sit in the lowest bin, so that bin mostly decides the number, and the middle bins can be off by 10 points or more without moving it much
- Adding attributions up by system rewards systems with more channels. Opcenter has three, so it came out on top for most stages even though `eco_churn` was the biggest single input. How the shares get added up decides the answer about as much as the model does
- Matching Captum only proves my math is right. It says nothing about whether the attributions point at the root. Those are two separate checks, and only the first one passed cleanly
- The randomization check is what makes the rest worth reading. A model with random weights never put Teamcenter on top, so the trained model's attributions come from what it learned and not just from the shape of the inputs
- Seeding torch isn't enough when a library uses numpy's random generator. A number I couldn't reproduce would have gone into the build log if I hadn't run it twice

### Ledger
- **Built by hand:** `remove_pos_weight_shift`, `calibrated_probabilities` and `expected_calibration_error` in `model/calibration.py`, all of `fit_temperature`, including its loss line, the guards in `integrated_gradients`, choosing option C for calibration, and stopping Gate 1 after one fix
- **Delegated, can explain:** nothing new today
- **Delegated, not yet understood:**
  - Morning cleanup: `calibration_windows` and its test, `generator/measure.py`, and the fingerprint check with its 6 tests
  - Calibration: `tests/test_calibration.py` and `scripts/calibrate.py`
  - Attribution: the loop in `integrated_gradients` (I typed it, but it was given to me line by line), `system_shares`, `tests/test_attribution.py`, `scripts/attribution.py`, and `latest_run` and `load_trained_model` in `evaluation/runs.py`
  - The wording of today's predictions, which were drafted for me and checked by me before committing
- **Moved:** `model/train.py`, `tests/test_train.py` (including the 2 new tests) and `scripts/gate1.py`, from not yet understood to can explain, after walking through each one and explaining every part of it

### Next
1. Walk through `model/calibration.py`, `model/attribution.py` and both scripts, so they can move to can explain
2. Cost alignment and the corroboration gate, which slipped from D6, and settle the starved cell known failure with them
3. The ablations on val, 3 seeds each, with a prediction first
4. Before D9: the generator names the supplier disturbance's root "Dynamics 365" but the contracts say "D365", so the root check on test would score 0% until that's fixed

## D6 · Tue Dec 8, 2026 · Evaluate and gate

**Exit test (D6):** not met. Gate 1 ran today, a day early, and doesn't pass on any of the 3 seeds. The transformer catches more slips than the dashboard on every seed (37 to 42% against 34%), but none of the paired intervals clear 0. The logistic baseline still doesn't exist. It holds if:
- **Gate 1:** the transformer's recall at the ceiling beats the dashboard on val. The 95% paired bootstrap interval of the recall difference sits above 0, on all 3 seeds, with the transformer running without the gate. The logistic baseline gets reported next to it either way
- if Gate 1 misses, D7 morning goes to fixing it and the attention comparison gets cut

Carried over from D5, first thing: the full data training run, which was the second half of D5's exit test.

### Built
- The actual training data, built for the first time. That's 10,000 train stages (seeds 0 to 9,999) and 2,000 val stages (seeds 10,000 to 11,999). Each one is a full run of my simulated factory, with about half of them getting the ECO churn disturbance, cut down by `generator/loader.py` into a 60 day window and a slipped or not label. Nothing here is real factory data. Building it took about 14 minutes, so it's cached in `runs/data/` and stays out of git. The file names include a fingerprint of the generator settings, so if I change the generator it builds fresh data instead of reusing stale files
- `model/train.py`: the training loop. Slipped stages count extra through `pos_weight`, it keeps whichever epoch had the lowest val loss, stops after 5 epochs with no improvement, and compares val loss with the best constant guess. 4 tests in `tests/test_train.py`, committed red first
- `scripts/train_transformer.py`: trains one model per seed on the real splits and saves the weights, the train normalizer and the val scores under `runs/`
- `scripts/d6_diagnostics.py`: each split's size, slip rate and disturbed share, plus every channel's average for nominal, disturbed, slipped and unslipped stages
- Seeds 0, 1 and 2 trained, with best val losses of 0.856, 0.841 and 0.816 against the constant guess's 1.213. Seed 0 finished D5's exit test
- `dashboard_scores` in `evaluation/dashboard.py`: one score per stage, the worst channel's peak divided by its limit. A score of 1 or more is exactly when the dashboard fires. 2 tests, run red first
- `scripts/gate1.py`: sets both methods' thresholds on val stages that didn't slip, then prints recall, false alarms and the paired interval for each seed

### Decided
- The dashboard gets a score per stage so its threshold can be set on val negatives with the same `flag_threshold` as the transformer, which is what the preregistration says. Its limits still come from the calibration seeds. Only its cutoff now comes from val
- Training keeps the epoch with the lowest val loss, not the best recall. Picking epochs by recall on val would use up val faster
- Gate 1 reads each seed's most recent training run and refuses to run if its saved scores are for different stages than the val split
- Gate 1 failed, so the preregistration's rule kicks in: changes are allowed on val, each one gets logged with its date and reason, and test still only opens once. I'll limit myself to a few logged attempts, since every change I check on val makes val a little less honest

### Expected vs actual
Written before each run.

| Expected | Actual | Why |
| --- | --- | --- |
| First training run, seed 0: train and val each come out at about 6 to 7% slipped (70% sure). Val loss beats the constant guess, since the dashboard already catches about half the slips, so there's signal to learn (80%). The best epoch comes early, under 5 (50%), and after that val loss flattens while train loss keeps dropping, since train only has about 650 slipped stages to learn from (65%). It takes about 15 to 20 minutes, most of it building the data | Train came out 8.6% slipped and val 7.8%, so the slip rate call was wrong. The rest was right. Val loss bottomed at 0.856 on epoch 3, well under the constant guess's 1.213. After epoch 5, val loss climbed to 0.95 while train kept dropping to 0.67, and early stopping ended it at epoch 8. The whole run took 17 minutes: 14 building the data and under 3 training. Sources: `runs/20261208-154109-transformer-s0/run.json` and `python -m scripts.d6_diagnostics` | The 6 to 7% came from 100 val seeds on D4. On the full splits, nominal stages slip 4.0 to 4.4% and disturbed ones 11.6 to 12.6%, both about a point higher, so the mix lands near 8%. The model beats the constant guess from epoch 1, so the signal is real. It starts memorizing train after 3 epochs, which fits only having about 860 slipped stages to learn from |
| Seeds 1 and 2: both beat the constant guess, since seed 0 already did from epoch 1 (90% sure). The best epoch lands between 3 and 5 for both, with the same data putting the same overfitting pressure on them (60%). Each one's best val loss is within about 0.03 of seed 0's 0.856, since the seed only changes the starting weights and the shuffle order (50%). With the data cached, it takes about 6 minutes | Both beat the constant guess: seed 1 at 0.841 and seed 2 at 0.816, against 1.213. The best epochs were 7 and 6, so the 3 to 5 call was wrong for both. Seed 1 landed 0.015 from seed 0 and seed 2 landed 0.040, so the spread call was half right. It took about 5.5 minutes. Sources: the `run.json` in each seed's `runs/` folder | All three seeds learn and all three start overfitting, but the seed decides when. Seeds 1 and 2 learned more slowly at first and kept improving later. Across the three seeds, the best val loss runs from 0.816 to 0.856. That spread is what Gate 1 has to hold up against, and it's why the win has to show on all 3 seeds |
| Gate 1 on val, 2,000 stages with about 156 slips. Both methods flag at or just under 5% of stages that didn't slip, since `flag_threshold` never goes over (95% sure). The dashboard catches 35 to 50% of slips. It caught 6 of 13 on D4, and the diagnostics show the slips sit mostly in `eco_churn` and `receipt_lateness`, the channels it already watches (60%). The transformer catches more than the dashboard on all 3 seeds, somewhere in 50 to 65%, since its val loss is well under the constant guess (65%). Gate 1 passes on all 3 seeds (40%). With about 156 slips the paired interval is roughly 15 points wide, so the transformer needs about an 8 point lead on every seed, and its edge has to come from timing and order, not from channels the dashboard can't see | Gate 1 doesn't pass, on any seed. Both methods flagged exactly 5.0% of stages that didn't slip. The dashboard caught 34.2% of the 155 slips (26.5 to 41.9%). The transformer caught 37.4% on seed 0, 41.9% on seed 1 and 41.3% on seed 2. That puts it ahead of the dashboard on every seed, by 3.2, 7.7 and 7.1 points, but every paired interval dips below 0: −5.7 to +11.8, −1.3 to +17.0 and −1.9 to +16.2. So the false alarm call was right, the dashboard came in just under my range, and I was too high on the transformer by about 15 points. Source: `python -m scripts.gate1` | The transformer is ahead every time, just not by enough to prove it. With 155 slips the interval is about 9 points either side, and a 7 point lead doesn't clear that. I read its val loss (0.82 to 0.86 against 1.21) as a sign it would catch a lot more slips, but val loss scores every stage, and Gate 1 only cares about the top 5% of scores. Those two can disagree. The dashboard also watches the two channels where most of the slip signal sits, so the transformer's edge has to come from timing and order, and so far that edge is small |

### Learned
- Lower loss doesn't mean more slips caught. Val loss judges every stage, while Gate 1 only looks at the top 5% of scores. The transformer won clearly on loss and only slightly on recall
- 155 slips is still a small number. A 7 point lead comes with an interval about 9 points wide on each side, so it could be noise
- The model starts memorizing train after 3 to 7 epochs. With about 860 slips in train, it runs out of new things to learn fast
- The diagnostics said the slip signal sits mostly in `eco_churn` and `receipt_lateness`, which are exactly what the dashboard watches. I should have taken that more seriously in my prediction
- The full splits slip about a point more than the 100 seed estimate from D4, in both groups. Small samples on D4 made everything look a bit cleaner than it is
- Writing the prediction down first made the fail easier to read. I can see exactly which part of my thinking was off

### Ledger
- **Built by hand:** the predictions, choosing to stop on val loss, and the rule to only try a few logged changes after the fail
- **Delegated, can explain:** nothing new today
- **Delegated, not yet understood:** `model/train.py` and its 4 tests (walked through, but I can't explain it yet), `scripts/train_transformer.py`, `scripts/d6_diagnostics.py`, `dashboard_scores` and its 2 tests, and `scripts/gate1.py`
- **Moved:** nothing today. `train.py` got walked through, but I can't explain it on my own yet, so it stays where it is

### Next
1. D7 morning: try to fix Gate 1 on val. First the cheap stuff for overfitting: dropout, weight decay, or shrinking `d_model` to 32 like the risk table suggests. Each try gets a prediction, a log entry with its reason, and all 3 seeds
2. If a few logged tries don't get it over, report Gate 1 as failed and keep going. A fail is a result the preregistration says I report either way
3. Then the rest of D7: temperature scaling on calibrate, and attribution. The attention comparison is cut
4. Walk through `train.py` and `gate1.py` so they can move out of not yet understood

## D5 · Mon Dec 7, 2026 · Transformer model

**Exit test (D5):** met, finished on Tue Dec 8. The model can memorize 32 samples (`test_overfits_32_samples` passes), and on the full data seed 0's val loss bottomed at 0.856 against the constant guess's 1.213. It holds if:
- the model overfits 32 samples to almost zero loss
- on the full data, val loss falls and the model beats just predicting the base rate

### Built
- Tighter tests for `paired_recall_difference_ci`. Identical methods now have to give exactly zero, flags on stages that didn't slip can't change anything, a small real gap has to show up, and a resample with no slips gets refused
- `model/attention.py`: scaled dot product attention and multi head attention, written by hand. It matches PyTorch to 1e-5 on outputs, per head weights, masks and gradients. 10 tests in `tests/test_attention.py`, written first
- `generator/loader.py`: turns a split's seeds into windows and slip labels. Half the seeds get disturbed, decided by the seed. Each split gets cached in `runs/data`, test stays locked, and the normalizer only ever sees train. 7 tests in `tests/test_loader.py`
- `model/transformer.py`: embeds each day's 6 channels, puts a CLS token in front, adds learned positions, runs 2 pre norm blocks built on my attention, and reads one logit off the CLS token. 6 tests in `tests/test_transformer.py`, written first, including the 32 sample overfit

### Decided
- When stages tie at the cutoff and flagging all of them would go over the ceiling, `flag_threshold` drops all of them. So a method can land under 5% on val, but never over
- On test I'll report each method's real false alarm rate next to its recall. Thresholds come frozen from val, so the rate can drift from 5%
- Temperature scaling gets fit on calibrate before I set the transformer's threshold on val, so the threshold is in the same units the advisory shows
- I kept the old identical methods test and made it check for exactly (0.0, 0.0). If only the non slip test fails, I know it's the slip filtering that broke and not the pairing
- A resample with no slipped stages now raises instead of quietly giving back (nan, nan)
- A fully hidden row in attention raises instead of returning nan. The CLS token can always see itself, so this should never happen inside the model
- Whether a seed is disturbed comes from its own random stream, so it can't shift any number the simulation or the onset draws
- The normalizer is fit on train and reused for val and test, so nothing about val leaks into training
- The blocks are pre norm. It trains more reliably in a small model than the post norm setup from the original paper
- Gate 1 moves from Tue Dec 8 to Wed Dec 9, since D5 ran a day over. The gate and cost alignment move to D8 morning, which is already the plan's fallback when D6 gets crowded

### Expected vs actual
Written before each run.

| Expected | Actual | Why |
| --- | --- | --- |
| Paired interval tests: of the 4 new or changed tests, 3 pass right away (exactly zero for identical methods, ignores flags on stages that didn't slip, catches a small real gap) and 1 fails (refuses a resample with no slips), since the guard isn't written yet. No confidence written | Right. Before the guard: 11 passed and 1 failed, with numpy warning about an empty slice instead of raising. After the guard: all 12 harness tests passed, and the full suite was 91 passed with 1 known failure. I wrote the prediction down first but didn't commit it before running | The 3 that passed right away just pin down things the function already did. The no slips case was the only real gap, and without the guard it would have handed back (nan, nan) without a word |
| No prediction written for the attention tests | The 5 single head tests passed on the first run. In multi head I split key and value using the query's length, which got caught in review before I ran anything. After fixing it, all 10 passed | The tests use 5 queries and 6 keys on purpose, so mixing up the lengths blows up as a shape error instead of giving a quietly wrong answer. Writing the function on the last two dimensions let multi head reuse it for all 4 heads at once |
| No prediction written for the loader | 7 of 7 passed. The loader was delegated, and its tests were written alongside it, not red first | Most of it reuses D3's functions, so the tests mostly check the glue: the right run, the right stage, and the same definition of slipped |
| No prediction written for the transformer tests | Red on the stub: 5 failed on `NotImplementedError`, and the overfit test failed because the stub had no parameters to train. Once the model was written, 6 of 6 passed and the 32 sample loss dropped under 0.05 | The overfit test is the first half of the exit test. If a model can't memorize 32 random samples, something's disconnected, and the gradient test would show what |

### Learned
- Attention can't tell order on its own. Without learned positions, shuffling the 60 days gives the same prediction, and the D8 shuffled order ablation would be meaningless
- Writing attention over the last two dimensions is what makes multi head cheap. Once the heads sit next to the batch, one function runs all 4 at once
- Giving queries and keys different lengths in the tests turns a mix up into a crash instead of a quiet wrong answer. It caught my own mistake
- `nan_to_num` after softmax just hides a fully masked row. Raising is louder, and it's how the rest of my code handles bad input
- A test against numbers I worked out on paper shows I understand the formula. A test against PyTorch only shows I agree with PyTorch
- D5 ran a whole day over. Finishing it took Tuesday morning, so D6 starts in the afternoon

### Ledger
- **Built by hand:** most of `model/attention.py`. In `scaled_dot_product_attention` that's the scores, scaling, masking, softmax and output. In `MultiHeadAttention` it's the head split, mask reshape, merge and output projection. Also the test helpers `random_qkv`, `random_inputs` and `hide_last_keys`. In `model/transformer.py`: all of `Block`, `SlipTransformer.__init__`, and the channel check, embedding and CLS token lines in `forward`
- **Delegated, can explain:** the last three lines of `SlipTransformer.forward`, which add the positions, run the blocks and read the logit off the CLS token
- **Delegated, not yet understood:** the 4 new or changed paired interval tests in `tests/test_harness.py` and the no slips guard in `paired_recall_difference_ci`. The 10 attention tests and `matched_pair` (I typed the hand worked example and `matched_pair` but didn't write them). Two pieces of `model/attention.py`: the fully hidden row check and the three projection lines at the top of `forward`. `generator/loader.py` and its 7 tests. The 6 transformer tests
- **Moved:** `flag_threshold` and `paired_recall_difference_ci` to can explain, after I worked through the walkthrough questions

### Next
1. First thing on D6, finish this exit test: a training script that builds and caches train and val, trains with `pos_weight`, and checks val loss against the best constant guess. Prediction first
2. D6: train seeds 0, 1 and 2, then run the harness on val against the dashboard for Gate 1, which is now Wed Dec 9
3. Give the dashboard one score per stage, with its threshold set on val negatives, so it's compared the same way as the transformer
4. The logistic baseline only if D6 has room. It's still first on the cut list
5. Walk through the loader and the attention tests so they can move out of not yet understood

## D4 · Fri Dec 4, 2026 · Baselines and evaluation harness

**Exit test (D4):** partly met. Both dashboard charts miss most disturbed stages on val (19% and 12% flagged), so no retune was needed, and the preregistration froze at 2:06 PM. The harness reports recall, its bootstrap interval and lead time for the dashboard on val, but the logistic baseline doesn't exist yet, so "both baselines" isn't met. It holds if:
- the harness reports every metric (recall at the false alarm ceiling, lead time, bootstrap confidence interval) for both baselines on val
- the dashboard baseline misses most disturbed stages at the ceiling. If it catches them, the ECO churn disturbance is too obvious, so retune it on val within one 45 minute timebox
- `docs/preregistration.md` is frozen before 5:00, with the final disturbance magnitudes and slip rate filled in

Carried over from D3, first thing: make each requalification lower supplier output for a while, check the 16% nominal slip rate on seeds 7000 to 7049, and pick the ECO churn disturbance's size.

### Built
- Option 2 in the generator, the D3 plan to make requalifications slow supply down: each requalification now cuts its supplier's capacity by 15% per unit of disruption, with suppliers at 35% headroom
- `scripts/d4_diagnostics.py`: a grid over the capacity cut and supplier headroom, recalibrating the screen for each pair
- `evaluation/harness.py`: `flag_threshold`, `recall_at_threshold`, `bootstrap_ci` and `paired_recall_difference_ci`, with 6 tests in `tests/test_harness.py` written first
- `evaluation/dashboard.py`: `chart`, `fit_dashboard`, `dashboard_flags` and `first_flag_day`, for both the moving average and the cumulative sum, with 11 tests in `tests/test_dashboard.py` written first
- `lead_times` in the harness, with 3 tests written first
- A `dashboard` mode in `scripts/d4_diagnostics.py` that prints the dashboard's full row on val: false alarms, disturbed stages flagged, recall with its interval, lead time, and which channels fire
- The frozen preregistration, plus one wording amendment
- End of day: 88 passed and 1 known failure

### Decided
- Each requalification now lowers its supplier's capacity by 15% per unit of disruption, recovering as the disruption fades, on top of making deliveries lumpier
- Suppliers get 35% headroom (`supplier_capacity` 1.35, up from 1.15), picked from two grids on val: nominal slips 3%, the ECO churn disturbance 10% (3.3×), with 84% under the screens
- Half of all seeds get the ECO churn disturbance, so about 6 to 7% of stages slip overall, replacing the preregistration's draft target of 10%
- The preregistration's stage definition, magnitudes and slip rate are filled in
- The dashboard baseline is the moving average (weight 0.2), picked on val. It's the harder opponent: 19% of disturbed stages flagged against 12% for the cumulative sum, at about the same false alarm rate
- The preregistration froze at 2:06 PM. At 2:07 its opening line got amended to say it was written before any model exists, since the data and the disturbance already did
- Lead time is the slip day (planned completion + 6) minus the first flag day, counted only on slipped stages that got flagged. The dashboard's first flag is the first day any channel fires. The transformer only scores once, so its lead time needs scoring on a sliding window, which waits for D6
- The logistic baseline moves past D4. It's first on the cut list

### Expected vs actual
Written before each run.

| Expected | Actual | Why |
| --- | --- | --- |
| After option 2, the nominal slip rate stays inside 8%, moving from about 4% to maybe 5%. One requalification only drops capacity to about 3.9 a day for about a day. 75% sure | Wrong. The nominal slip rate jumped to 26% over all stages, and 35% for the picked stage on val | I reasoned about one requalification at a time. What matters is the average. Ordinary requalifications keep each family's disruption around 0.5, which eats about half of the supplier's 15% headroom all the time, and assembly needs all 3 families, so any one running short blocks it. The line went from comfortable to nearly saturated |
| At 3× for 30 days, ECO churn slips reach at least 2× nominal (65% sure), since overlapping requalifications average about 1.5 disruption and leave the line about 12 units short. At least 80% stay under the screens (55% sure), with `wip` the likely new giveaway if not | Slips rose to 39%, but nominal rose to 35%, so the gap shrank to almost nothing. 83% stayed under the screens | Wrong on slips, right on the screens. The disturbance got stronger, but nominal got stronger faster, so the contrast the model needs disappeared |
| Little's law and the lags still pass. The suite shows 1 failure: `test_disturbance_raises_slip_rate` as `XPASS(strict)`, because option 2 worked | Little's law and the lags passed. The slip test stayed a known failure, and the nominal slip test failed instead (26% vs at most 8%) | Wrong. Option 2 as tuned broke nominal instead of fixing the disturbance |
| First tuning grid (effect 0 to 0.10, headroom 1.15 and 1.25), no prediction written | Best was effect 0.10 with 1.25 headroom: nominal 6%, disturbed 11% (1.8×), 85% under the screens. At 1.15 headroom every effect made nominal worse without widening the gap | Nominal disruption averages about 0.5 and the disturbance about 1.5 to 2. A big ratio needs headroom that absorbs the first but not the second, and 1.15 is too thin for that |
| Second grid (effect 0.10 to 0.25, headroom 1.25 and 1.35): at 1.25 headroom, the ratio climbs past 2× as the effect rises toward 0.20, while nominal stays around 5 to 8% | Wrong for 1.25 headroom: the ratio fell from 1.8× to 1.3× as the effect rose, and nominal climbed to 37%. But 1.35 headroom worked: effect 0.15 gave nominal 3%, disturbed 10% (3.3×), 84% under the screens | Nominal disruption isn't steady at 0.5. It spikes to 1 or more right after each ordinary requalification, and those spikes are what drain the buffers. Headroom has to clear nominal's spikes, not its average. 1.25 couldn't, 1.35 can at a 0.15 effect |
| After setting headroom to 1.35, full suite: the ECO slip test reports `XPASS(strict)` because the disturbance now doubles slips (65% sure). The nominal slip test is a coin flip at the bottom of 3 to 8% (50%). The supplier capacity tests pass (80%). The starved cell stays a known failure (85%). Little's law and the lags pass | All five right. The ECO slip test reported `XPASS(strict)`, the nominal slip test passed at 3.1% over 1,000 stages, and everything else held | The threshold reasoning held up on seeds the grids never touched. The nominal slip rate only just cleared the 3% floor, as expected |
| No prediction written for the harness | 6 of 6 harness tests passed | `flag_threshold` handles ties at the cutoff score, so it never flags more than the ceiling allows |
| Dashboard tests: the 3 chart math tests pass (95% sure), since they follow straight from the formulas. Nominal false alarms on val stay at or under 10% for each chart (85% sure), with 50 stages adding binomial noise. The moving average misses most disturbed stages (70% sure), since it smooths over about 5 days and `eco_churn` is already a smooth trailing count. The cumulative sum misses most (50% sure): a sustained +2 standard deviation shift is what it's built for, but one ordinary engineering change keeps nominal's count up for 20 days, which raises its limit, and about a third of stages have a lead under 20 days, so the shift hasn't fully ramped | All 7 passed, so every call landed. On 100 val seeds (`python -m scripts.d4_diagnostics dashboard`): the moving average flags 5% of nominal and 19% of disturbed stages, and the cumulative sum flags 6% and 12%. Both miss most disturbed stages. Most flags come from `eco_churn`, then `receipt_lateness` | Right on the outcome, wrong on why. I expected the cumulative sum to be the one that catches more, but it caught less. One ordinary engineering change keeps the trailing count up for 20 days, so nominal's cumulative sums build up just like disturbed ones, and its limit ends up high. The moving average doesn't keep adding, so its limit stays lower |
| Lead time: all 6 new tests (3 for `lead_times`, 3 for `first_flag_day`) pass on the first run, and the full suite ends at 80 passed with 1 known failure. 85% sure | All 6 passed. The suite ended at 88 passed with 1 known failure, not 80 | Right on the tests and the known failure. The 80 was a miscount: the dashboard file alone added 7 tests this morning and I didn't count them. The tricky case was `argmax` returning 0 for windows that never fire, which the NaN test exists to catch |

### Learned
- Supplier headroom has to clear nominal's spikes, not its average. Reasoning about one requalification at a time, I predicted a 5% nominal slip rate and got 26%
- A trailing count changes which chart wins. One ordinary engineering change keeps `eco_churn` raised for 20 days, so a cumulative sum builds up on nominal runs too, and its limit ends up too high to catch the disturbance
- When two baselines are close, pick the stronger one. Picking the weaker one would make the transformer's win look bigger than it is
- 13 slips is not enough to judge anything. The dashboard's recall interval runs from 15% to 69%. The full val split has about 130 slips, which is what Gate 1 will use
- On this small sample the dashboard already catches about half the slips, with a median lead of 36 working days, so beating it on D6 isn't a given
- Once something is frozen, even a wording fix is an amendment, with the time and what I'd seen

### Ledger
- **Built by hand:** the predictions, the tuning decisions, picking the moving average, and the lead time definition
- **Delegated, can explain:** none
- **Delegated, not yet understood:** `evaluation/harness.py` (all five functions), `evaluation/dashboard.py`, `tests/test_harness.py`, `tests/test_dashboard.py`, the option 2 change, and `scripts/d4_diagnostics.py`. I started a walkthrough of `flag_threshold` but haven't answered its check questions yet
- **Moved:** the logistic baseline, to whenever there's room after D5

### Next
1. Finish the walkthroughs, starting with `flag_threshold` and `paired_recall_difference_ci`, then the dashboard, so the D4 code can move to "can explain"
2. D5 · Mon Dec 7: the transformer. A walking skeleton in the morning, the full model in the afternoon, and overfitting 32 samples before anything else
3. The data loader that disturbs half the seeds, decided from the seed itself
4. The logistic baseline, if D5 leaves room. Otherwise Gate 1 reports the dashboard alone, with the logistic baseline added later
5. Check the 16% nominal slip rate on seeds 7000 to 7049 with option 2 in place (`scripts.d3_diagnostics` shows it by seed set)

## D3 · Thu Dec 3, 2026 · Disturbances and splits

**Exit test (D3):** met. At 3× for 30 days, 84% of disturbed stages stay under every per system screen on val. `split_seeds` hands out seed ranges that never overlap, and it refuses the test split unless the D9 flag is set. Labels and the supplier capacity disturbance are built too, so all of D3's build list is done. It holds if:
- in at least 80% of disturbed stages, no single channel, `eco_churn` included, crosses its control limit before the prediction point
- the split seed ranges never overlap (asserted)
- the test loader refuses to run without the flag only the D9 script sets

### Built
- Stages: a serial number every 10 days, 40 units each, at most 1 unit a day, a plan set at release, and stages still open at the end kept
- Code review fixes to `simulate.py`: realistic `receipt_variance` and `receipt_lateness`, one random stream per family, and cycle time that rises with disruption
- `generator/dataset.py`: picks a run's stage, cuts its 60 by 6 window, plans both disturbances and fills in the labels
- Both disturbances: ECO churn (more engineering changes on family 0) and supplier capacity (family 0's supplier drops to 60%, test copies only)
- `generator/splits.py`: each split's seeds, with the test split locked behind the D9 flag
- `screen_limits()` in `evaluation/limits.py`: a per channel screen at 5% stage level false alarms
- Tests for stages, windows, both disturbances, splits and labels, each committed before its code
- `scripts/d3_diagnostics.py`: the disturbance size grid, which channels cross the screen, the supplier disturbance's effect, and the nominal slip rate by seed set
- End of day: 67 passed and 2 known failures

### Decided
- From the code review: `receipt_variance` comes from what actually arrived, each family gets its own random stream, and cycle time rises with disruption
- `n_suppliers` is gone, and the dwell lag field is now `expected_variance_to_dwell_lag`
- A stage is one serial number's 40 units, with a new one every 10 days, a plan set at release, and one stage per seed
- Each stage takes at most 1 unit a day, so it lasts at least 40 days
- The planning margin is 0, for a 3.8% nominal slip rate on 1,000 stages. The slip test gets its own 50 seeds because slips bunch up
- The logistic baseline stays, but it's first on the cut list
- A stage reads family 0 for receipts and churn, the mill for dwell and cycle time, and assembly for work in progress
- The variance → dwell lag is real at the mill, about 4 days, so it's no longer a known failure
- "Under the limit" means a per channel screen at 5% stage level false alarms, calibrated on its own 1,000 windows. Plain ±3 standard deviations would trip on about 62% of normal stages
- `receipt_lateness` was leaking the disruption, so it's now a 0.5 day jump with 1 day of noise
- The ECO churn disturbance stays at 3× for 30 days: 84% stay under every screen, but slips only go from 6% to 9%. Its slip test is a known failure until Friday
- The test split is locked behind `MRO_OPEN_TEST_SPLIT=1`, which only the D9 script sets
- Labels: `slip_size` is a lower bound for open stages, and `affected_cells` is by design for v1
- The supplier capacity disturbance follows the Dec 1 spec, with first guess numbers, since it's reported, not tuned
- Stage bookkeeping: a stage can't overshoot its 40 units, and open stages are kept

### Expected vs actual
Written before each run.

| Expected | Actual | Why |
| --- | --- | --- |
| After the code review fixes: the requalification → variance lag test still passes, even though the new channel rises over 10 days instead of jumping | Passed, but the peak moved from 5 to 7, right at the edge of ±2 | Right, and the blur I worried about showed up. A 10 day trailing spread rises gradually, so its peak lands a couple of days late |
| Little's law and the seed tests still pass | Passed. Worst Little's law error 0.3% | Right |
| 17 pass and the same 2 known failures still fail | 17 passed, 2 expected failures | Right. The variance → dwell peak is now 30, which is the edge of the search, so there's no real peak at all |
| New stage tests against the current generator, where a stage is still one unit planned at 12 days: all 4 new tests fail, and `test_output_schema` fails too since there's no `units` column yet | 3 of the 4 failed, and the schema test failed. `test_nominal_slip_rate` passed | Mostly right, and each failure was for the expected reason (12 day plans, no `units` column). The slip test passing was luck: the 12 day plan happens to give a slip rate between 3% and 8%, so that test alone can't tell a right design from a wrong one |
| After building 40 unit stages with the margin at 0: 3 of the 4 stage tests pass, and the slip rate test fails because the rate is too high, around 12%. Not very sure | 3 of 4 passed. The slip rate was 10.5%, over the 8% limit | Right. With no margin, the newest stages wait whenever supply comes up short, and those delays add up over 40 days |
| Slip rate test on its own 50 seeds (200 to 249), margin still 0: passes, with a slip rate around 4% | Passed at 4.2% over 1,000 stages. 21 passed, 2 expected failures | Right. The new seeds landed close to the 3.8% from the tuning seeds, so the margin of 0 holds up on runs it wasn't tuned on |
| No prediction written. After the stage bookkeeping fixes | 15 passed, 2 expected failures. Slip rate still 4.2%. The supply cut no longer lowers assembly's output at all (4.01 units a day in both runs) | Assembly now only builds what stages ask for, about 4 a day, and its buffers hold about 25 parts per family, so they soak up the cut's shortfall of about 8 parts. That makes the starved cell test's cut even weaker, which matters for D6 |
| Window tests, first run once `generator/dataset.py` exists: 3 of 4 pass. If one fails, it's `test_window_reads_the_right_family_and_cells`, since it's the strictest. 55% sure | All 4 passed | Better than predicted. The day range was the main risk, and building it as 60 days ending on the prediction day got it right the first time |
| No prediction written. After moving dwell to the mill, setting the expected lag to 4 and giving the lag test 50 fresh seeds | 27 passed, 1 expected failure. The variance → dwell lag test passed on seeds it had never seen | The coupling was there all along, just measured at the wrong cell. Only the starved cell test is still a known failure |
| ECO churn disturbance at 3× for 30 days, first run: 4 of 6 disturbance tests pass. The slip rate test fails (3 extra supplier disruptions get absorbed by buffers and planning, so stages don't slip 2× as often), and the under the limits test fails (a tripled `eco_churn` count crosses its screen). 55% sure | 5 of 6 passed. The slip rate test failed: disturbed stages slipped 14% of the time vs 8% nominal, short of 2×. The under the limits test passed | Half right. The disturbance does raise slips, just not enough, and it stays under every screen, so it's subtle rather than obvious. That leaves room to make it stronger, which the preregistration says gets tuned on val |
| After making `receipt_lateness` noisier with a smaller jump: lateness drops to the quiet level (about 1 to 2% crossing). 4× for 30 days still lands under 80% (about 75%), since `eco_churn` alone gives it away about 23% of the time. Slip rates don't change. Tests stay at 32 passed, test 5 failing, 1 expected failure | Lateness dropped to 3 to 4%, 4× stayed under at 70%, and the tests and slip rates were unchanged | Right on all three. `eco_churn` is now the only real giveaway, which is honest, since it's the root |
| Split tests, first run once `generator/splits.py` exists: 5 of 5 pass. If one fails, it's the sizes test, from an off by one on the range end. 75% sure | 5 of 5 passed | Right. The range end was built as `high + 1` from the start |
| Label tests, first run once `stage_labels` exists: 24 of 24 pass. 75% sure | 24 of 24 passed | Right. `slipped` is computed from `slip_size`, so the two can't disagree, even for a stage still open at the end |
| Supplier capacity disturbance tests, first run: 5 of 6 pass, and the slip rate test fails. 55% sure | 6 of 6 passed. Disturbed stages slipped 36% vs 16% nominal, with about 1.4 extra requalifications per seed | Wrong on the slip test. Losing 40% of capacity is a direct shortage that planning can't order around, so it slips stages far more than the ECO churn disturbance does. The 16% nominal on these 50 seeds is well above the 4 to 6% seen elsewhere, which is worth a look on Friday |

Every number in this table that pytest doesn't print comes from `python -m scripts.d3_diagnostics` (about 40 s).

### Learned
- The variance → dwell coupling is real, at the mill, about 4 days after receipts get lumpy. It looked missing all through D2 only because I was measuring dwell at assembly, three cells too late. Matching the original concept fixed the measurement
- A per value ±3 standard deviation limit is useless over a 60 day window: about 62% of normal stages would cross somewhere. A screen has to be judged by how often it alarms per stage
- In this generator, losing capacity is what slips stages. Lumpier deliveries alone mostly get absorbed. The supplier capacity disturbance slipped 36% of stages, the ECO churn disturbance only 9 to 14%
- A hard coded number can hide a leak. The 0.3 days of lateness noise lived inside `simulate.py`, not in the config, and it made `receipt_lateness` almost report the hidden disruption
- Numbers I quote should come from a script someone else can rerun, not a one off command

### Ledger
- **Built by hand:** every prediction in the table above, and the design decisions: what a stage is, which family and cells the channels come from, moving dwell to the mill, keeping the logistic baseline, and holding the disturbance at 3× for 30 days
- **Delegated, can explain:** `tests/test_dataset.py`, `tests/test_disturbance.py` and the new stage tests in `tests/test_generator.py` (delegated, then typed and walked through by me), `tests/test_splits.py`, `tests/test_labels.py` and `tests/test_supplier_disturbance.py` (same), `generator/dataset.py` including `stage_labels`, `generator/splits.py`, and both disturbances in `generator/config.py` and `generator/simulate.py`
- **Delegated, not yet understood:** `generator/simulate.py` as a whole, `evaluation/limits.py`'s `screen_limits()`, and both diagnostics scripts (`scripts/d2_diagnostics.py` and `scripts/d3_diagnostics.py`)
- **Moved:** the ECO churn disturbance's slip effect to Fri Dec 4 morning

### Next
1. Fri Dec 4 morning, before the preregistration freezes: make each requalification lower the supplier's output for a while, retune the margin, and pick the ECO churn disturbance's size from `scripts.d3_diagnostics`
2. Check why the nominal slip rate came out at 16% on seeds 7000 to 7049, against 4 to 6% elsewhere
3. Fill in the preregistration's magnitudes and slip rate, then freeze it at 5:00
4. Fri Dec 4: baselines and the evaluation harness
5. Sat Dec 5 review: the systems notes for Dynamics 365, Opcenter and Teamcenter, and walking through `simulate.py`, `screen_limits()` and the diagnostics scripts

## D2 · Wed Dec 2, 2026 · Nominal generator

**Exit test (D2):** partly met, and closed on Thu Dec 3. 10 of 12 generator tests pass: Little's law (worst cell 0.8% on the first run), seeded reproduction, and two of the three lags. The other two are marked as known failures with the reason written into the test. The variance → dwell lag isn't produced reliably by this generator yet, and a starved cell's cost doesn't clear its line before its flow moves. I stopped fixing them on purpose instead of tuning the generator until they passed. The exit test holds if:
- lagged cross correlation shows the designed couplings at the designed lags
- Little's law holds on nominal runs within 10%
- a starved cell's cost rises while its own flow channels stay inside their limits
- seeded runs reproduce exactly

### Built
- `generator/config.py`: `GeneratorConfig`, which holds the line size, run length, designed lags, and the flow, cost and supplier settings, plus `SupplyCut` for the starvation test
- `generator/simulate.py`: the nominal generator. It steps through one working day at a time with four seeded random streams and returns four tables
- `evaluation/limits.py`: `control_limits()`, which gives the mean ± 3 sample standard deviations for each column. Thursday's and Friday's code will reuse it
- `tests/test_generator.py`: 12 exit tests. I wrote and committed them before the generator existed
- Added `min_day_share = 0.5` to the contracts and tightened the cost effect wording in the preregistration to match
- Pinned pandas 3.1.2 in `requirements.txt`

### Decided
- The generator moves one working day at a time and tracks every part. Each day runs in the same order: receive, process, move, measure. I ruled out a discrete event simulation and a fluid model
- One line with 4 cells in a row (receiving, machining, heat treat, assembly), 3 part families and 3 suppliers, one supplier per family
- Designed lags are 5 working days each: ECO → requalification, requalification → receipt variance, and receipt variance → assembly dwell. Each gets ±1 day of jitter, and the test allows ±2
- A run returns four pandas tables: `family_daily`, `cell_daily`, `events` and `stages`
- A run is 260 working days after a 40 day warmup. On D3, any stage whose window overlaps the warmup gets dropped
- The statistical tests pool 10 fixed seeds
- Control limits are the mean ± 3 standard deviations, all from one shared `control_limits()`, checked over an event window instead of the whole run
- For the starvation test, one family's receipts get cut 30% for 20 days, on and off, and assembly is the cell that starves
- The exit tests live in `tests/test_generator.py` and came before the generator
- A cost effect means daily cost above 2 standard deviations on at least half the days in the window. The preregistration now says exactly that
- The cut is on and off through an `active_share` field drawn from the seed. The test uses 0.75, which keeps it above `min_day_share`, and its window starts 5 days late to give the shortage time to reach assembly
- Each part of the generator has its own random stream, so the flow check doesn't need a made up margin
- Little's law counting: work in progress is measured at the end of the day, and time in cell is completion day minus arrival day
- Dec 3 fixes to the cost and supply model: expedite freight only counts units blocked by a missing part, suppliers have a capacity that the supply cut lowers so planning can't order around it, idle time is charged at the crew's real cost per slot, and assembly's crew output is steadier
- Setting the variance → dwell lag to the measured value was wrong, since the measurement kept moving. It's back to the designed 5
- The two remaining failures are marked `xfail(strict=True)` with the finding as the reason, and I stopped there instead of tuning the generator to pass

### Expected vs actual
I wrote these before the first run.

| Expected | Actual | Why |
| --- | --- | --- |
| 8 of 12 generator tests pass. The plumbing tests pass, but one Little's law cell and two of the emergent tests miss | 10 of 12. `test_variance_to_dwell_lag` and `test_starved_cell_cost_rises_inside_limits` failed | Off by 2. All 4 Little's law cells passed, and the two misses were the two emergent tests I expected |
| Little's law error under 5% in the worst cell, as long as the counting rule holds | Worst was assembly at 0.8%. Cells 0, 1 and 2 were 0.4%, 0.4% and 0.0% | Right. The end of day work in progress rule and completion minus arrival line up by design, so the only error left comes from the start and end of the run |
| Lags of 5 (±1) for ECO → requalification and requalification → variance, and 7 to 9 for variance → assembly dwell, since parts wait at machining on the way to assembly | 6, 5 and 9 | Right on all three. The two scheduled lags landed within a day. The flow lag landed at 9, which is past the test's ±2, so my designed 5 doesn't match the line I actually built |
| The starved cell test fails on cost. Losing about 8% of parts isn't enough to push cost 2 standard deviations above normal on most days | Failed on cost: only 9% of window days were above 2 standard deviations, and it needed 50%. Flow passed | Right. The shortage is small compared to how much assembly's cost already swings day to day |
| The whole test file (23 `simulate` calls) takes about 2.5 s: 1.5 s of startup, about 0.5 s of generator, and some extra for building DataFrames | 2.32 s | Right, within 0.2 s |
| Rerun after the two fixes: `test_variance_to_dwell_lag` passes with the lag set to the measured 9 | Passed. 11 of 12 generator tests pass | Right |
| Rerun after the two fixes: the starved cell test passes, with cost above 2 standard deviations on at least half the window days and flow still inside its limits | Failed on cost again: 7.5% of window days, down from 9%. Flow still passed | Wrong. The supplier's material planning orders more when a family falls behind, which made up for the cut. Assembly built 4.49 units a day starved vs 4.50 nominal, so it never actually ran short |
| After giving suppliers a capacity: the shortage reaches assembly (3.6 to 4.0 units a day vs 4.5 nominal), but the starved cell test still fails on cost, with 20 to 30% of window days above 2 standard deviations, because each missing unit only adds about 550 to a daily cost of about 2,500. Flow still passes, and the other 11 tests still pass. 50% sure | Half right. The shortage reached assembly (4.08 units a day vs 4.43 nominal, expedite 424 vs 280), but cost cleared 2 standard deviations on only 6.5% of days. And the variance → dwell lag broke, jumping from 9 to 21, so 10 of 12 pass | The capacity cap binds in nominal runs too, not just during the cut. With only 15% headroom, planning hits it whenever it's 6 parts behind. That made nominal cost noisier (the 2 standard deviation line rose from 3,884 to 4,473) and slowed the flow through the line, which moved the lag |
| No prediction written for this run. After charging idle time at the crew's cost and steadying assembly's crew | Cost cleared its line on 11.5% of days. The lag peak moved to 18, while the real transit through cells 0 to 2 is 3.2 days | Normal runs already have real shortages from ordinary engineering changes, and in this generator cost doesn't react more than flow. Scratch experiments with other expedite rules (13 to 20%) and a half capacity cut (31%, but flow crossed its limit) said the same thing |

To reproduce these numbers (pytest only prints them when a test fails), run `python -m scripts.d2_diagnostics` from the repo root.

### Learned
- I broke `test_control_limits` on purpose by switching to `ddof=0`, watched it fail (1.990 instead of 2.000), and switched it back. If I've never seen a test fail, I don't actually know it's testing anything
- Lags I schedule land where I put them. Lags that come out of the flow don't. Both scheduled lags hit, and the flow lag came in 4 days late
- Little's law comes out almost exact as long as work in progress and time in cell are counted the same way. The counting rule mattered more than the simulation itself
- Giving each part of the generator its own random stream means the starved and nominal runs only differ where the cut actually hits, so the comparison is fair without a made up margin
- Measuring before fixing paid off. The diagnostics script showed planning was quietly making up for the cut, which I wouldn't have guessed from the test output
- A number that moves every time I change something unrelated isn't a property of the system. The lag went 9, 21, 18 while the real transit stayed around 3 days
- There's a point where fixing a test turns into building the answer into the generator. Writing down when to stop, before the last try, made it easy to actually stop

### Ledger
- **Built by hand:** the predictions and the generator design decisions
- **Delegated, can explain:** `tests/test_generator.py`, `evaluation/limits.py` and `generator/config.py`, which I went through line by line
- **Delegated, not yet understood:** `generator/simulate.py` and `scripts/d2_diagnostics.py`. They've been explained to me, but I haven't walked through them on my own yet
- **Moved:** deciding what a stage is, from D2 to D3

### Next
1. Decide what a stage is: long stages, a planned end that comes from a plan plus a margin, and a target slip rate for nominal runs. This has to happen before the ECO churn disturbance and the labels
2. Decide on the logistic baseline. D2 ran past 5:30, which was the Dec 1 trigger for cutting it
3. Revisit the starved cell test on D6 with cost alignment, and the variance → dwell lag once the ECO churn disturbance gives a stronger signal
4. Fri Dec 4: make `control_limits()` support whatever rule the dashboard ends up using (±3 standard deviations, an exponentially weighted moving average, or a cumulative sum), so the sub threshold test and the dashboard always agree

## D1 · Tue Dec 1, 2026 · Contracts and repo skeleton

**Exit test (D1):** met. The contract tests pass locally and on GitHub Actions (`60d8c26`, green in 41 s). A dummy batch has shape (batch, 60, 6), an `Advisory` survives a round trip through JSON, and `architecture.md` lists every frozen contract.

### Built
- The repo skeleton: `generator/`, `model/`, `evaluation/`, `gate/`, `ui/`, `tests/`, `runs/` and `contracts/`
- A Python 3.13 venv with dependencies pinned in `requirements.txt` (torch 2.15.0, captum 0.9.0, numpy 2.5.5, pytest 9.2.0), and pytest set up in `pyproject.toml`
- `contracts/contracts.toml`: every frozen contract in one config file, read through `contracts/config.py`
- `contracts/advisory.py`: the `Advisory` output record, which converts to and from JSON
- `evaluation/runs.py`: `save_run` writes one folder per run with the contracts, seed and metrics
- `tests/test_contracts.py`: 7 tests. Besides the D1 exit test, they check that gate events, cost and labels never reach the model, that every channel maps to a system, and that the split seed ranges never overlap
- `.github/workflows/ci.yml`: runs pytest on every push and pull request, using the CPU only build of torch
- `docs/architecture.md`: the contracts table and the dated decision log
- README: the repo layout, a summary of the frozen contracts, setup steps, and a one line status
- `docs/data-dictionary.md`: every signal by system, with its unit, how often it updates, its role and its definition, plus the labels
- `docs/preregistration.md`: how results will be judged, written before any data or model exists. It freezes Fri Dec 4
- Type hints on every function, with side comments moved into docstrings

### Decided
- There's no generator code yet. The original concept's scenario was scripted by hand, so D2 builds the generator from scratch. The logistic baseline only gets cut if D2 runs past 5:30
- The interface is a prototype with scripted values. It moves into `ui/`, and D9 swaps the scripted values for real advisories
- `eco_churn` is a count over the trailing 20 working days, not a daily count
- Val, calibrate and test get 2,000 stages each, and train gets 10,000
- Labels, the calibration method and both attribution methods go in the config, so a test can make sure labels stay out of the model
- I renamed "Option B" everywhere to what it actually does: ECO churn feeds the model, and requalifications only feed the gate
- I renamed "Disturbance A/B" to the ECO churn disturbance (used for training) and the supplier capacity disturbance (held out)
- Held out disturbance: one D365 supplier slowly loses capacity, with no ECO churn and fewer requalifications
- "Beats the dashboard" means the 95% paired bootstrap confidence interval of the recall difference sits above 0, with the transformer running without the gate
- Seeds 0, 1 and 2 are fixed before training, and every claim has to hold on all 3
- The claim is judged on the ECO churn disturbance. The held out one gets reported but doesn't have to pass
- Calibration has to get expected calibration error down to 0.05 or less on test
- Added an `affected_cells` label, so the inferred affected zone and cost alignment can be checked against the truth

### Expected vs actual
I filled these in after the runs, not before.

| Expected | Actual | Why |
| --- | --- | --- |
| The first `pytest` run passes everything | 7 passed | Right. I wrote the contracts and the tests together, from the same table |
| The first GitHub Actions run passes | Passed in 41 s | Right. It installs the same pinned versions, with the CPU only build of torch |

### Learned
- Naming a decision by what it does matters. "Option B" and "Disturbance A/B" only made sense if you were in the planning conversation
- Writing the preregistration exposed decisions the plan had left open: how the seeds combine, whether the gate counts in the comparison, and whether the held out disturbance has to pass
- An open editor tab can quietly overwrite uncommitted files. Staging early keeps a copy that git can restore

### Ledger
- **Built by hand:** none
- **Delegated, can explain:** `contracts/config.py`, `contracts/advisory.py` and `contracts/contracts.toml`, which I went through line by line
- **Delegated, not yet understood:** `evaluation/runs.py`, `tests/test_contracts.py` and `.github/workflows/ci.yml`. I haven't walked through these yet
- **Moved:** none

### Next
1. Walk through `evaluation/runs.py`, `tests/test_contracts.py` and `ci.yml` so they move to "can explain"
2. D2: the nominal generator, with couplings, cost per cell, and Little's law within 10%
3. Move the interface prototype into `ui/` before D9

## D0 · Mon Nov 30, 2026 · Planning day

**Exit test (D0):** every decision Tuesday depends on is written down. Partly met. The training objective, which system feeds the model versus the gate, and the contract values are all decided. The preregistration, the data dictionary and the generator gap list carried over to Dec 1.

### Built
- `README.md`: the thesis, an honest status line, the approach split by kind of work, the floor commitments, the planned layout and the two week roadmap
- `docs/two-week-plan.md`: the day by day plan, the frozen contracts, and a map from every design rationale and original concept requirement to a day and a test

### Decided
- Training objective: binary classification per stage. At 21 working days before planned completion, predict whether the stage finishes more than 5 working days late
- ECO churn feeds the model, and requalifications only feed the gate. The model reads Teamcenter ECO churn as a sixth daily channel. Only the gate reads Epsilon3 requalifications
- Pretraining is on hold. The Dec 10 label count test decides
- Cost alignment is in v1 as a deterministic step. It's never a model input
- GradientShap goes beside integrated gradients, as a delegated Captum comparison
- The supplier capacity disturbance's root goes in a system the model reads, and it gets reported with and without the gate

### Expected vs actual
No runs yet.

### Learned
- Mapping every design rationale and original concept requirement to a day and a test turned up gaps the plan had missed: cost alignment, the advisory's interface fields, and the attribution chain over time
- A design decision can change what the public pages claim. Sending requalifications only to the gate means Epsilon3 shows up as gate evidence, not as an attribution weight

### Ledger
- **Built by hand:** none
- **Delegated, can explain:** the README and two week plan, which were delegated drafts I reviewed line by line
- **Delegated, not yet understood:** none
- **Moved:** none

### Next
1. Carried over: the generator gap list, the `docs/preregistration.md` draft and the data dictionary
2. D1: frozen contracts, `Advisory`, run records, `docs/architecture.md`, contract tests and GitHub Actions
