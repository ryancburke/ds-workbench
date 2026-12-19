# Your first notebook review

[Run the worked example](../examples/easy_handoff.ipynb) or use your own DataFrames or local CSVs. Install from the checkout with `python -m pip install .`. Use the same input types throughout. CSV paths preserve leading zeros, literal IDs such as `NA` and exact decimal text. Pandas may already have rounded or converted values in a DataFrame.

## Agree on the design

Use one fixed horizon, two independently randomized arms and one primary outcome. Ask your custodian for a separate, controlled location for this experiment. Each plan uses its own new subdirectory. Save the design before opening outcomes.

```python
import ds_workbench as ds

trusted_records = "protected/upgrade"
trial = ds.plan(
    "ledger.csv", records=trusted_records, experiment_id="upgrade",
    assignment_snapshot="enrollment-v1", outcome_window="28 days",
    unit="account", treatment="arm", treated_value="B",
    outcome="contribution", outcome_type="continuous",
    expected_units=1200, expected_treated_share=0.5, minimum_effect=1.20,
)
trial
```

The ledger contains exactly `account` and `arm`. Use the planned population and share. Set `outcome_type="binary"` for 0/1 data. A minimum improvement of 0.01 then means one percentage point. Omit the minimum if none was agreed.

## Review and hand off

Confirm full follow-up with the source. The close must include each assigned account once with its arm and outcome, including non-buyers. Use zeros only for known zero outcomes.

```python
result = trial.review("close.csv", snapshot="close-v1")
result
```

Inspect the result, limitations and any free text. Read `result.report` for a copy of every field. If `result.can_export` is true, run one cell.

```python
result.export("review.json")
```

Send only `review.json`. It includes the plan, findings, overrides, software versions and receipt. It excludes unit rows. Keep names and notes free of sensitive data. The separate records folder holds `plan.json` from registration and `receipt.sha256` from export. The first receipt is final. Rerunning the same cell is safe. For later deliveries use [follow-up](FOLLOW_UP.md). If a notebook restarts before export, use `result = ds.review("close.csv", assignments="ledger.csv", records=trusted_records, snapshot="close-v1")`.

## Pick up a colleague’s review

Obtain the original ledger and read-only records location through an independent trusted channel. Never use records supplied with the report. Workbench checks the plan, receipt and roster before displaying the saved result.

```python
saved = ds.open_handoff("review.json", assignments="ledger.csv", records=trusted_records)
saved
```

| What you have | What to run | What you learn |
|---|---|---|
| A rebuilt export | `saved.compare("rebuild.csv")` | Whether outcomes by unit and row order each match. Read `["status"]` for the machine result. |
| The original data and environment | `saved.replay("close.csv")` | Whether every recomputed field matches, including software versions. |
| Neither | `saved.report` | What was recorded. No new calculation. |

A verified hold stays on hold. Missing trusted records stop verification. The local example cannot prove who controlled these files, when the plan was set, or whether the source was correct. Use an independently dated, protected store on a filesystem supporting exclusive hard links. Keep the original data for exact replay.

## Can I review an incomplete delivery?

Check assignments and timing even when a dashboard has duplicates. The supplied ledger needs one additional column, `assigned_at`. Use timestamps with UTC offsets and the source’s guaranteed coverage cutoff.

```python
ds.check_delivery(
    "dashboard.csv", assignments="timed-ledger.csv", unit="account", treatment="arm",
    window_days=28, lag_days=2,
    as_of="2026-10-06T00:00:00Z", complete_through="2026-10-04T00:00:00Z",
)
```

This counts each assignment once using only the supplied ledger for timing. No outcome is checked or estimated. `covered` describes elapsed time and source coverage. A corrected export, verified log and design review are still necessary.
