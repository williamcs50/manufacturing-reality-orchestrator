# Data Dictionary

Every signal the generator produces, which system it comes from, and who's allowed to read it. The contract names match [`contracts/contracts.toml`](../contracts/contracts.toml). Each signal has two definitions: what the real system records, and what the generator actually computes today. Where those differ, the gap is listed at the end. Any change gets logged in [architecture.md](architecture.md).

## Roles

| Role | Read by | Never read by |
| --- | --- | --- |
| **Model input** | the transformer and the baselines | nobody is blocked |
| **Gate only** | the corroboration gate | the model |
| **Cost only** | cost alignment | the model |
| **Label** | the evaluation harness | the model, the gate, cost alignment |

## The unit of prediction

One build stage of one serial number (`sn_x_stage`). Each stage has:

| Field | Meaning |
| --- | --- |
| `stage_id` | The serial number and stage, for example `SN-9/stage-3` |
| Planned completion | The working day the stage is due, from the plan |
| Part families | The part families the stage uses. Engineering change churn, receipts and requalifications get matched to the stage through these |
| Routing cells | The work cells the stage goes through. Opcenter signals and cost get matched through these |

All model inputs are daily, over the 60 working days that end at the prediction point (21 working days before planned completion).

**Which family and cell each channel comes from:** family 0 is every stage's critical, long lead family. `receipt_lateness`, `receipt_variance` and `eco_churn` are read from family 0, `dwell` and `cycle_time` from machining (the mill), and `wip` from assembly.

**In the generator:** a new serial number is released every 10 working days and needs 40 units from assembly. Each serial number's build station installs at most 1 unit a day, oldest stage first, so a stage takes at least 40 days and slips when assembly can't keep every open stage supplied. The planned end is set at release: 40 days plus a planning margin.

## Dynamics 365 (enterprise resource and material planning)

**What it records:** planned supply. What was ordered, when it was promised, and when it actually showed up.
**Main objects:** purchase orders, planned orders, receipts, supplier lead times.

| Signal | Contract name | Unit | How often | Role | In a real system | In the generator |
| --- | --- | --- | --- | --- | --- | --- |
| Receipt lateness | `receipt_lateness` | working days | daily, per part family | Model input | Average of actual receipt date minus promised date, over that day's receipts on the stage's part families | A normal draw around a base lateness, pushed up when the supplier is disrupted after a requalification |
| Receipt variance | `receipt_variance` | spread | daily, per part family | Model input | Standard deviation of receipt lateness over the last 20 working days | The spread of log(received ÷ planned) over the last 10 working days, computed from what actually arrived. It rises after a requalification makes the supplier's deliveries lumpier |
| Expedite freight | `expedite_freight` | cost | daily, per cell | Cost only | Extra freight paid to rush late parts, charged to the cell that uses them | Charged at assembly only, for each unit a missing part blocked: the units it could have built if its scarcest family had kept up with its fullest one |

## Opcenter (manufacturing execution)

**What it records:** execution. What physically happened on the floor, one operation at a time.
**Main objects:** work orders, routings, operations, work cells.

| Signal | Contract name | Unit | How often | Role | In a real system | In the generator |
| --- | --- | --- | --- | --- | --- | --- |
| Dwell | `dwell` | working days | daily, per cell | Model input | Average time parts wait in queue before an operation | Average days in the cell for parts that finished that day. On days nothing finishes, the last value carries forward |
| Cycle time | `cycle_time` | hours | daily, per cell | Model input | Average processing time per operation | The cell's set hours per part, with about 10% daily noise. At receiving and machining, it rises 5% for each unit of average disruption among the parts processed that day, since parts from a disrupted supplier need extra inspection |
| Work in progress | `wip` | parts | daily, per cell | Model input | Parts started but not finished at the cell | Parts in the cell at the end of the day. At assembly, that's parts waiting in all three family buffers |
| Labor | `labor` | cost | daily, per cell | Cost only | Labor hours booked to the cell, costed at a standard rate (in a real plant, Dynamics 365's costing does that conversion) | The cell's daily crew cost, with about 5% noise. It's paid whether the cell is busy or idle |
| Idle time | `idle_time` | cost | daily, per cell | Cost only | Cost of staffed time with no work to run, mostly from starvation | Unused capacity slots times the crew's cost for one slot (the cell's daily labor divided by its mean capacity). At assembly, a slot can go unused for two reasons: a missing part, or no stage waiting for a unit. Only the first is starvation |

The generator also records `completions` (parts finished that day) and `time_in_cell` (their average days in the cell) for each cell. Those are only for testing Little's law, not model inputs.

## Teamcenter (product lifecycle management)

**What it records:** the design. What each part is supposed to be, and every change to it.
**Main objects:** items, bill of materials revisions, engineering change requests and engineering change orders, effectivity.

| Signal | Contract name | Unit | How often | Role | In a real system | In the generator |
| --- | --- | --- | --- | --- | --- | --- |
| Engineering change churn | `eco_churn` | count | daily, per part family | Model input | Engineering change order releases on the stage's part families over the last 20 working days (`eco_churn_trailing_days`) | The same. Each family has about a 5% chance of an engineering change release each day |

## Epsilon3 (procedures)

**What it records:** procedure runs. Which procedures ran, what failed, and what had to be requalified.
**Main objects:** procedures, procedure runs, nonconformances, requalifications.

| Signal | Contract name | Unit | How often | Role | In a real system | In the generator |
| --- | --- | --- | --- | --- | --- | --- |
| Requalification | `requalification` | event | whenever it happens | Gate only | A supplier or process requalification, with its part family and time. The gate only passes a flag if one lands on family 0, the critical family, in the last 5 working days before the prediction (picked on val on Dec 10) | Every engineering change release triggers one, 5 ± 1 working days later, on the same family. There's no other source yet |

## Labels

The generator produces these from what actually happened. They're only for evaluation and never reach the model. **They get built on D3,** once the stage definition is settled.

| Label | Contract name | Unit | Definition |
| --- | --- | --- | --- |
| Slipped | `slipped` | true or false | The stage finished more than 5 working days after plan (`slip_threshold_days`) |
| Slip size | `slip_size` | working days | Actual completion minus planned completion |
| Root | `root` | system, plus part family or cell | Where the disturbance was injected: the system, plus the part family or cell it hit. Empty for nominal stages |
| Onset | `onset` | working day | The day the disturbance started |
| Affected cells | `affected_cells` | list of cells | The routing cells where the disturbance showed up downstream (starvation, dwell, cost). Ground truth for `Advisory.zone_inferred_affected` and for cost alignment |

## How the generator models each system

The generator is one line: receiving, machining, heat treat and assembly, with 3 part families from 3 suppliers. It steps one working day at a time. The chain runs engineering change → requalification → receipt variance → starvation and dwell downstream → cost at the starved cell.

- **The chain's timing:** engineering change to requalification and requalification to supplier disruption are both scheduled at 5 ± 1 days. Receipt variance to dwell at the mill isn't scheduled. It comes from bursty arrivals building a queue at the bottleneck, and measures about 4 days.
- **Teamcenter:** engineering changes are released at random, about once a month per family. Each one schedules a requalification 5 ± 1 days later.
- **Epsilon3:** each requalification schedules a disruption at that family's supplier 5 ± 1 days later.
- **Dynamics 365:** material planning orders enough to keep about 40 of each family's parts in the line, but never more than the supplier can make (`supplier_capacity`, 1.35 times its normal rate). A disrupted supplier delivers less evenly and later, and its capacity drops by 15% per unit of disruption (`disruption_capacity_effect`), recovering as the disruption fades. A supply cut lowers the supplier's capacity, so planning can't fully order its way around it.
- **Opcenter:** each cell has random daily capacity around a target utilization (machining is the bottleneck at 0.85) and processes parts oldest first. Cells 0 to 2 vary a lot day to day, while assembly's crew is steadier (about 10%). Assembly builds one unit from one part of each family, so a short family starves it.
- **Cost:** a daily crew cost per cell, idle cost for unused capacity at the crew's real cost per slot, and expedite freight at assembly when a missing part blocks a unit.

## Where the generator is unrealistic

These were meant for `docs/systems/realism-gaps.md` on D7, which isn't written yet.

- **Everything:** nothing happens inside a day. Real systems record events by the minute.
- **Dynamics 365:** `receipt_variance` measures spread in quantities over 10 days. A real system would more likely track spread in delivery dates over a longer window.
- **Opcenter:** longer cycle time at a slowed cell doesn't lower that cell's capacity.
- **Opcenter:** the cycle time slowdown uses each supplier's disruption on the day a part is processed, not the disruption the part carried when it arrived.
- **Epsilon3:** requalifications only come from engineering changes. Real ones also come from failed inspections, new suppliers and process changes.
- **Opcenter:** each cell is one queue with random capacity. There are no setups, shifts, batches, rework or scrap.
