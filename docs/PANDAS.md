# Checks for an existing pandas notebook

## Check a DataFrame before analysis

[Run the self-contained example](../examples/data_checks.ipynb) or use the following calls on existing pandas objects. They scan the supplied rows locally, use no model and require no assignment log.

```python
import ds_workbench as ds

quality = ds.check_quality(orders, key="order_id")  # key is optional
join = ds.check_join(orders, customers, on="customer_id", how="left")
leakage = ds.check_leakage(train, target="churned")
```

Display a result as the last line of a cell. Use `.findings` to see every suggested action, `.table` for a DataFrame of measurements, or `.explain()` for the rules. All three support pandas `.pipe()`. They return diagnostics and leave the original frames unchanged. Recheck after edits.

- **Quality** counts duplicate rows independently of the optional key. A key can be one column or a list of columns. Use `reset_index()` first if the key is in the index. Nulls, possible text placeholders, infinities, extreme values and future dates warrant investigation. For example, a future date might be a valid subscription expiry.
- **Join** accepts shared column names and `inner` (default), `left`, `right` or `outer`. The preview merges counts per key, so a large many-to-many result is never built. Coverage counts each input row once, even when it matches multiple rows. For SQL-style null handling pass `semantics="sql"`. The lower-level `core.join_stats` and model-assisted join auditor retain their SQL default. Neither mode simulates database-specific type casts or collations.
- **Leakage** excludes unlabeled rows. Binary targets support single-feature AUC, one-class categories and class differences in missing or zero rates. Other numeric targets use absolute correlation. AUC and correlation thresholds are screening heuristics. Too few observations, high-cardinality text and unsupported types can leave a feature unscored. Review when fields were recorded, which rows share an entity and how the training split was formed. No features are automatically removed.

## Check an experiment delivery

Run `ds.preview("roster")` to see output without a file. Use `audit.table` for the [expanded table and overlap](INSPECTION.md) or `audit.explain()` to trace the row balance. The smaller `audit.by_arm` table below keeps its original columns.

[Try the self-contained notebook](../examples/pandas_checks.ipynb) with synthetic data. For your own data, start with the row grain. These checks expect **one row per assigned ID** and a separate, complete two-arm assignment log. Aggregate an event stream to that grain using your own measurement rules first.

## How do I keep the entire dashboard review?

[Run the example](../examples/portable_review.ipynb). Start with an existing `check`, including a definition from `ds.open_checks`. Save a single Markdown file before the original notebook disappears. A colleague can read the settings, see example calls and load the review directly in Python.

```python
import ds_workbench as ds

check = ds.checks(unit="shop", treatment="arm", assigned_treatment="offer",
                  window_days=7, lag_days=2)
weekly = check.review(approvals={"owner": "signed"}, sum_by_arm="cents")
weekly.save("review.md")
```

In a fresh kernel you can inspect and adapt the definition. Adding Finance keeps the original sign-off. An update to the same name changes its accepted status. To remove an approval deliberately, construct a new definition. To disable timing after independent confirmation, set both durations to `None`.

```python
import ds_workbench as ds

weekly = ds.open_review("review.md")
print(weekly)
payments = weekly.replace(unit="outlet", window_days=5, lag_days=1,
                          approvals={"finance": "approved"})
print(payments.changes_from(weekly))  # Proposed changes
print(payments.approvals)            # All requirements, including those carried over
report = payments({"draft": draft, "latest": latest}, schedule, records, current="latest")
report
```

- **Versions** are named DataFrames, one or more. Use a fresh independent assignment schedule. Verify that every frame belongs to the intended experiment and version. Supply the current name explicitly. Order does not select a file.
- **Records** are a DataFrame indexed by those exact version names, one row per file. Use `records.set_index("version")` if needed. The example requires `owner` and `finance` text columns and timezone-aware `extracted` and `through` values. To use different cutoff columns, pass `extracted="exported_at", through="source_cutoff"` to `.review()` or `.replace()`.
- **Approval values** must match the configured text exactly. Blank, null, wrong-case or pending values fail. All earlier required names need an explicit accepted status. A malformed register or ambiguous inputs stop the call. Workbench cannot verify who approved a file or whether you supplied a stale record.
- **Totals** come only from the chosen version after its checks pass. No fallback to a passing draft. Prepare a complete integer or floating-point measure in pandas first. Use integer cents for money. The sum uses Python integers or a finite floating-point sum. Missing values and invalid totals in a selected eligible file stop calculation. Leave out `sum_by_arm` for checks alone. This is a descriptive check. It cannot validate the source metric or establish a treatment effect.

Use `report.table` for selection, roster and approval results, blockers and timing. The `passed` column covers the configured checks. The separate `metric_status` column is `complete` only after a selected, eligible sum, `unchecked` for other files, or `not requested` when no metric was configured. Use `report.approvals` to see each required and observed value, `report.by_arm` for counts, `report.details` for all counts and UTC deadlines, and `report["draft"].explain()` for a single file. Rerun after changing any inputs. Use `report.review.save("payments.md")` to keep these rules for another project.

**What travels?** Only column names, accepted status strings, durations and the optional sum definition. No rows, actual decisions, dates, supplied statuses, notebook code or Python functions. Keep custom preparation code separately. Treat policy and column names as potentially sensitive. Choose `.md` for an example and settings, or `.json` for settings alone. Workbench reads the definition without executing any text in the file. The Markdown loader accepts the generated format only. Review any example before using it. Pick the actual filename if renamed. Use regular local files up to 1 MiB. Identical saves are safe. Save changed rules under a new name.

For a trusted definition, record `weekly.sha256` independently and pass it as `expected_sha256=pin` to `ds.open_review`. This checks the canonical settings against that pin. It cannot establish authorship or validate the current data. Use the [registered workflow](NOTEBOOK.md) for a fixed-horizon treatment analysis and its receipts.

## How do I reuse a check from another notebook?

Start with the notebook you already have. [Try it here](../examples/reopen_checks.ipynb) with the [earlier notebook](../examples/reusable_checks.ipynb) in the same folder.

```python
import ds_workbench as ds

past = ds.open_checks("reusable_checks.ipynb")
past  # Or print(past) or past.table
```

Review the ID, assignment columns, timing and required flags. If there is a single definition, `past.use()` returns it. For several, choose a name. If that name occurs more than once, use the displayed cell number too. Cell numbers start at one and include Markdown. They follow file order, independent of execution order.

```python
check = past.use("release", unit="outlet", window_days=5, lag_days=1,
                 also_require="finance")
print(check)  # See the adapted definition and a call with empty approvals
```

This keeps the owner sign-off and adds finance. If you already have the rule in memory, use `check = check.replace(also_require="finance")` to add the new approval. You must still supply the independent assignment schedule, cutoffs and Boolean evidence for each version. The current frame can use a column or a named index. Keep a requirement unless your new policy explicitly removes it. To remove timing after independent confirmation use `check.replace(window_days=None, lag_days=None)`. To replace all approval names deliberately use `check.replace(required=("owner_signoff",))`.

### Why did each version pass or stop?

Use the same rule and independent schedule for both files. Here the release register has one row per version. Confirm the approvals and the exact status values with the owners first. A blank, a pending decision or approval of a different version cannot clear a file.

```python
def assess(version, frame):
    row = records.loc[version]
    return check(frame, schedule, as_of=row.extracted, complete_through=row.through,
                 evidence={"owner_signoff": row.owner == "signed",
                           "finance": row.finance == "signed"})

before = assess("draft", draft)
after = assess("latest", latest)
summary = before.compare(after).rename(columns={"before": "draft", "after": "latest"})
summary.loc[["passed", "required.owner_signoff", "required.finance", "affected", "blockers"]].T
```

In the [worked example](../examples/reopen_checks.ipynb), the draft has two wrong labels and an early extract. The latest fixes both, but `after.blockers == ("finance",)`. Read the inclusive UTC cutoffs from `after.required_through` and `after.earliest_review_at`. Only run the downstream calculation if `after.passed` is true. Inspect `summary` for the other counts and deadlines. Equal totals cannot establish that the same IDs changed or that outcome values match.

### Which old notebooks work?

Workbench reads the source of local version 4 notebooks. It recognizes top-level named assignments to literal `ds.checks(...)` calls after an import, and literal `new = old.replace(...)` calls on those definitions. It skips Markdown, stored output and arbitrary calculations. It never runs cells or follows paths in them. A definition can exist even if nobody ran it. A notebook can contain additional conditions in ordinary Python. Review those separately.

Computed arguments, helper functions, notebook magics, nested definitions and cells larger than 256,000 characters may be skipped. When Workbench flags a skipped cell, check the source and select the intended cell explicitly. Only regular, non-symlink files up to 32 MiB can be opened. For a live rule built dynamically, a rule loaded from another file, or multiple versions under the same name in one cell, save the settings once in the original environment.

```python
check.save("payments.json")  # Or result.checks.save(...) for an existing audit
check = ds.open_checks("payments.json").use()
```

The JSON contains column names, durations and required flag names. It omits rows, cutoffs, approval values and verdicts. Treat the names as potentially sensitive. Inspect settings from others against your policy. The file is editable and provides no proof of authorship. Identical saves can be repeated. Choose a new filename if the settings change.

## How do I check the next file?

[Run the example from start to finish](../examples/reusable_checks.ipynb). Give the rules a name. Keep the data and the evidence for each version separate.

```python
import ds_workbench as ds

check = ds.checks(unit="store", treatment="arm", assigned_treatment="offer")
for frame in (draft, latest):
    result = check(frame, schedule)  # ID column or named index
    print(result.passed, result.blockers)
    print("Unexpected IDs", result.unexpected_count)  # Already a count, e.g. 1
    print(result.roster.to_string())

totals = latest.pipe(check.guard, schedule, metric="net_cents").groupby("arm").net_cents.sum()
```

If pandas hides columns, run `print(result)` to see separate compact tables, or inspect `result.roster` and `result.timing` individually. `result.unexpected_count` (also `result.unexpected_units`) counts distinct IDs outside the schedule. A timed result with unreadable labels has unknown roster counts (`None`) and cannot pass.

If you already ran `ds.audit_roster` or `ds.check_delivery`, start with `check = result.checks`. Use `print(check)` for a full cell with placeholders, including empty approval values. Print `check.code` to take the definition to another notebook. Change just the ID with `check.replace(unit="outlet")`. Each call to `replace` creates a new definition. Recheck the assumptions when switching experiments.

### What if the dashboard needs approval?

```python
release = check.replace(window_days=7, lag_days=2, required="owner_signoff")
row = releases.loc["latest"]  # Independent record for this exact file
result = release(latest, schedule, as_of=row.extracted, complete_through=row.through,
                 evidence={"owner_signoff": row.owner_signoff == "signed"})
print(result)
result.explain()
```

The log needs an aware `assigned_at` timestamp. Supply fresh, timezone-aware cutoffs every time. Each day is 24 elapsed hours. Check `result.timing`, `required_through` and `earliest_review_at` for the two inclusive deadlines. The untimed check only inspects the roster.

Pass one requirement name or a list. A missing flag, `None`, `pd.NA` or `False` blocks the result. Unrecognized keys and non-Boolean values such as the string `"False"` raise an error. Read `result.blockers` for names and `result.reasons` for counts and descriptions. Malformed inputs may raise before a result exists. Treat an error as a stop.

**Only configured checks are covered.** You must match the independent record to the file, validate its source and verify the outcome calculation yourself. Workbench cannot authenticate a Boolean, detect a stale record you resupply or authorize a release. A previous result describes a past call. Use `frame.pipe(release.guard, schedule, as_of=..., complete_through=..., evidence=...)` with current values to recheck the inputs before aggregation. Keep `result.code` private if your column or policy names are sensitive.

## Can I keep my existing groupby?

Insert one line. Here `schedule` is indexed by store ID. Its `offer` column is the authoritative assignment. The frame uses `arm` and has a `store` column or a named `store` index.

```python
import ds_workbench as ds

check = ds.checks(unit="store", treatment="arm", assigned_treatment="offer")
totals = (df
          .pipe(check.guard, schedule, metric="net_cents")
          .groupby("arm")["net_cents"].sum())
```

Missing, repeated or unexpected IDs and wrong assignments stop aggregation. Specifying `metric` also requires a complete, finite integer or floating-point column. The guard preserves columns, row order, dtypes and the original index. Pandas can pass a shallow copy to `pipe`. For a roster-only check that returns the original object, call `ds.require_roster` directly.

```python
checked = ds.require_roster(df, schedule["offer"], unit="store", treatment="arm")
assert checked is df
```

`ds.require_roster` checks only membership and assignment labels. Even with `check.guard(..., metric="net_cents")`, you must verify that you supplied the right log, defined the metric correctly, included the right events and reached complete follow-up.

## Why did the join fail?

Pass the full schedule if the ID is a column. Extra fields are ignored. Specify the log’s treatment name when it differs from the delivered column.

```python
columns = dict(unit="store", treatment="arm", assigned_treatment="offer")
audit = df.pipe(ds.audit_roster, schedule, **columns)
audit.by_arm
```

For example, the notebook’s broken six-row join produces the following table, ordered here for readability.

| Assigned offer | Assigned | Delivered rows | Missing | Repeated | Wrong arm | Affected |
|---|---:|---:|---:|---:|---:|---:|
| standard | 3 | 3 | 1 | 1 | 1 | 2 |
| voucher | 3 | 3 | 0 | 0 | 0 | 0 |

One store is missing. A different store appears twice, once under the wrong label. The three issue columns overlap. **Affected** counts the two distinct assigned stores. Delivered rows include repeated rows under each store’s scheduled offer. Unexpected IDs have no assigned offer and are counted separately.

```python
audit["diagnostics"]["unexpected_units"]  # Zero on a clean file
audit["diagnostics"]["duplicate_rows"]   # Extra rows beyond the first per ID
audit["diagnostics"]["conflicting_arms"] # IDs with multiple delivered labels
audit.raise_for_mismatch()                # Optional stop on this audit
```

Use `audit.matches` to branch and `audit.to_dict()` to export aggregate fields. A prior audit describes the data at the time it ran. Keep `require_roster` in the chain if a frame can change. Unreadable labels, duplicate column names or a broken independent log raise. Fix the source instead of selecting one copy.

## When can a dashboard close?

```python
delivery = df.pipe(
    ds.check_delivery, schedule, **columns,
    window_days=7, lag_days=2, as_of=extract_time, complete_through=source_cutoff,
)
delivery.timing   # open, source_only, lag_only, both, covered
delivery.roster   # missing, repeated, wrong_arm, affected
delivery.unexpected_units
delivery.eligible_through  # Earlier of the source guarantee and extract minus delay
delivery.required_through, delivery.earliest_review_at
```

Include `assigned_at` in the schedule. Supply timezone-aware timestamps at microsecond precision or coarser. Each day is 24 elapsed hours. Each assignment appears once in the timing table. Windows that are still open take priority. For a closed window the source must cover its end and the reporting delay must have elapsed. Equality counts. Use the source owner’s coverage guarantee. The latest observed event can be misleading.

The two deadlines are UTC pandas timestamps. The underlying JSON keeps ISO strings. For unreadable delivery labels the assignment table and unexpected count can be `None`. A clean roster can still be waiting on time. Even complete timing leaves the outcome quality and the analysis to check.

## What if the original is gone?

While the original still exists, keep a record of one numeric column **in separately controlled storage**. Use an existing protected directory. The store ID, expected offer and outcome column names are supplied once.

```python
df.pipe(ds.save_snapshot, schedule, **columns, outcome="net_cents",
        record="vault/weekly.json")
```

A successor needs only the new frame, the trusted assignment log and the original protected record. The result is a check on the supplied data. Use `status` or `matches` explicitly. Calling `bool` on an audit or snapshot comparison raises to prevent treating a failed check as a successful one.

```python
import ds_workbench as ds

result = replacement.pipe(ds.verify_snapshot, schedule,
                          record="vault/weekly.json", errors="report")
result.status, result.roster_matches, result["order_changed"]
```

| Status | What the successor knows |
|---|---|
| `same` | All assigned IDs, labels, recorded numeric values and ID order agree. |
| `reordered` | Values match by ID. Check any order-dependent steps before reuse. |
| `changed` | The roster matches. At least one value differs. Order may also have changed. Hold this replacement. |
| `unverified` | Verification could not finish. Recover the record or fix the inputs. No conclusion about values or order is available. |

By default, missing or invalid evidence, invalid labels and unusable outcomes raise. With `errors="report"`, inspect `result["reason"]` for `missing_record`, `invalid_record`, `invalid_roster` or `invalid_values`. A missing record cannot be reconstructed from a candidate. An identical save can be rerun. Attempting to save different evidence at the same path raises.

### Scope and limits

- Use one consistent ID type, text or integers. Arms may also be boolean. Preserve leading zeros and literal IDs such as `NA` at ingestion. Extra columns and unrelated indexes are ignored. Use single-level columns. For an ID index, give the single index its ID name. For a Series log, use the named ID index and name the Series for its assignment column.
- Use one complete finite numeric outcome. The comparison treats `1` and `1.0` as equal. An in-memory check cannot recover precision already lost in parsing or arithmetic. Use exact integer cents when appropriate.
- The file contains field names, the assignment count, fingerprints and a checksum. Keep it protected. Someone who can replace it can substitute a new baseline. A fingerprint cannot identify which values changed or how many after expiry. Retain the original under appropriate controls if investigation or exact replay is required.
- These checks do not register an experiment, establish source provenance or estimate effects. For a new prospective experiment, agree on the analysis before looking at outcomes. Use the [registered notebook workflow](NOTEBOOK.md) for a reproducible statistical review.
