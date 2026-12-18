# Investigate a revision

**Same totals, different accounts.** In the [worked example](../examples/investigate_revision.py), two treated accounts exchange 2.00 USD. A later delivery raises one control account by 1.25 USD and lowers another by the same amount. The current export differs on four accounts relative to review and on two relative to the preceding delivery.

```bash
.venv/bin/python examples/investigate_revision.py --out dist/renewals
```

Open `verified.html`, `absent.html` and `rejected.html` there. All three compare the same current and preceding deliveries. Only the first has a verified review copy. The other two retain the measurable control changes while leaving the full extent from review unknown.

## Register the units before seeing outcomes

Use [follow-up registration](FOLLOW_UP.md#start-a-history-in-python) with both extra arguments. The outcome type, unit, decimal precision, window and reporting lag are independently specified in the pinned design.

| Measurement | outcome_type | metric_unit | decimal_places | One integer unit in the JSON |
|---|---|---|---:|---|
| Conversion | binary | conversion | 0 | One event |
| Revenue supplied in dollars | continuous | USD | 2 | One cent |
| Elapsed time in seconds | continuous | seconds | 3 | One millisecond |

Use the same measurement at any horizon. A binary metric permits only zero or one and requires zero decimal places. For continuous values, specify 0 through 18 decimal places. Use exact strings for decimal inputs. Extra trailing zeros are fine. Values requiring rounding are rejected. Workbench cannot infer whether a source actually used dollars or cents. Confirm the source contract before registration.

With both arguments, registration issues a v2 plan. With neither, existing v1 behaviour continues. The investigation requires v2. Never reset a study to enable it. For older histories use the [retained receipt and manual checks](FOLLOW_UP.md#investigate-a-revision-after-a-handoff). Exact replay of historical checkpoints requires their original software environment.

## Compare a recorded delivery

Continue with `review_update` as usual. Once the first complete review exists, new checkpoints compare the totals in both arms together and retain the prior mapping digest. Only after a **subsequent** delivery can you run this read-only investigation. It performs no statistical test, advances no history and cannot clear a hold.

```python
from ds_workbench import investigate_revision, verify_investigation

finding = investigate_revision(
    current, assignments=log, plan=plan, plan_sha256=pin,
    checkpoint=latest, checkpoint_sha256=head,
    review_export=recovered, previous_export=preceding,
)
print(finding)
```

Supply the current export in its recorded order. Get the plan and latest checkpoint digests from an independent register. Pass either optional export as None if unavailable. Each candidate must reconcile the roster and match the corresponding mapping of accounts to outcomes. Reordering and equivalent decimals do not affect a recovery. A roster defect or invalid measurement stops the operation. A well-formed file with different outcomes is marked `mismatch` and never used as the named reference.

* `matches_review` compares the current outcomes to the review. `totals_match` checks if both arm sums match the review, or is null when outcomes are missing. Neither field clears an earlier revision.
* `vs_review` and `vs_previous` show separate reference dates and outcome digests. Each `candidate` is absent, match or mismatch. A verified mapping can serve both dates when their digests agree.
* `extent` is unchanged for a proven match or measured for a verified comparison. In either case `by_arm` reports increased and decreased account counts plus gain_minor, loss_minor and signed net_minor. Both gross amounts are positive magnitudes or zero. Read integers with arbitrary precision. The notebook and HTML render the declared decimal unit.
* For unknown extent or incomplete outcomes, `by_arm` is null. A fingerprint alone cannot recover the number, identity or size of edits. When values return to their original mapping, the comparison to review has zero movement while the hold remains in force.

Save the JSON and keep its `investigation_sha256` independently with the original plan and corresponding checkpoint digests. **Never use an investigation digest as the next delivery head.** Later, verify the saved record without CSVs using the three independently retained digests.

```python
restored = verify_investigation(
    saved_finding, plan_sha256=pin, checkpoint_sha256=saved_head,
    investigation_sha256=saved_digest,
)
print(restored)
```

Verification establishes agreement with the saved record. It cannot reproduce lost rows, authenticate who changed them or prove the checkpoint is still current. Check the latest history before acting. Reconcile discrepancies with the source owner and seek independent clearance. An aggregate covering a small group may still be sensitive.

For a held revision, [prepare a resolution request](RESOLUTION.md) to compare the proposed source versions and record the independent panel's decision for this delivery.

## Command line

Add `--metric-unit USD --decimal-places 2` at registration. From the example folder, set the shell variables from independently retained pins. The example's `example-pins.json` is only a simulation of a separate register. Use its plan and current entries to walk through the commands.

```bash
ds-follow-up investigate current.csv --assignments log.csv --plan plan.json \
  --plan-sha256 "$pin" --checkpoint current.json --checkpoint-sha256 "$head" \
  --review-export review.csv --previous-export previous.csv --json audit.json --html audit.html

ds-follow-up verify-investigation audit.json --plan-sha256 "$pin" \
  --checkpoint-sha256 "$head" --investigation-sha256 "$saved_digest"
```

Investigate prints the investigation digest after writing fresh files. Exit 1 means attention is needed, including a revision, original caution or rejected candidate. The example deliberately exits 1. Exit 0 means no such alert. Neither approves rollout. Verification exits 0 on a digest match even for held records. Invalid inputs or output failures exit 2. Never use an error message as a pin.
