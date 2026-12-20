# How did Workbench get this number?

[Run the worked shipping example](../examples/inspect_checks.ipynb) or try a check on synthetic data before opening a file.

```python
import ds_workbench as ds

ds.preview()                    # Menu of four examples
ds.preview("roster")            # Template and example result
ds.preview("roster").table      # A pandas DataFrame
ds.preview("roster").explain()  # Steps, values and rules
```

The examples run in memory. `.code` is a template you can adapt. On your own result, use the same `.table` and `.explain()` calls. In a notebook you can also expand **How was this calculated?**. Displays round numbers. Select values from the DataFrame to retain precision.

| Question | Preview | On your own data |
|---|---|---|
| Did the join change who was assigned? | `ds.preview("roster")` | `audit.table` and `audit.unexpected_units` |
| Can the dashboard close? | `ds.preview("delivery")` | `delivery.table` and `delivery.eligible_through` |
| Did the replacement change a value? | `ds.preview("snapshot")` | `check.table` after `ds.verify_snapshot(...)` |
| Where did this interval come from? | `ds.preview("review")` | `result.explain()` or `saved.explain()` |

## Why can a bad join still have the right row count?

```python
audit = df.pipe(ds.audit_roster, schedule, unit="site", treatment="arm",
                assigned_treatment="allocation")
audit.table[["missing", "repeated", "wrong_arm", "overlap", "affected"]]
audit.explain().loc[["assigned", "missing", "unexpected", "extra_rows", "row_balance"]]
```

Suppose 1,200 sites were scheduled. Five are missing, one unexpected site appears and four rows are repeats beyond the first. **1,200 − 5 + 1 + 4 = 1,200**. Rechecking row count would miss all of this.

| Assigned arm | Missing | Repeated | Wrong arm | Overlap | Affected |
|---|---:|---:|---:|---:|---:|
| Standard | 3 | 1 | 1 | 1 | 4 |
| Express | 2 | 1 | 1 | 0 | 4 |

For standard, the repeated site is also mislabeled. Count each affected assignment once. A site with three copies adds two `extra_rows`. If all three copies carry the same wrong label, it counts toward `overlap` and has no conflicting labels. `conflicting_arms` counts IDs with multiple observed labels.

Unexpected sites have no assigned arm. Look at `audit.unexpected_conflicts` and `audit.explain().value.unexpected_extra_rows` separately. The row balance includes both assigned and unexpected sites. These checks ignore amounts. Use [the roster guard](PANDAS.md) before aggregating, even when the totals look right.

## How long must we wait?

```python
delivery = ds.check_delivery(df, schedule, unit="site", treatment="arm",
                             assigned_treatment="allocation", window_days=7,
                             lag_days=2, as_of=extract, complete_through=guarantee)
delivery.table
delivery.explain().loc[["lag_cutoff", "mature_through", "required_through", "earliest_review_at"]]
```

`eligible_through` is the earlier of the source guarantee and extract minus the reporting delay. The JSON calls it `mature_through`. `required_through` is the latest scheduled window end. `earliest_review_at` adds the delay. Equality counts. With unreadable labels, roster counts are unavailable and the delivery is rejected. Timing still uses the full assignment log. Even a covered delivery requires independent review of the outcome data.

## What did a handoff actually verify?

```python
saved = ds.open_handoff("review.json", assignments=ledger, records=trusted)
saved.checks
saved.table.value.to_dict()
```

Get the ledger and protected records independently of the shared report. Opening fails if the report, plan, receipt or ledger cannot be verified. `saved.checks` rechecks the copies captured at open. Open the file again to check later changes on disk. A matching receipt can accompany a hold. Check `decision_use`, any `stop` or `override`, and the original limitations before interpreting numbers.

For an eligible continuous outcome, inspect the two arm labels and sizes, means, sample variances, mean corrections, each variance divided by its count, standard error, degrees of freedom, critical value and endpoints. The saved summaries must reproduce the registered Welch estimate exactly. If they disagree, recover the original inputs and environment. For a binary outcome inspect both Wilson limits per arm, the Newcombe interval and the separate Fisher test. The Welch check is unavailable for binary outcomes.

```python
saved.explain().loc[["treated_term", "control_term", "se", "df", "critical", "margin"]]
saved.after_cost(1.95).table
```

These two calls assume an eligible continuous review. The second requires a monetary outcome before costs and a known incremental fee charged once per assigned treated unit. It subtracts the fee from the estimate and both limits. The registered minimum and report stay intact. Apply a separate net criterion explicitly.

**Source outcomes remain unchecked when opening a report.** Aggregate arithmetic cannot establish accurate linkage or follow-up. [Exact replay](NOTEBOOK.md) needs the original data. A [protected snapshot](PANDAS.md#what-if-the-original-is-gone) can detect keyed value changes after expiry but cannot identify which rows changed. A missing record leaves that answer unknown.
