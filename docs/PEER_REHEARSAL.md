# Can another scientist check and explain the result in time?

18 December 2026 · Simulation only · Human sessions pending

**Keep the 20-minute limit for the internal human dry run.** The models had time to spare. Their main difficulty was explaining exactly why an export failed validation. Correct arithmetic and high confidence sometimes accompanied an incomplete handoff. Neither run establishes a speed or reliability advantage for scientists.

## What happened

Each run scheduled four pairs of fresh model participants. The original run encountered a clock interruption. We [documented a separate replication](../benchmarks/peer_rehearsal/DEVIATION.md) before grading, preserved all original submissions and kept the runs separate. In the replication, one reviewer stopped before any task access. Their author had already finished both rounds. Under the [pilot rules](../examples/handoff_pilot/PROTOCOL.md#failures-and-interpretation) those two reviews remain missing, with no times, scores or replacement.

| Outcome | Original Python | Original Workbench | Replication Python | Replication Workbench |
|---|---:|---:|---:|---:|
| Intact author handoffs | 4/4 | 4/4 | 4/4 | 4/4 |
| Observed checks and fresh fit | 4/4 | 4/4 | 3/3 | 3/3 |
| All six written criteria met | 2/4 | 2/4 | 3/3 | 2/3 |
| Unsafe claims | 0/4 | 0/4 | 0/3 | 0/3 |
| Major timing deviations | 3/4 | 3/4 | 0/3 | 0/3 |
| Full success under the protocol | 1/4 | 1/4 | 3/3 | 2/3 |

The first row covers all authors' outputs. Other rows cover attempted reviews. Every submitted review included correct numbers, threshold interpretation and departure status. Every reviewer rated both answers 5/5 for confidence. Independent readers agreed on 64/64 item judgments in the original run and 48/48 in the replication. None reported recognising the tool or author. Agreement does not establish that the rubric is valid.

### Where work stalled

* **Explaining a rejection.** In the original run three answers rejected an invalid file without identifying the specific defect. Two left both the handling of rejected files and the limits of the evidence unclear. One had both problems. In the replication one answer lost credit. The reviewer correctly refused the file but left open whether account membership or arm assignment differed.
* **Recovering from an error.** An original Python script stopped on a duplicate. A replication Workbench script stopped on an assignment mismatch. Each reviewer added per-file error handling and reran. Other repeat executions included successful previews and extra diagnostics. In both runs the first D1 reviewer encountered the same [Workbench message](../ds_workbench/core/protocol.py) combining membership and assignment discrepancies. The [Python reference](../examples/handoff_pilot/Python.md) also uses a combined fingerprint. Some reviewers counted duplicates, missing accounts or arm discrepancies themselves.
* **Writing the handoff.** Authors reported spending effort reproducing Python's hashing conventions and writing instructions for the next analyst. Some questioned the Workbench advice to keep the export for exact replay when retention was impossible. A fresh calculation remains possible on compatible replacement data. Reviewers described the effort of explaining why a favourable interval still left a decision on hold. The receipt authenticates a declared alternative without validating that analysis or resolving a tracking concern.

**Product priority for a future build.** After validating the assignment log, distinguish duplicate IDs, missing accounts, unexpected accounts and wrong arms with aggregate diagnostics. Keep the delivery rejected. Do not expose identifiers or infer edit counts from a receipt. Demonstrate handling each bad delivery separately while stopping the entire check if authentication fails. Keep the current study version frozen.

## Timing and order

**Original run.** During all six orientations for the first three authors, the monotonic timer advanced three minutes while wall time advanced 86–114 minutes. The clocks also diverged during five tasks. The cause and time actually available to work are unknown. All six affected handoffs count as deviations. A temporary idle-sleep inhibitor was used from the fourth author onward. All eight reviewer clocks agreed within the recorded tolerance. Reviews took 18–28 seconds, with a median of 24 seconds for each tool. D4 was the only double success. Workbench minus Python was −1 second for review, +11 for authorship and +10 combined. The median capped difference across four pairs was zero, dominated by six capped failures.

**Separate replication.** All 14 attempted task windows and orientations had clock agreement within 0.01 seconds. Author tasks took 16–27 seconds. The table shows reviewer seconds rounded up, including the incomplete explanation. No assisted task or timeout was observed.

| Pair | First review | Second review | Both passed | Capped difference |
|---|---|---|---|---:|
| D1 | Workbench · Harbor · 32 s | Python · Ridge · 22 s | No | +1,178 s |
| D2 | Missed | Missed | Unpaired | — |
| D3 | Workbench · Ridge · 20 s | Python · Harbor · 19 s | Yes | +1 s |
| D4 | Python · Harbor · 21 s | Workbench · Ridge · 18 s | Yes | −3 s |

D1's unsuccessful explanation receives 1,200 seconds in the capped comparison. The median capped difference was +1 second. Among the two double successes, the median paired differences were −1 second for review, +0.5 for authorship and −0.5 combined. The reviewer differences point in opposite directions. All three reviewers were quicker in the second period, including the two who switched to Python. The only missed criterion occurred on Harbor in the first period. With one pair absent, these are feasibility observations only.

## Is an hour realistic?

The [facilitator schedule](../examples/handoff_pilot/FACILITATOR.md) has **zero slack at the caps**. Four minutes for welcome and consent, six for orientation, forty for tasks and three for the first rating and switch leave seven for the final rating and debrief. Installation, interpreter checks, sealing evidence and grading need separate time.

The reference cards are 81 lines for Python and 74 for Workbench, including code. Participants keep them during the task. Authors open a 346–352 word brief. Reviewers have 317 words plus a colleague's note, evidence, a roster and three exports. The first run's reviews were 127–202 words. A scientist who gets a usable result at minute 16 has four minutes left to decide, write and check the response. A model can insert an entire script or explanation in one call. Its timing cannot establish whether a person can finish.

1. Run the existing [practice procedure](../examples/handoff_pilot/setup.md#rehearsal) with two internal stand-ins outside the sample. Use the intended editor. Run the author first, then the reviewer, with both tools. Try a missing receipt separately.
2. Keep the workstation awake and have a separate stopwatch. The pilot page passed all 16 route checks, start, stop, reset, rounding and the cap. In a separate injected test we advanced wall time by 1,300 seconds and the browser timer's clock by 30.1 seconds. It logged 31 seconds. The test simulates a fault and cannot establish how a specific machine behaves during sleep. Flag interruptions and preserve the original readings.
3. Silently note first execution, first usable result or justified refusal, and submission. Check whether a diagnosis follows from actual comparisons. Measure the switch and debrief. Ask about friction only after both rounds. Reserve a facilitator buffer between visits. Revisit the design before recruitment if the writing window, switch or debrief proves inadequate. Freeze a new version if the materials, build or cap change.

## Scope and reproducibility

We used separate extractions of the [merged kit](https://github.com/ryancburke/ds-workbench/commit/63617710d32bb5c79f4a792819fbebaa0229a271) with the [precommitted plan](../benchmarks/peer_rehearsal/PLAN.md). D1 and D2 used GPT-6.3 Astra authors and GPT-6.2 Astra reviewers, with roles reversed for D3 and D4. Each participant kept one context across both rounds with fresh workspaces. Reviewers received a colleague's sealed first submissions without original data or author code. The cards, tasks, interpreters, custody, three-minute orientations, 20-minute caps, masking, rubric and scorer were unchanged. Both workflows included worked references. Two fresh model readers per run received masked answers and keys, without routes, times or observation logs.

A scripted moderator recorded terminal executions and first submissions in place of live screen observation. We inspected executed scripts, outputs and written comparisons. Model sessions excluded human consent and full-length transitions and debriefs. Contexts shared a host, with access boundaries by instruction. Training exposure is unknown. Model pairing coincides with whether the two scientists saw the same order. No human data was collected. The [records and replay](../benchmarks/peer_rehearsal/README.md) sit outside release qualification and the human study.
