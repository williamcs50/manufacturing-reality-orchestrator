# Build Log

One entry per session, newest first. Full decision entries live in [architecture.md](architecture.md).

## D2 · Wed Dec 2, 2026 · Nominal generator

**Exit test (D2):** not yet run. It holds if:
- lagged cross-correlation shows the designed couplings at the designed lags
- Little's law holds on nominal runs within 10%
- a starved cell's cost rises while its own flow channels stay inside their limits
- seeded runs reproduce exactly

### Built
-

### Decided
- The generator steps one working day at a time and tracks each unit, in a fixed daily order: receive, process, move, measure. Discrete-event and fluid models rejected
- One line: 4 cells in series (receiving, machining, heat treat, assembly), 3 part families, 3 suppliers, one supplier per family
- Designed lags: ECO → requalification 5, requalification → receipt variance 5, receipt variance → assembly dwell 5 working days, each ±1 day of jitter; the test allows ±2
- A run is four pandas tables: `family_daily`, `cell_daily`, `events`, `stages`
- A run is 260 working days after a 40-day warm-up; stages whose window overlaps the warm-up are dropped on D3
- Statistical exit tests pool 10 fixed seeds
- Control limits: mean ± 3 SD from one shared `control_limits()`, checked over an event window, reused on D3 and D4
- Starvation fixture: one family's receipts cut 30%, intermittently, for 20 days; assembly is the starved cell
- Exit tests written before the generator, in `tests/test_generator.py`
- Cost effect: daily cost above 2 SD on at least half the window days; the pre-registration now says so exactly
- The supply cut is intermittent through an `active_share` field, drawn from the seed; the fixture uses 0.75, above `min_day_share`, and the test window is shifted by the 5-day transit lag
- Each part of the generator gets its own random stream, so the flow check needs no invented margin
- Little's law counting: WIP at end of day, time in cell = completion day − arrival day

### Expected vs actual
Written before each run.

| Expected | Actual | Why |
| --- | --- | --- |
| First full run: 8 of 12 generator tests pass. Plumbing passes, but one Little's law cell and two of the emergent tests miss | | |
| Little's law, worst cell: error under 5%, if the counting convention holds | | |
| Peak lags: ECO → requalification 5 (±1), requalification → variance 5 (±1), variance → assembly dwell 7 to 9, because parts queue at machining (the bottleneck) on the way to assembly, stretching transit past the designed 5 days | | |
| Starved cell: fails on the first try, on the cost half. A shortage of about 8% of parts doesn't push cost 2 SD above normal on most days | | |
| Whole test file (23 `simulate` calls) runs in about 2.5 s: 1.5 s of startup plus about 0.5 s of generator, rounded up for DataFrame construction and other overhead | | |

### Learned
-

### Ledger
- **Built by hand:**
- **Delegated, can explain:**
- **Delegated, not yet understood:**
- **Moved:**

### Next
1. Finish the generator until the D2 exit tests pass, then fill in Actual
2. Decide what a stage is (long stages, planned end from a plan plus a margin, a target nominal slip rate), before the ECO-churn disturbance and labels
2. Fri Dec 4: make `control_limits()` support whichever rule the dashboard uses (±3 SD, EWMA or CUSUM), so Thursday's sub-threshold test and Friday's dashboard always agree

## D1 · Tue Dec 1, 2026 · Contracts and repo skeleton

**Exit test (D1):** met. Contract tests pass locally and in CI (`60d8c26`, GitHub Actions green in 41 s): a dummy batch has shape (B, 60, 6), an `Advisory` round-trips through JSON, and `architecture.md` lists every frozen contract.

### Built
- Repo skeleton: `generator/`, `model/`, `evaluation/`, `gate/`, `ui/`, `tests/`, `runs/`, `contracts/`
- Python 3.13 venv, dependencies pinned in `requirements.txt` (torch 2.15.0, captum 0.9.0, numpy 2.5.5, pytest 9.2.0), pytest configured in `pyproject.toml`
- `contracts/contracts.toml`: every frozen contract in one config, read through `contracts/config.py`
- `contracts/advisory.py`: the `Advisory` output record, with JSON in and out
- `evaluation/runs.py`: `save_run` writes one folder per run with the contracts, seed and metrics
- `tests/test_contracts.py`: 7 tests, the D1 exit test plus checks that gate events, cost and labels never reach the model, every channel maps to a system, and the split seed ranges never overlap
- `.github/workflows/ci.yml`: runs pytest on every push and pull request, with CPU-only torch
- `docs/architecture.md`: the contracts table and the dated decision log
- README: repository layout, a frozen-contracts summary, step-by-step setup, a one-line status
- `docs/data-dictionary.md`: every signal by system, with unit, cadence, role and definition, plus the eval-only labels
- `docs/preregistration.md`: how results will be judged, drafted before any data or model exists; freezes Fri Dec 4
- Type hints on every function, and side comments moved into docstrings

### Decided
- No generator code exists. The case study's scenario is hand-scripted, so D2 builds the generator from scratch. The logistic baseline is cut only if D2 runs past 5:30
- The interface exists as a prototype with scripted values. It moves into `ui/`, and D9 replaces the scripted values with real advisories
- `eco_churn` is a trailing 20-working-day count, not a daily count
- Val, calibrate and test get 2,000 stages each; train gets 10,000
- Labels, the calibration method and both attribution methods are recorded in the config, so a test can keep labels out of the model
- "Option B" renamed everywhere to what it does: ECO churn feeds the model, requalifications feed only the gate
- "Disturbance A/B" renamed to the ECO-churn disturbance (training) and the supplier-capacity disturbance (held out)
- Held-out disturbance: one D365 supplier gradually loses capacity, with no ECO churn and requalifications at a lower rate
- "Beats the dashboard" means the 95% paired bootstrap CI of the recall difference lies above 0, transformer ungated
- Seeds 0, 1 and 2 are fixed before training, and every claim must hold on all 3
- The claim is judged on the ECO-churn disturbance; the held-out one is reported, not required to pass
- Calibration must reach ECE at most 0.05 on test
- New `affected_cells` label, so the inferred affected zone and cost alignment can be checked against ground truth

### Expected vs actual
Recorded after the runs, not before.

| Expected | Actual | Why |
| --- | --- | --- |
| First `pytest` run: all tests pass | 7 passed | Right. The contracts and the tests were written together, from the same table |
| First CI run: passes | Passed in 41 s | Right. CI installs the same pinned versions, with CPU-only torch |

### Learned
- Naming a decision by what it does matters. "Option B" and "Disturbance A/B" only made sense to someone in the planning conversation
- Writing the pre-registration surfaced decisions the plan had left open: how seeds combine, whether the gate is part of the comparison, and whether the held-out disturbance must pass
- Uncommitted files can be silently overwritten by an open editor tab. Staging early keeps a copy git can restore

### Ledger
- **Built by hand:** none
- **Delegated, can explain:** `contracts/config.py`, `contracts/advisory.py`, `contracts/contracts.toml`, each walked through line by line
- **Delegated, not yet understood:** `evaluation/runs.py`, `tests/test_contracts.py`, `.github/workflows/ci.yml` (not walked through yet)
- **Moved:** none

### Next
1. Walk through `evaluation/runs.py`, `tests/test_contracts.py` and `ci.yml`, so they move to "can explain"
2. D2: the nominal generator. Couplings, cost per cell, and Little's law within 10%
3. Move the interface prototype into `ui/` (before D9)

## D0 · Mon Nov 30, 2026 · Planning day

**Exit test (D0):** every decision Tuesday depends on is written down. Partly met: the training objective, which system feeds the model versus the gate, and the contract values are decided. The pre-registration, data dictionary and generator gap list carried over to Dec 1.

### Built
- `README.md`: thesis, an honest status line, the approach split by kind of work, floor commitments, the planned layout and the two-week roadmap
- `docs/two-week-plan.md`: the day-by-day plan, frozen contracts, and a map from every design-rationale and case-study requirement to a day and a test

### Decided
- Training objective: binary classification per stage. At 21 working days before planned completion, predict whether the stage finishes more than 5 working days late
- ECO churn feeds the model; requalifications feed only the gate. The model reads Teamcenter ECO churn as a sixth daily channel. Only the gate reads Epsilon3 requalifications
- Pretraining deferred. The Dec 10 label-count test decides
- Cost alignment added to v1 as a deterministic step, never a model input
- GradientShap added beside integrated gradients, as a delegated Captum comparison
- The supplier-capacity disturbance's root goes in a system the model reads, and it is reported with and without the gate

### Expected vs actual
No runs.

### Learned
- Mapping every design-rationale and case-study requirement to a day and a test found gaps the plan had missed: cost alignment, the advisory's interface fields and the attribution chain over time
- A design decision can change what the public pages claim. Sending requalifications only to the gate means Epsilon3 shows gate evidence, not an attribution weight

### Ledger
- **Built by hand:** none
- **Delegated, can explain:** the README and two-week plan, drafted with AI and reviewed line by line
- **Delegated, not yet understood:** none
- **Moved:** none

### Next
1. Carried over: the generator gap list, the `docs/preregistration.md` draft, the data dictionary
2. D1: frozen contracts, `Advisory`, run records, `docs/architecture.md`, contract tests, CI
