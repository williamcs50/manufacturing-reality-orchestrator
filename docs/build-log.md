# Build Log

One entry per session, newest first. Full decision entries live in [architecture.md](architecture.md).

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
- Disturbance B's root goes in a system the model reads, and B is reported with and without the gate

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
1. Carried over: the generator gap list, the `PREREGISTRATION.md` draft, the data dictionary
2. D1: frozen contracts, `Advisory`, run records, `docs/architecture.md`, contract tests, CI
