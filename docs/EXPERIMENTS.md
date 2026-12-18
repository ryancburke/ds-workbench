# Reviewing a fixed-horizon experiment

Use this workflow for one prespecified outcome per independent unit in a two-arm randomised experiment. The contrast is treated minus control. The [worked notebook](../examples/experiment_review.ipynb) and [CSV walkthrough](../README.md#run-a-first-review) use the same synthetic checkout experiment. Both show a valid estimate and a broken export.

**What to keep.** A complete registered review includes a [receipt](#keep-a-handoff-receipt) automatically. Save the JSON report and record its receipt digest independently. Keep the original export for exact replay. Follow [the limits](#read-the-result) even if the data match. If someone uses a different analysis, [record the departure](#record-a-departure).

## Before looking at outcomes

For staggered assignment times and repeated exports, [register timed follow-up](FOLLOW_UP.md) before the first delivery. The single-export API below takes a descriptive outcome window and relies on the analyst to confirm that it has elapsed.

1. Record the hypothesis, randomisation unit, population, allocation probabilities, outcome definition and window, analysis date, exclusion policy, decision threshold and guardrails. Use a dated, independently controlled record. Keep deviations visible. See the [Center for Open Science guide to preregistration](https://www.cos.io/initiatives/prereg).
2. Once assignment closes, obtain the two-column log from the randomisation system. Validate eligibility and identity resolution. Bind the plan to this log before inspecting outcomes. Never reconstruct the log from the table being tested. The software cannot establish independence, authorship, timing or the quality of randomisation.
3. Build the analysis table from **all assigned units**. Left join the outcome. Include non-adopters and retain missing outcomes. Encode a true zero only when instrumentation and follow-up establish that no event occurred. Verify complete follow-up and the stated time window separately.
4. Use `outcome_type="binary"` for observed 0/1 indicators or `"continuous"` for a numeric mean. For binary outcomes, 0.01 denotes one percentage point. Define the treated label, planned treatment share and optional minimum **increase** in absolute outcome units. For lower-is-better metrics, omit the improvement threshold and review the signed interval.

## Register and review in Python

Import the experiment functions by name. A wildcard import also loads optional assistant modules that the base installation omits. Comparison results are dictionaries. Read fields with `comparison["moved_units"]` or `comparison["order_changed"]`.

```python
from ds_workbench import (
    archive_review, protocol_digest, receipt_digest, register_experiment, review_registered_experiment,
)

# log contains exactly user_id and variant. No outcome values enter registration.
protocol = register_experiment(
    log, experiment_id="checkout", assignment_snapshot="log-v1", outcome_window="30 days",
    unit="user_id", treatment="variant", treated_value="B",
    expected_treated_share=0.5, expected_units=2000,
    outcome="revenue_30d", outcome_type="continuous", minimum_effect=1.0,
)
pinned = protocol_digest(protocol)
print(pinned)  # Preserve separately with the design before viewing outcomes.
```

The versioned protocol is a JSON-compatible dictionary. Record it with the original design. The digest covers the plan, control and treated labels, and a SHA-256 fingerprint of sorted unit/arm pairs. Label types matter. Log row order and index do not. Units must be unique, complete strings or integers of one type. Arm labels may also be boolean. Whitespace around a key, mixed types, floating IDs and duplicate units are rejected. Only the digest of the mapping appears in the protocol. For example, for a two-column log read with text keys and arms the assignment fingerprint is calculated as follows.

```python
import hashlib
import json

pairs = sorted(zip(log["user_id"], log["variant"]))
encoded = json.dumps(pairs, ensure_ascii=True, separators=(",", ":"), allow_nan=False).encode("ascii")
assert hashlib.sha256(encoded).hexdigest() == protocol["assignments_sha256"]
```

The check covers the mapping, so the CSV file's own byte checksum will generally differ. Keep the separately retained protocol digest for review.

At review time retrieve the original log and the previously recorded digest. Do not recalculate the digest from an untrusted protocol. A colleague who can replace both can construct another consistent review.

```python
result = review_registered_experiment(
    frame, assignments=log, protocol=protocol, protocol_sha256=pinned, snapshot="demo-v1",
)
if "error" in result:
    raise ValueError(result["error"])
path = archive_review(result, "review-history")
if result["handoff"]["status"] == "issued":
    print("Record this receipt digest independently", receipt_digest(result))
if result["verdict"] != "valid":
    print(result["summary"], result["next_steps"])
else:
    print(result["estimate"], result.get("practical_effect"))
result
```

Use `print(result)` for a plain-text summary outside a notebook. A changed assignment log, missing or additional participants, and per-unit treatment conflicts stop the review before estimation. A held review with `counts_scope="supplied_tables_only"` describes differences between the supplied tables only. Even zero differences cannot establish agreement with the registered roster when the log has changed. See [assignment diagnostics](#diagnose-a-rejected-export) for duplicate IDs and other input errors.

The notebook runs locally. Only the explicit archive call above writes a file. Identical runs reuse their file. Changed inputs, disclosures, results or software produce separate files named by the SHA-256 of their canonical JSON, excluding the digest field. The archive refuses to overwrite a changed entry. Retain digests and timestamps outside this local directory. Someone with local write access could edit or delete the archive.

## Read the result

The statistical `verdict`, `decision_use` and `handoff.status` answer different questions. Read the `limitations` and `findings` before using any numbers. A valid estimate can still have an override or no verified assignments.

| Decision use | How to proceed |
|---|---|
| `withheld` | No primary estimate. Resolve the specific finding. Never silently drop blank rows or convert them to zero. |
| `caution` | The interval and exact test disagree. Withhold directional claims. |
| `override_review` | An analyst declared separate work. Review the departure before decision use. |
| `exploratory` | The software did not verify assignments. Do not use for session decisions. |
| `review_only` | Evaluate the interval, practical target, design and guardrails. No automatic rollout approval. |

With an explicit binary target, Workbench checks the interval again under each feasible single event recoding until one changes the target assessment. The optional `evidence.one_event_sensitivity` gives one hypothetical example at fixed sample sizes. This diagnostic leaves the primary counts, interval, exact test and verdict unchanged. For skewed or concentrated continuous outcomes, inspect the pooled diagnostics even in balanced arms. Automated checks cannot identify unrecorded dependencies, repeated looks or inappropriate business assumptions.

## Record a departure

If a colleague used a different analysis, disclose the action and why it was taken. Keep external estimates separate. Use the original data and protocol. For example, on a fresh output path add these flags to the original review command.

```bash
--override-action "Analyst reported a buyer-only mean separately" \
--override-reason "Finance questioned whether zero spends were tracked"
```

In Python pass `override={"action": "Reported buyer-only mean separately", "reason": "Finance questioned zero spend"}` to either review function. Use non-sensitive, single-line text up to 500 characters per field. Save a distinct report for each change. Retain both versions and their independent digests. A declaration preserves every original finding and estimate, cannot change the design and blocks automated decision support and ROI. In a withheld or caution review the original status takes precedence. Check `override` even then.

The default `override` is null. Workbench cannot observe work done outside the call. A disclosure records a statement. Replaying a review copies the statement without running that separate analysis. With a receipt, add `--receipt-sha256 "$receipt_pin"` to `--check` to authenticate the report against the independently retained digest. If no receipt could be issued, compare the report's `review_sha256` to a trusted record separately and check the original files. No local digest establishes authorship.

## Files and replay

[Run the example](../README.md#run-a-first-review) in a directory with unused output paths. The `ds-register` command writes protocol JSON and prints its digest. `ds-review` requires the protocol, a separately retained digest, a two-column log and an outcome snapshot identifier for registered reviews. It rejects design overrides. Each CSV must have a unique UTF-8 header and one row per unit. IDs and assignment labels are text, including leading zeroes and labels such as `NA`. Empty outcomes, `NA`, `NaN` and `null` are missing. HTML requires no scripts or network connection.

A colleague can reproduce a JSON report, including a history entry, from the two input files and the original protocol digest.

```bash
.venv/bin/ds-review checkout.csv --assignments assignments.csv \
  --protocol-sha256 "$digest" --check review.json
```

| Exit | Meaning | Response |
|---|---|---|
| 0 | All implemented checks passed | Check scope, assumptions and practical importance. Exploratory reviews can also exit 0. |
| 1 | Withheld, caution or analyst override | Inspect the findings and disclosure. Replay preserves this exit code on an exact match. |
| 2 | Invalid input, protocol or file problem | Check the design record, source formats and output paths. |
| 3 | Replay mismatch | Compare source snapshots, analysis parameters and software versions. |

For an exact replay, stdout includes the saved verdict and review fingerprint. The review summary appears on stderr, including when a withheld result reproduces exactly. If replay differs, the diagnostic names relevant fields without printing input rows or numerical estimates. Reconcile the source change before reviewing a replacement report. Retain the old report separately.

Replay recomputes every field including runtime versions. Preserve the environment and inputs. The outcome fingerprint covers the three analysis columns, their types and pandas row hashes, including index and order. To replay a notebook result from CSV, preserve the same column types and index as the reader. The demo uses pandas `string` for IDs and arms and `Float64` for revenue. A session separately tracks the full bound frame and supplied log. In-place changes invalidate earlier decisions.

## Compare two exports

Use `--compare` to investigate a changed delivery from a closed window. Retain the old export independently. Both inputs must contain the complete registered roster. The comparison validates the retained protocol and log, matches assignments and compares numeric outcomes by unit. It prints aggregate JSON and writes no files.

```bash
.venv/bin/ds-review latest.csv --compare original.csv \
  --assignments assignments.csv --protocol protocol.json --protocol-sha256 "$digest"
```

| Status | Exit | Meaning |
|---|---:|---|
| same | 0 | All registered values and row positions match. Verify any saved report separately. |
| reordered | 3 | Values agree by unit. Row positions changed. Preserve the old report and verify a separately named snapshot. |
| changed | 3 | At least one value differs by unit, even if the group averages match. Reconcile the export before using the conclusion. |
| invalid | 2 | Check the pinned protocol, assignment log, both rosters and all outcomes. Never reuse a result on an invalid delivery. |

For valid inputs, `changed_outcomes` counts units whose numeric value changed and `moved_units` counts units in a different row position. An outcome change takes precedence over row movement. Headers can be reordered and unrelated columns can change. IDs and arms are literal strings. Outcomes are compared as decimal numbers, so 12.30 and 12.3 agree. Missing, malformed and non-finite outcomes stop the comparison.

```python
from ds_workbench import compare_registered_exports

comparison = compare_registered_exports(
    original, latest, assignments=log, protocol=protocol, protocol_sha256=pinned,
)
print(comparison)
```

Read complete frames with `pd.read_csv(path, dtype="string", keep_default_na=False)` to preserve literal labels and precision. Python raises ValueError on invalid inputs. DataFrame index labels are ignored by this comparison. Strict replay still checks the full saved report, including versions, analysis types, index and row order. A match between two exports says nothing about the independence of assigned units, the correctness of the original analysis or whether a rollout is justified.

## Keep a handoff receipt

A registered review automatically binds the assignment-checked outcomes and row sequence to the report. Keep the original export, report, plan, assignment log and software environment for exact replay. The receipt adds a way to compare later deliveries even when the original CSV is no longer available.

```bash
receipt_pin=$(.venv/bin/ds-review original.csv --protocol protocol.json \
  --assignments assignments.csv --protocol-sha256 "$digest" --snapshot day28 \
  --json report.json)
```

Record the printed SHA-256 digest in a separately controlled register at issuance. With `--json`, stdout carries only the receipt digest if issued. Without it, stdout carries JSON and stderr includes the digest. The digest covers the canonical receipt, including the review digest. It differs from both a file checksum and `review_sha256`. Preserve the plan digest independently at registration. Record the ticket, snapshot, analyst and date alongside the pins. Transfer the unchanged JSON report and instructions. Arrange authorised access to the assignment log separately.

For older workflows, `--receipt receipt.json` also exports the detached v1 receipt. Python's `review_registered_handoff` still returns the report and detached receipt. Use `--compare-receipt receipt.json --report report.json` with the same independent pins to check a detached pair, including pairs created with v0.3.0a1.

The report status still controls the review exit code. Exit 1 can accompany a receipt for a statistical caution or distribution hold. Missing outcomes or a failed roster reconciliation leave a held report and **no receipt or digest**. An invalid command or input exits 2. Keep any existing files intact and choose fresh output paths. Check the exit code and the issued digest before transfer.

### Compare without the original

Retrieve both trusted digests independently. Never recompute the expected pin from a file being checked. If either is lost, record the comparison as unverified. The saved report contains the original plan.

```bash
.venv/bin/ds-review latest.csv --compare-receipt report.json \
  --receipt-sha256 "$receipt_pin" \
  --assignments assignments.csv --protocol-sha256 "$digest"
```

| Status | Exit | Evidence |
|---|---:|---|
| same | 0 | Both fingerprints match. A previous hold still applies. |
| order | 3 | Unit sequence differs. Each unit retains its numeric outcome. |
| values | 3 | At least one unit's numeric outcome differs. Order matches. |
| values_and_order | 3 | Both components differ. |
| invalid | 2 | Evidence is insufficient. Check the digests, files and roster. |

The command verifies the recorded report and registered assignment mapping. It compares two whole-dataset fingerprints, one for ordered units and one for the mapping of unit to decimal outcome. It ignores unrelated fields, column order and insignificant decimal zeros. A receipt contains no individual records or per-unit hashes. Keep it under access controls. Someone who can replace both receipt and independent digest can defeat the check.

### In a notebook

Use the same pinned protocol and independent assignment log. Retain the report for the recipient and store the receipt digest independently at issuance.

```python
import json
from pathlib import Path
import pandas as pd
from ds_workbench import review_registered_experiment, receipt_digest, compare_handoff_receipt

def read_export(path):
    return pd.read_csv(path, dtype="string", keep_default_na=False)

log = read_export("assignments.csv")
report = review_registered_experiment(
    read_export("original.csv"), assignments=log, protocol=protocol,
    protocol_sha256=pinned, snapshot="day28",
)
if "error" in report:
    raise ValueError(report["error"])
with Path("report.json").open("x") as stream:
    json.dump(report, stream, allow_nan=False)
if report["handoff"]["status"] == "issued":
    print(receipt_digest(report))
```

The recipient supplies the separately retained `receipt_pin` and `pinned`, with the original assignment log.

```python
comparison = compare_handoff_receipt(
    read_export("latest.csv"), assignments=log, protocol_sha256=pinned,
    report=json.loads(Path("report.json").read_text()),
    receipt_sha256=receipt_pin,
)
print(comparison)
```

The Python comparison raises `ValueError` on invalid evidence. Preserve decimal text when loading CSVs. A numeric DataFrame can only retain its in-memory precision. The receipt cannot recover a missing file, count changed records, establish which version was correct or reproduce a historical analysis. If the original is available, use [direct comparison](#compare-two-exports) for counts and `--check` for full replay. Reconcile any difference with the source owner and review a replacement under a new snapshot.

See the [prospective handoffs](PROSPECTIVE_HANDOFFS.md) and [earlier exploratory study](HANDOFF_STUDY.md). Use the original release and dependency versions to replay reports created with an older Workbench.

## Diagnose a rejected export

A repeated account can hide a missing account even when the total row count is correct. Two swapped labels can preserve the entire arm split. Inspect the assignments before interpreting any outcomes. Keep IDs literal, including leading zeros.

Both comparison commands return JSON with `status="invalid"` and exit 2 on invalid inputs. Assignment failures include a safe `summary` and `diagnostics`. Python raises `AssignmentError`, a subclass of `ValueError`. The `source` is `assignment_log`, `original`, `replacement` or `export` (new analysis). Direct comparison reports the first failing input. An absent count is unknown.

| Field | What Workbench counted |
|---|---|
| `missing_units` | Registered IDs absent from the delivery |
| `unexpected_units` | Distinct delivered IDs outside the registered roster |
| `duplicate_units` | Distinct IDs present more than once, including unexpected IDs |
| `duplicate_rows` | Rows beyond the first for each ID. Three copies add two extra rows. |
| `conflicting_arms` | Repeated IDs with more than one arm label |
| `wrong_arm` | Registered IDs with at least one label different from the log, counted once each |

These counts overlap. A repeated registered ID in both arms contributes to both `conflicting_arms` and `wrong_arm`. Workbench never chooses one copy. Check the export join, cohort filters and variant mapping. Request a corrected delivery. A duplicate in the independent log can be described within that log, but no comparison against it is justified. Malformed IDs or labels can prevent counting altogether.

### Check shared evidence before a batch

When the earlier export is gone, verify the saved evidence and roster once before processing any replacements. Use the same `log`, `report`, `pinned` and `receipt_pin` as above. No placeholder revenues are needed. Both verification functions return `None` on success and raise `ValueError` on failure. If this step fails, stop and mark the batch unverified.

```python
from ds_workbench import AssignmentError, compare_handoff_receipt, verify_handoff_receipt

shared = dict(assignments=log, report=report, protocol_sha256=pinned, receipt_sha256=receipt_pin)
verify_handoff_receipt(**shared)

for path in deliveries:
    try:
        comparison = compare_handoff_receipt(read_export(path), **shared)
    except AssignmentError as exc:
        if exc.diagnostics["source"] != "replacement":
            raise
        print(path, exc.as_invalid())
        continue
    print(path, comparison)
```

With the earlier export available, use `from ds_workbench import verify_registered_export`, then `verify_registered_export(original, assignments=log, protocol=protocol, protocol_sha256=pinned)`. This checks the plan, assignment log, original roster and outcome format. The plan pin cannot establish whether the original revenues are correct.

Each comparison rechecks the shared inputs. The example handles each rejected replacement separately. Other errors, including untrusted pins, propagate. A rejected comparison makes no claim about changed outcomes or order. A receipt cannot identify individual outcome edits.

For a new registered review, a duplicate ID is an input error. Read `result["error"]` and `result.get("diagnostics")` before using report fields. A well-formed export with missing, unexpected or wrongly assigned units still produces a withheld review with counts in `result["evidence"]["reconciliation"]`. Neither case issues a receipt.

## Migrating from the v0.2 alpha

`review_experiment` and the inline CLI design flags remain exploratory. A `valid` verdict describes the implemented statistical checks. `evidence.assignment_status` remains `unverified`. A matching count cannot establish membership. Reproduce archived v0.2 reports with [their original version](https://github.com/ryancburke/ds-workbench/tree/v0.2.0a1) and original dependencies.

For a workflow session, first use `session.confirm_spec(protocol_sha256=pinned)` to associate the registered design with a question you have checked. Confirm that the metric, unit, contrast and population answer that question. Complete the required quality checks and pass `session=session` to `review_registered_experiment` on the same DataFrame. Without a matching protocol, reconciliation evidence and valid review, `session.decide()` withholds decision support and ROI. An explicit session can persist results locally. Optional assistant skills have separate dependencies and can make provider calls.

## What the review checks

* **Allocation.** Against the planned split, the review uses Pearson's chi-square statistic with one degree of freedom, switching to a two-sided exact binomial test if an expected count is below five. A p-value below 0.001 triggers an investigation. This is a conservative product setting. Passing cannot validate randomisation. See the [Microsoft study of sample-ratio mismatch](https://www.microsoft.com/en-us/research/publication/diagnosing-sample-ratio-mismatch-in-online-controlled-experiments-a-taxonomy-and-rules-of-thumb-for-practitioners/).
* **Completeness.** Missing outcomes, a roster count mismatch or an allocation alert withhold the effect. Do not repair these by dropping cases. Investigate instrumentation and follow-up. Blank assignments, duplicate unit IDs, invalid numbers and insufficient variation produce input errors.
* **Continuous outcome.** The contrast is treated mean minus control mean. Unequal arm variances are allowed. The two-sided 95% interval and test use Welch–Satterthwaite degrees of freedom. Compare with [SciPy's independent samples t-test](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.ttest_ind.html) using `equal_var=False`. Small samples and heavy tails can make this approximation poor. Inspect distributions and outlier handling before acting.
* **Unequal groups with sparse or skewed outcomes.** For continuous metrics, v0.3.0.dev2 withholds the estimate when the planned or observed allocation is at least 2:1 and either of two conditions holds. The first is a strict majority at one value with fewer than 20 expected departures from it in the smaller arm, calculated as the smaller arm count times the pooled nonmodal fraction. The second is absolute pooled skewness of at least 1, using the third central moment divided by the second central moment to the power 1.5. Both use the pooled distribution without conditioning on each participant's label. These are conservative restrictions chosen after [calibration failures](SCIENTIFIC_VALIDATION.md). They can withhold useful reviews and cannot identify every unsafe design. Plan a design-specific analysis with a statistician. Keep the original metric and all assignments. Earlier continuous reports must be rerun before session decision use.
* **Binary outcome.** The effect is the absolute risk difference. The interval combines Wilson limits using [Newcombe's method 10](https://pubmed.ncbi.nlm.nih.gov/9595617/). The separate [two-sided Fisher exact test](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.fisher_exact.html) conditions on margins. It can be very conservative with sparse events. The descriptive standard error can be zero at a boundary. The interval and test do not use that standard error. When the test and interval disagree at 5%, the review returns caution and withholds a directional decision.
* **Practical importance.** An interval entirely at or above the minimum clears it. An upper bound below the minimum rules out that size of improvement under the stated assumptions. Otherwise practical benefit remains uncertain. A result compatible with zero leaves equivalence unresolved.

## Where to stop

This release assumes independent randomised units, correct assignment, complete ascertainment and one fixed analysis horizon. Stop for clustered or paired randomisation, repeated looks, multiple arms or primary hypotheses, user-level ratios with changing denominators, interference, missing-data modelling, non-inferiority or adaptive allocation. Choose a design-specific analysis with a statistician. A passing review does not authorise a rollout.

Exploratory regression, CUPED, IPW and difference-in-differences remain separate notebook tools. The regression implementation uses one scaled singular-value decomposition for the coefficient and robust covariance, and rejects deficient designs. See [statsmodels on ill-conditioned regressors](https://www.statsmodels.org/stable/pitfalls.html). A failed pre-trend diagnostic blocks causal interpretation. Passing that diagnostic cannot establish parallel trends.

## Evidence handling

The report includes names, labels, aggregate statistics, software versions, a data fingerprint and the supplied snapshot identifier. Use non-sensitive labels and store reports according to your data policy. The assistant features can send metadata, statistical summaries and user-provided context to configured providers. Removing raw category labels reduces exposure, while small groups or unusual numeric values can still be sensitive. Session files are local JSON. They have no built-in access controls, retention policy or multi-user transaction guarantees. Keep the dashboard on a trusted local machine for this alpha.
