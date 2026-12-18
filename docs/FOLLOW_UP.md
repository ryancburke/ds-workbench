# Follow an experiment as data arrives

**v0.4.0.dev1 · local development build.** You have a closed assignment roster, staggered starts and one prespecified outcome per independent unit. The export refreshes daily. You need to know when everyone has complete follow-up and whether a late correction invalidates the first review.

Use `register_follow_up` and `review_update` or `ds-follow-up`. The [existing fixed-horizon checks](EXPERIMENTS.md#what-the-review-checks) still apply. The [staged comparison](../benchmarks/maturity/README.md) records what fresh simulated reviewers did with and without Workbench.

## Try seven deliveries

From the repository root with the package installed in your environment, choose a new output directory.

```bash
.venv/bin/python examples/follow_up.py --out dist/signup-history
```

Open `dist/signup-history/timeline.html` locally. The example uses 400 synthetic accounts and no external services. Without `--out` the example only prints. The HTML timeline is an illustration of this example, with the current hold shown even on historical views.

| Delivery | Evidence at that point | Action |
|---|---|---|
| 1 | Every account has a number, 200 windows are open and 200 are still lagging | Wait |
| 2 | All windows closed, 200 accounts still lagging | Check the source cutoff |
| 3 | All windows mature, one blank outcome | Recover the missing observation |
| 4 | All 400 accounts ready | Run the registered review once |
| 5 | Rows shuffled, mapping unchanged | Keep the original result and any holds |
| 6 | Two values exchanged within one arm, with the same aggregate totals | Suspend reliance and investigate |
| 7 | The reviewed mapping is restored | Retain the hold until the revision is explained |

## What counts as mature

Set the window and minimum reporting lag before inspecting outcomes. Each day means 24 elapsed hours. Use timezone-aware ISO text with seconds, an explicit offset or Z and at most six fractional digits. Workbench converts timestamps to UTC.

* `assigned_at` is the independently logged assignment time. A window ends at that time plus `window_days`.
* `as_of` is the time of this extract. `complete_through` is the event-time cutoff through which the source owner says ingestion is complete. Get this assurance separately. The newest event timestamp and a populated revenue column cannot establish completeness.
* The effective cutoff is the earlier of `complete_through` and `as_of - lag_days`. The window end must be at or before that cutoff. If several sources contribute, use a guarantee that covers all of them. If none is available, postpone the check.

Each account belongs to exactly one group. An **open** window ends after the extract. A **lagging** window has closed but misses the effective cutoff. A **missing** account is mature with an unknown metric. A **ready** account is mature with an observed value, including a real zero. Counts are available overall and by assigned arm. Missing plus ready equals mature. `earliest_review_at` assumes the source catches up and all outcomes arrive.

Supply a full export for every delivery. Keep immature, missing and zero-outcome accounts in their original arms. Use blank metric fields for unknowns. The text markers `NA`, `NaN` and `null` are also missing in the metric column. Read IDs and arms as literal strings. The source must aggregate events inside the intended window for each account. Workbench cannot inspect event histories or distinguish a manufactured zero from an observed one. It trusts the timestamps and the source guarantee.

## Start a history in Python

Use the [generated example](../examples/follow_up.py) inputs or your own matching files. The independent log has exactly the unit, treatment and `assigned_at` columns. Configure the design before any outcome review. Window length supplies the fixed-horizon protocol's outcome window.

```python
import json
from pathlib import Path
import pandas as pd
from ds_workbench import protocol_digest, register_follow_up, review_update, verify_update

def read(path):
    return pd.read_csv(path, dtype="string", keep_default_na=False)

log = read("assignments.csv")
plan = register_follow_up(
    log, experiment_id="signup", assignment_snapshot="closed",
    unit="account", treatment="arm", treated_value="B",
    window_days=7, lag_days=2, outcome="converted", outcome_type="binary",
    expected_units=400, expected_treated_share=.5, minimum_effect=.02,
)
pin = protocol_digest(plan)
```

Retain the plan and pin in separate controlled records. The initial head is the independently retained plan pin. For later deliveries load the last checkpoint and the **current** head digest from that external register. An omitted previous checkpoint is permitted only at the initial head.

```python
first = review_update(
    read("1.csv"), assignments=log, plan=plan, plan_sha256=pin,
    previous=None, head_sha256=pin, as_of="2026-03-09T12:00:00Z",
    complete_through="2026-03-08T12:00:00Z",
)
with Path("first.json").open("x") as stream:
    json.dump(first, stream, allow_nan=False)
print(first)
print(first["checkpoint_sha256"])  # Save independently after preserving the checkpoint.
```

For the next delivery supply `head` from the external register. The optional verification call checks the previous checkpoint against the two trusted pins without consuming an export.

```python
previous = json.loads(Path("first.json").read_text())
verify_update(previous, plan_sha256=pin, head_sha256=head)
second = review_update(
    read("2.csv"), assignments=log, plan=plan, plan_sha256=pin,
    previous=previous, head_sha256=head, as_of="2026-03-11T12:00:00Z",
    complete_through="2026-03-09T12:00:00Z",
)
print(second["status"], second["counts"], second["by_arm"])
```

Save every accepted checkpoint, including holds. Advance the independently retained head only after saving the checkpoint successfully. Use one writer or an atomic update conditional on the old head. A digest check cannot prove the history is current, detect an old head supplied deliberately, or prevent parallel forks. Do not restart the series, change the window or discard a correction to obtain a different result.

## Interpret the record

| Status | Meaning |
|---|---|
| `pending` | Follow-up, source coverage or observed outcomes are incomplete. No treatment estimate, test, outcome means or provisional recommendation. |
| `reviewed` | First fully ready delivery. Inspect `review.verdict` and the complete embedded registered report. A caution or withholding still applies. Read `review.estimate` only if present. |
| `unchanged` | Outcomes match the first review and there was no intervening revision in this history. A reordered file may have the same outcomes. No new test. |
| `revision` | A later outcome or its missingness changed. Stop relying on the result. Preserve the versions, investigate with the source owner and obtain independent review. Restoring the values cannot clear the hold. There is no automatic reanalysis or override. |

`newly_mature` includes mature blanks. The first checkpoint counts from zero. `prior_mature_changed` compares the previously mature accounts with their current values and missingness. It is null for an empty prior set. A filled blank can explain a difference, but the fingerprint cannot exclude other edits. Before the first review, independently examine any surprising backfill. `order_changed` compares the whole account sequence with the preceding delivery. `matches_review` compares the whole mapping with the first reviewed one. This can be true under a revision hold.

The checkpoint contains aggregate counts, commitments and a link to its predecessor. The first complete checkpoint includes the full report and its existing [handoff receipt](EXPERIMENTS.md#keep-a-handoff-receipt). Subsequent checkpoints retain that review's digest, time and verdict. Keep the original checkpoint if a colleague needs the actual result. With the log, the plan and just the latest verified checkpoint, the next scientist can check the next delivery after the old export expires. The hashes cannot identify individual edits, reconstruct lost inputs, verify why data changed or reproduce an estimate without the requisite inputs.

## Investigate a revision after a handoff

For new studies, [register the measurement](REVISIONS.md) with the design. For example, add `metric_unit="conversion", decimal_places=0` to the Python registration call, or `--metric-unit conversion --decimal-places 0` to the command. The original walkthrough below retains its v1 plan for compatibility. Keep existing histories on their registered plans.

Start with the separately verified current checkpoint and the first complete checkpoint. Keep the two records distinct. A later delivery can match the original outcomes and still have an unresolved revision.

1. **Check the reference.** Verify the first checkpoint against its own retained digest and the plan. For a proposed recovery, use [the embedded receipt](EXPERIMENTS.md#keep-a-handoff-receipt) to check assignments and outcomes by account. A different order is compatible with matching outcomes. Matching totals alone cannot authenticate a reconstruction. Keep any recovery file out of the delivery history.
2. **Choose the comparison.** With an authenticated original and a later export, compare values by account. With only two later exports, measure changes between those two. Label the reference date. A mismatch against a digest alone leaves the number and size of edits unknown. Report unknown separately from zero.
3. **Confirm units with the metric owner.** A seven-day window can measure revenue or conversion. For binary conversion, count events as zero or one. For currency, verify the denomination and allowed precision, then use exact decimal amounts. A continuous outcome may also be time or distance. Never infer units or a rounding rule from window length.
4. **Report both directions.** For each arm, count increases and decreases and total their magnitudes separately. Reconcile the net change with source totals. Preserve the aggregate findings, both reference digests and units alongside the checkpoints. Avoid including account IDs in a decision note.
5. **Keep the hold.** Seek the source version history, check the revisions against upstream records and obtain independent clearance. Even a verified reconstruction cannot establish why values moved or which version was correct.

In the [simulated takeovers](../benchmarks/takeover/README.md), two treated accounts moved by equal and opposite amounts of 93.76. The arm total and even the entire distribution stayed fixed. Only the mapping from accounts to values revealed the change.

## Command line and exact replay

From the example directory with the installed command on PATH, use fresh filenames. Shell variables here illustrate how the independently retained pins travel between calls. Check every exit code.

```bash
pin=$(ds-follow-up register assignments.csv --experiment-id signup \
  --assignment-snapshot closed --window-days 7 --lag-days 2 \
  --unit account --treatment arm --treated-value B --expected-units 400 \
  --expected-treated-share 0.5 --outcome converted --outcome-type binary \
  --minimum-effect 0.02 --json frozen.json)

head=$(ds-follow-up update 1.csv --assignments assignments.csv --plan frozen.json \
  --plan-sha256 "$pin" --head-sha256 "$pin" --as-of 2026-03-09T12:00:00Z \
  --complete-through 2026-03-08T12:00:00Z --json first.json --html first.html)

next=$(ds-follow-up update 2.csv --assignments assignments.csv --plan frozen.json \
  --plan-sha256 "$pin" --previous first.json --head-sha256 "$head" \
  --as-of 2026-03-11T12:00:00Z --complete-through 2026-03-09T12:00:00Z --json second.json)

ds-follow-up check 2.csv --assignments assignments.csv --plan frozen.json \
  --plan-sha256 "$pin" --previous first.json --head-sha256 "$head" \
  --checkpoint second.json --checkpoint-sha256 "$next"
```

Both example updates exit **1**, a recorded hold with a checkpoint digest on stdout. Exit 0 on update means a recorded valid review or unchanged valid result. Neither status authorises rollout. Exit 2 means invalid input or an output error. Stop, preserve the last verified head, set aside the conclusion and reconcile the problem. Inspect [assignment diagnostics](EXPERIMENTS.md#diagnose-a-rejected-export) where available. Never treat an error message as a pin.

Times and source coverage must advance or stay equal. An identical delivery retry at the same instant returns the original checkpoint. Conflicting same-time data and stale deliveries fail. Exact replay uses the original predecessor, original CSV, version and environment. Exit 0 on check means reproducible, including held results. A different recomputed record exits 3. Invalid evidence exits 2.

## Scope

This is a fixed, closed roster with one prespecified horizon. Interim summaries are for operational checks. Choosing when to stop from observed treatment differences requires a different statistical design. See [Johari, Pekelis and Walsh on continuous monitoring](https://arxiv.org/abs/1512.04922). The software cannot detect prior looks outside this history, unrecorded departures, dependence, outcome-driven reporting delays or missing events. Do not use this workflow for open enrollment, sequential testing or changing primary outcomes. Human and independent scientific validation remain open.
