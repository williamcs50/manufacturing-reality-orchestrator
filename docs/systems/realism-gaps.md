# Where the Generator Differs From Real Systems

December 15, 2026

Every result in this repo comes from a generator I wrote, so its gaps limit what the results mean. This lists the ones I know about, with the ones that affect the results first. How the generator works is in the [data dictionary](../data-dictionary.md), and the results are in [results.md](../results.md).

## Gaps that affect the results

**1. A supplier losing capacity barely shows up in Dynamics 365.** In a real plant, a supplier that can't keep up ships late, and Dynamics 365 would show it. Here, lateness only rises after a requalification, and receipt variance compares what arrived with a plan that's already cut to what the supplier can make. So the lost capacity itself moves neither channel. On 50 seeds it raised slips from 12% to 20% while receipt lateness moved 0.00 standard deviations and receipt variance −0.02. What little Dynamics 365 shows (+0.14 and +0.13) comes from the backup supplier's requalifications.

- **What it means:** the transformer never pointed at Dynamics 365 for these slips, and that's partly because the generator hardly shows the cause there. I can't call it purely a failure of the model.
- **It also misses the spec.** The [preregistration](../preregistration.md) says deliveries come "later and less evenly," with dwell and work in progress rising. In the generator that only happens through requalifications, and dwell and work in progress fall slightly, since a short supplier leaves the line emptier.
- **Source:** `python -m scripts.d3_diagnostics`

**2. Late parts aren't actually late.** `receipt_lateness` is recorded, but it never delays a part. Parts arrive the day they ship, and only the quantity changes. In a real plant, lateness is what starves the line. Here it's only a clue that a supplier is disrupted, which may be part of why scrambling Dynamics 365 cost the model nothing.

**3. Every engineering change causes trouble, on schedule.** Each one triggers a requalification about 5 days later, and each requalification disrupts the supplier about 5 days after that. Most real engineering changes are harmless, and the delays vary a lot more. That makes churn a cleaner warning sign here than it would be in a factory.

**4. Every scored stage sits at the same point in the schedule.** Serial numbers are released on a fixed schedule and each run picks the same one, so the model never sees a stage early in the program, or one with a different plan.

**5. Trouble always hits the same part family.** Both disturbances hit family 0, and the model's supplier and engineering channels only read family 0. A real system would have to find the family first.

## Other gaps

**Everything**
- Nothing happens inside a day. Real systems record events by the minute.
- Nothing matures. The rationale's rocket line has designs still changing and suppliers still learning, but here the normal behavior never changes.
- The records are complete and correct. Real ones have missing entries, late entries and typos.

**Dynamics 365**
- `receipt_variance` measures spread in quantities over 10 days. A real system would more likely track spread in delivery dates over a longer window.
- Each family has one supplier, and the suppliers never affect each other.

**Opcenter**
- A longer cycle time doesn't lower a cell's capacity, so the cycle time channel shows trouble without adding to it.
- The cycle time slowdown uses the supplier's disruption on the day a part is processed, not the disruption when that part arrived.
- Each cell is one queue with random capacity. There are no setups, shifts, batches, rework or scrap.

**Teamcenter**
- An engineering change is only an event with a date and a part family. There are no revisions, effectivity dates or approvals, and the parts themselves never change.

**Epsilon3**
- Requalifications only come from engineering changes and, in the held out disturbance, from a backup supplier. Real ones also come from failed inspections and process changes.

**Planning**
- A stage's planned end is set at release and never moves. A real planner would replan as problems appear.

## What I'd fix first

Changing the generator means new data, retraining every model and a new test split, so all of this waits until after v1:

1. Make lateness real: a late receipt arrives late, and a supplier short on capacity ships late. That fixes gaps 1 and 2 together and gives attribution a fair chance to find the root.
2. Make most engineering changes harmless.
3. Vary which family is hit and where in the schedule the scored stage sits.
