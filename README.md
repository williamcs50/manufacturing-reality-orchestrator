# Manufacturing Reality Orchestrator

An advisory system that reads four manufacturing planning systems together, Teamcenter (PLM), Dynamics 365 (ERP/MRP), Opcenter (MES) and Epsilon3 (procedures), to flag build stages that are developing the cross-system pattern of stages that later slipped, before any single system crosses a limit.

> **Status (Nov 30, 2026): design stage.** The design rationale and two-week build plan are written. No model has been trained and there are no results yet. Everything below marked *planned* is not built. This README is updated as each piece lands.

## The problem

Material planning software assumes production that repeats: a stable bill of materials, known lead times, and enough volume for variance to average out. A low-volume rocket line breaks all three. The plan degrades continuously while still looking precise.

The evidence of a coming slip is spread across systems that don't talk to each other, and each piece is unremarkable on its own:

- supplier receipts scattering a little (Dynamics 365)
- cycle time creeping a few percent (Opcenter)
- elevated engineering change churn (Teamcenter)
- a requalification (Epsilon3)

The signal is the conjunction, in order, with meaningful spacing in time. A per-system dashboard can't see it because nothing crosses a threshold.

## The approach (planned)

| Piece | Kind of work | What it does |
| --- | --- | --- |
| Transformer | Learned | Reads each stage's history as one multivariate sequence (Dynamics 365 receipts, Opcenter flow, Teamcenter ECO churn) and predicts whether the stage will slip |
| Temperature scaling | Learned (post-hoc) | Makes the stated confidence mean something: of stages flagged at 64%, about 64% should slip |
| Integrated gradients and GradientShap | Computed from the trained model | Show which inputs the prediction leaned on. This is importance, not cause |
| Corroboration gate | Deterministic | Passes a flag only if an Epsilon3 requalification, which the model never sees, falls in the same window |
| Cost alignment | Deterministic | Lines a predicted slip up with cost rising at a cell whose own flow looks healthy |
| Advisory queue and interface | Deterministic | A ranked list of hypotheses, mapped onto a 3D model of the floor |

The system advises; it does not act. The existing planning stack keeps all authority over the schedule.

## What has to be proven first

Hit rate at a **pre-registered false-alarm ceiling**, on a **test split touched once**, against a **per-system dashboard baseline** on the same data. If the system can't beat the screens it claims to beat, nothing else about it matters.

All data is synthetic: a process model of the four systems with one disturbance injected at the root, where the downstream effects come from the model's own couplings. A second, structurally different disturbance is held out to test whether the detector learned the world or a quirk of the generator.

## Floor commitments

1. Catch cross-system, sub-threshold disturbances that per-system dashboards miss on the same data.
2. Train, validation, calibration and test data are generated separately and kept disjoint; test is touched once; labels never reach the model.
3. Attribution shows importance, not cause, and the output says so.
4. The system advises; it does not act.
5. The advisory is legible and honest; it never reads as a stronger claim than it is.

## Setup

Requires Python 3.13.

```bash
git clone https://github.com/williamcs50/manufacturing-reality-orchestrator.git
cd manufacturing-reality-orchestrator
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
pytest -q
```

## Repository layout

```
docs/
  design-rationale.md    what was decided, what was rejected, and why
  two-week-plan.md       the two-week build plan, frozen contracts and requirement map
```

Planned (Dec 1): `generator/`, `model/`, `gate/`, `evaluation/`, `ui/`, `tests/`, `runs/`.

## Roadmap: two-week build (Nov 30 to Dec 12, 2026)

- [ ] Frozen contracts, repo skeleton, CI
- [ ] Four-system generator with disjoint splits and a sealed second disturbance
- [ ] Per-system dashboard baseline and evaluation harness
- [ ] Transformer, calibration, corroboration gate, cost alignment
- [ ] Attribution checked against the generator's ground truth
- [ ] Ablations, the single test run, and real outputs in the interface

## Links

- [Design rationale](docs/design-rationale.md)
- [Two-week build plan](docs/two-week-plan.md)
- [Case study](https://williamopyrchal.com/mro_case_study_page)
- [Manufacturing Systems walkthrough](https://williamopyrchal.com/manufacturing_systems_walkthrough), the domain background this project builds on
