# Your first notebook review

Working with ordinary pandas tables? Try [three local checks](../examples/data_checks.ipynb) with `ds.check_quality(df)`, `ds.check_join(left, right, on="id")` or `ds.check_leakage(train, target="churned")`. None requires an assignment log. The rest of this guide covers experiments.

Try `ds.preview()` after importing `ds_workbench as ds`. The [worked example](../examples/inspect_checks.ipynb) shows a bad join, a delivery that needs more time and a reviewer checking profitability after the original outcome file expires. Use [the inspection guide](INSPECTION.md) to follow the calculations.

Already calculating metrics in pandas? [Check the join or keep one numeric column verifiable](PANDAS.md) without changing your existing analysis.

If you have no data open, call `ds.start()`. To see only the actions for your own experiment, use the independent assignment log.

```python
import ds_workbench as ds

work = ds.start("ledger.csv")
work
```

This first cell writes nothing. It takes an in-memory copy of the log, so start again after a correction. For a two-column ledger, Workbench recognizes a single column named `arm`, `variant` or `treatment`. For other names or ambiguous columns, use `ds.start(ledger, unit="shop", treatment="group")`. A third column named `assigned_at` opens delivery checks only. The assigned treatment of interest, population, outcome, threshold and timing remain your choices.

| What you have | Your next cell |
|---|---|
| A dashboard and a timestamped log | `work.check_delivery(...)` checks membership and timing. |
| A fixed design before seeing outcomes | `trial = work.plan(...)` records it. |
| An existing plan after restarting | `result = work.review(...)` resumes it. |
| An inherited review | `saved = work.open_handoff(...)` verifies the saved report. |

The examples below also work as standalone calls. `dir(ds.advanced)` lists the lower-level functions for repeated reviews and custody. Their original import paths still work.

Two rebuilds can give identical averages while assigning different amounts to customers. Save a handoff while the original is available. The recipient can check the primary outcome for every account without storing individual outcomes in the report. An old file hash alone cannot tell a reorder from a value edit.

[Check a dashboard](#can-i-review-an-incomplete-delivery) · [Start a review](#agree-on-the-design) · [Check a handoff](#pick-up-a-colleagues-review)

[Run the worked example](../examples/easy_handoff.ipynb) or use your own DataFrames or local CSVs. Install from the checkout with `python -m pip install .`. Use the same input types throughout. CSV paths preserve leading zeros, literal IDs such as `NA` and exact decimal text. Pandas may already have rounded or converted values in a DataFrame.

## Can I review an incomplete delivery?

This optional check works before registration, even when a dashboard has duplicates. Use a ledger with `workspace`, `arm` and `assigned_at`. Use timestamps with UTC offsets and the source’s guaranteed coverage cutoff. Include seconds in assignment times. The two check cutoffs also accept minute precision, such as `2026-10-24T12:00Z`.

```python
import ds_workbench as ds

delivery = ds.check_delivery(
    "dashboard.csv", assignments="allocation.csv", unit="workspace", treatment="arm",
    window_days=14, lag_days=2,
    as_of="2026-10-24T12:00:00Z", complete_through="2026-10-21T12:00:00Z",
)
delivery
```

Inspect the breakdown or save just the aggregate diagnostics.

```python
delivery.export("audit.json")
delivery.timing_by_arm
```

For example, a 900-row dashboard can still have six assignment problems and 200 workspaces waiting for data.

| Arm | Covered | Open | Source only | Lag only | Both | Assignments affected by errors |
|---|---:|---:|---:|---:|---:|---:|
| A | 350 | 0 | 50 | 0 | 50 | 3 |
| B | 350 | 0 | 50 | 0 | 50 | 3 |

Each assignment appears in one timing category. Count “both” once. The last column is separate. Missing IDs, repeated IDs and wrong arms can overlap, so `affected` counts each affected assignment once. For this example, request a corrected join and coverage through October 23 at noon UTC. The earliest review is October 25 at noon UTC. The diagnostic file cannot authenticate a delivery. No outcome is checked or estimated.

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

**Is there an additional fixed cost?** For a valid continuous monetary review with saved arm summaries, `result.after_cost(0.80)` shows counts, gross means and sample SDs by arm alongside the adjusted gain and interval. A colleague can run `saved.after_cost(0.80)` on a verified handoff. This assumes a known extra cost of 0.80 in the same units for every assigned treated unit, including non-buyers. Skip this for uncertain or variable costs, or if costs are already included. The calculation stays outside the original analysis. It never uses the design threshold as a fee. Communicate the cost assumption separately.

Inspect the result, limitations and any free text. Read `result.report` for a copy of every field. If `result.can_export` is true, run one cell.

```python
result.export("review.json")
```

Send only `review.json`. It includes the plan, findings, overrides, software versions and receipt. Eligible continuous reviews include group counts, means, sample variances and a small rounding correction. Inspect aggregates for disclosure risk, particularly for small groups. It excludes unit rows. Keep names and notes free of sensitive data.

The separate records folder holds `plan.json` from registration and `receipt.sha256` from export. The first receipt is final. Rerunning the same cell is safe. For later deliveries use [follow-up](FOLLOW_UP.md).

**Restarted before export?** Run this cell with the original protected location. You do not need to register again.

```python
result = ds.review("close.csv", assignments="ledger.csv", records=trusted_records, snapshot="close-v1")
result.export("review.json")
```

## Pick up a colleague's review

**Prefer to read without a notebook?** [Open the offline reader](READER.md), select the original JSON and check the independent records. The browser can show the full report and compare fixed costs. Use the Python workflow below for exact arithmetic checks, replacement exports and replay.

Obtain the original ledger and read-only records location through an independent trusted channel. Never use records supplied with the report. Workbench checks the plan, receipt and roster before displaying the saved result.

```python
import ds_workbench as ds

saved = ds.open_handoff("review.json", assignments="ledger.csv", records=trusted_records)
saved
```

| What you have | What to run | What you learn |
|---|---|---|
| A rebuilt export | `saved.compare("rebuild.csv")` | Whether outcomes by unit and row order each match. Read `["status"]` for the machine result. |
| Two proposed rebuilds | `saved.compare_pair("north.csv", "south.csv")` | Both receipt checks and a count of the differences between the rebuilds. |
| Only the saved Welch summaries | `saved.recalculate()` | Whether the interval and other Welch statistics can be reconstructed. This does not verify rows. |
| The original data and environment | `saved.replay("close.csv")` | Whether every recomputed field matches, including software versions. |
| Neither | `saved.report` | What was recorded. No new calculation. |

You can also compare the files in one call. The optional breakdown counts disagreements in the planned primary outcome by assigned arm. Set `summarize_deltas=True` to include exact decimal sums of the changes (second file minus first), the sum of absolute changes and whether each arm contains the same outcome values with the same multiplicities. Small groups or rare changes can reveal individual information. Inspect the result before sharing. Neither comparison covers ancillary columns.

```python
pair = ds.compare_pair("north.csv", "south.csv", report="review.json",
                       assignments="ledger.csv", records=trusted_records, by_arm=True)
pair
```

When one rebuild matches all original outcomes by assignment, every disagreement between files also counts against the other rebuild. If neither matches, both counts against the original are unknown, even when the rebuilds agree with each other. These counts describe the current files. They cannot establish how many edits happened or why.

The aggregate check is available on newly saved valid continuous estimates with at least three observations per arm. Two values can be reconstructed from their mean and variance, so Workbench omits summaries in that case. Use `saved.report["arm_summaries"]` for an independent calculation. The check compares all estimate fields exactly, including floating-point results. A software change may prevent an exact match.

A verified hold stays on hold. Missing trusted records stop verification. The local example cannot prove who controlled these files, when the plan was set, or whether the source was correct. Use an independently dated, protected store on a filesystem supporting exclusive hard links. Keep the original data for exact replay.
