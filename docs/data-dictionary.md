# Data Dictionary

Every signal the generator emits, which system it comes from, and who is allowed to read it. Contract names match [`contracts/contracts.toml`](../contracts/contracts.toml). Aggregation details marked *proposed* are confirmed on D2, when the generator is built, and any change is logged in [architecture.md](architecture.md).

## Roles

| Role | Read by | Never read by |
| --- | --- | --- |
| **Model input** | the transformer and the baselines | — |
| **Gate only** | the corroboration gate | the model |
| **Cost only** | cost alignment | the model |
| **Label** | the eval harness | the model, the gate, cost alignment |

## The unit of prediction

One build stage of one serial number (`sn_x_stage`). Each stage has:

| Field | Meaning |
| --- | --- |
| `stage_id` | Serial number and stage, e.g. `SN-9/stage-3` |
| Planned completion | The working day the stage is due, from the plan of record |
| Part families | The part families the stage consumes. ECO churn, receipts and requalifications are matched to the stage through these |
| Routing cells | The work cells the stage passes through. Opcenter signals and cost are matched through these |

All model inputs are daily, over the 60 working days ending at the prediction point (21 working days before planned completion).

## Dynamics 365 (ERP/MRP)

**The record of:** planned supply. What was ordered, when it was promised, and when it actually arrived.
**Key objects:** purchase orders, planned orders, receipts, vendor lead times.

| Signal | Contract name | Unit | Cadence | Role | Definition |
| --- | --- | --- | --- | --- | --- |
| Receipt lateness | `receipt_lateness` | working days | daily | Model input | Mean of (actual receipt date − promised date) over receipts on the stage's part families that day; carried forward on days with no receipt (*proposed*) |
| Receipt variance | `receipt_variance` | working days | daily | Model input | Standard deviation of receipt lateness over the trailing 20 working days (*proposed*) |
| Expedite freight | `expedite_freight` | cost | daily, per cell | Cost only | Premium freight paid to rush late parts, charged to the cell that consumes them |

## Opcenter (MES)

**The record of:** execution. What physically happened on the floor, operation by operation.
**Key objects:** work orders, routings, operations, work cells.

| Signal | Contract name | Unit | Cadence | Role | Definition |
| --- | --- | --- | --- | --- | --- |
| Dwell | `dwell` | working days | daily | Model input | Mean time units wait in queue before an operation, across the stage's routing cells |
| Cycle time | `cycle_time` | hours | daily | Model input | Mean processing time per operation, across the stage's routing cells |
| Work in process | `wip` | units | daily | Model input | Units started but not finished at the stage's routing cells |
| Labor | `labor` | cost | daily, per cell | Cost only | Labor hours booked to the cell in Opcenter, costed at a standard rate (in a real plant, Dynamics 365's costing does this conversion) |
| Idle time | `idle_time` | cost | daily, per cell | Cost only | Cost of staffed time with no work to run, mostly from starvation |

## Teamcenter (PLM)

**The record of:** the design. What the part is supposed to be, and every change to it.
**Key objects:** items, BOM revisions, engineering change requests (ECRs) and orders (ECOs), effectivity.

| Signal | Contract name | Unit | Cadence | Role | Definition |
| --- | --- | --- | --- | --- | --- |
| ECO churn | `eco_churn` | count | daily | Model input | ECO releases on the stage's part families over the trailing 20 working days (`eco_churn_trailing_days`) |

## Epsilon3 (procedures)

**The record of:** procedure execution. Which procedures ran, what failed, and what had to be requalified.
**Key objects:** procedures, procedure runs, nonconformances, requalifications.

| Signal | Contract name | Unit | Cadence | Role | Definition |
| --- | --- | --- | --- | --- | --- |
| Requalification | `requalification` | event | when it happens | Gate only | A supplier or process requalification, with its part family and timestamp. The gate passes a flag only if one falls in the window on the stage's part families |

## Labels

Produced by the generator from what actually happened. Eval only: they never reach the model.

| Label | Contract name | Unit | Definition |
| --- | --- | --- | --- |
| Slipped | `slipped` | true / false | Actual completion more than 5 working days after planned (`slip_threshold_days`) |
| Slip size | `slip_size` | working days | Actual completion − planned completion |
| Root | `root` | system, plus part family or cell | Where the disturbance was injected: the system, plus the part family or cell it hit. None for nominal stages |
| Onset | `onset` | working day | The day the disturbance started |
| Affected cells | `affected_cells` | list of cells | The routing cells where the disturbance's downstream effect appeared (starvation, dwell, cost). Ground truth for `Advisory.zone_inferred_affected` and for cost alignment |

## How the generator models each system

Filled in on D2, one line per system: the process it simulates and the couplings it feeds (ECO → revision → requalification lag → receipt variance → starvation and dwell downstream → cost at starved cells).

## Where the generator is unrealistic

Filled in on D2 and D7, one line per system. These feed `docs/systems/realism-gaps.md`.
