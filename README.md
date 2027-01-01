# DS Workbench

**Local notebook checks and experiment review · v0.5.0.dev24** · [Latest tagged alpha](https://github.com/ryancburke/ds-workbench/tree/v0.4.0a1)

## Check the data in your notebook

Install this checkout in your Python 3.11+ notebook environment with `python -m pip install .`. In Jupyter, use `%pip install /path/to/ds-workbench` and restart the kernel. These checks use the DataFrames already in memory. They run locally without a model, account or API key.

```python
import ds_workbench as ds

ds.check_quality(df)                                      # Missing values, duplicates, unusual values
ds.check_join(orders, customers, on="customer_id", how="left")
ds.check_leakage(train, target="churned")                 # Features to investigate before training
```

Run any one of the three lines in its own cell. **[Try all three with sample data](examples/data_checks.ipynb)** or run `ds.preview("join")`. Type `ds.check_` and press Tab to discover the checks. Use `ds.start()` for a reminder.

| What you want to check | How to use the result |
|---|---|
| One row per order | `ds.check_quality(orders, key="order_id").findings` lists repeated or missing IDs and other concerns, with suggested next steps. |
| What a merge would do | `ds.check_join(a, b, on=["store", "day"]).table` shows coverage for each side without expanding the join. The default matches pandas null keys. Pass `semantics="sql"` to leave nulls unmatched. |
| Whether a feature might reveal the target | `train.pipe(ds.check_leakage, target="churned").table` shows scores and marks unscored features. Confirm when each feature becomes available. Statistical signals alone cannot establish leakage. |

Every result has `.findings`, `.table` and `.explain()`. No rows or columns are changed. See [coverage and limits](docs/PANDAS.md#check-a-dataframe-before-analysis) or the [optional model-assisted skills](#using-the-skills-in-a-notebook).

## Review a randomized experiment

A balanced A/B test can still have every treatment label reversed. DS Workbench compares each participant and assignment against an independent log before it estimates a treatment effect. It reports uncertainty, flags missing follow-up and lets a colleague reproduce the review offline.

**Received a report?** [Download the offline reader](ds_workbench/reader.html) using GitHub’s **Download raw file** button. Double-click the saved HTML, then choose the report JSON or explore the built-in sample. No installation, account or code needed. Get the reader from this project and the protected records through an independent channel. [What the reader can check](docs/READER.md)

The first screen shows which assignments matched and whether a hold was recorded. For eligible money reports, see the gross result and both net scenarios together. **Low − floor** shows how far each lower confidence limit clears or misses its own requirement.

**[Start an experiment review](examples/easy_handoff.ipynb)** · [Quick guide](docs/NOTEBOOK.md) · [Command line](#run-a-first-review)

The workflow supports a two-arm randomized experiment with one prespecified outcome at a fixed horizon.

**See a check before you use it.** Run `import ds_workbench as ds` and `ds.preview()` in a notebook. Try `ds.preview("roster")` for a broken join or `ds.preview("review")` for a confidence interval. Examples use synthetic data in memory. Use `.table` on either the example or your own result. Expand **How was this calculated?** or call `.explain()` for the steps, values and rules in pandas.

[Inspect the numbers in a worked notebook](examples/inspect_checks.ipynb) · [See exactly what a handoff checks](docs/INSPECTION.md)

**Already working in pandas?** Add a check before your existing aggregation. Here `schedule` is the independent assignment table indexed by `store`. Its `offer` column holds the expected arm. The delivery can use a `store` column or named index.

```python
import ds_workbench as ds

check = ds.checks(unit="store", treatment="arm", assigned_treatment="offer")
(df.pipe(check.guard, schedule, metric="net_cents")
   .groupby("arm")["net_cents"].sum())
```

A missing store, duplicate, unexpected store or wrong arm stops the calculation. Specifying `metric` also stops a missing, nonnumeric or infinite amount before pandas sums it. To inspect the roster counts alone, run `print(check(df, schedule))`.

**Repeat a whole dashboard review without the old notebook.** Save the check, version-specific approval rules and calculation together. Supply the new data and register when you rerun it.

```python
weekly = check.review(approvals={"owner": "signed"}, sum_by_arm="net_cents")
weekly.save("review.md")

# In a new notebook
import ds_workbench as ds
weekly = ds.open_review("review.md")
report = weekly({"draft": draft, "latest": latest}, schedule, records, current="latest")
report  # Inspect every version. Only a passing latest file supplies totals.
```

Read `report.approvals` for the required and observed statuses. In `report.table`, `passed` covers the roster, timing and approval rules. Check `metric_status` separately. An unselected file's metric is unchecked.

[Try the worked notebook](examples/portable_review.ipynb) · [See the required inputs and limits](docs/PANDAS.md#how-do-i-keep-the-entire-dashboard-review)

**Already checked a similar file?** Open the previous notebook without running its cells. No advance export is needed for a literal `ds.checks(...)` definition.

```python
past = ds.open_checks("previous.ipynb")
print(past)                       # Review names, cell numbers and requirements
check = past.use(unit="outlet")   # For a single definition, change only the ID
```

[Try the two-notebook example](examples/reopen_checks.ipynb) to change a deadline, add a second approval and compare releases. Use fresh data, cutoffs and approvals every time. [See which definitions can be reopened](docs/PANDAS.md#how-do-i-reuse-a-check-from-another-notebook).

[Run the pandas notebook](examples/pandas_checks.ipynb) · [Check a replacement after the source expires](docs/PANDAS.md#what-if-the-original-is-gone)

In a blank notebook, start with the independent assignment log. You can also run `ds.start()` without any data.

```python
import ds_workbench as ds

work = ds.start("allocation.csv")  # Or use a DataFrame
work
```

With a timestamped log, the notebook shows how to check a dashboard without looking at outcomes. With a two-column log, choose a new plan, a saved plan or a colleague’s report. Workbench keeps a local copy of the assignments in memory. Start again to use a new version of the log. `dir(ds)` lists notebook and pandas actions. Use `dir(ds.advanced)` for the lower-level functions. All existing direct imports still work.

Once you have [recorded the plan](docs/NOTEBOOK.md) against the independent assignment log, review the complete export and hand it off in one step.

```python
result = trial.review("close.csv", snapshot="close-v1")
result.export("review.json")
```

Send just the JSON. Workbench keeps the verification codes in the separate records location you selected. Your colleague can check a replacement after the original expires.

```python
import ds_workbench as ds

saved = ds.open_handoff("review.json", assignments="ledger.csv", records=trusted_records)
saved.compare("rebuild.csv")
```

Get the ledger and trusted records independently. Use `saved.compare_pair("north.csv", "south.csv")` to count differences between two rebuilds. Use `saved.recalculate()` to check eligible Welch calculations from saved group statistics. Only `saved.replay("close.csv")` checks the entire calculation against the original data. All checks preserve scientific holds.

**Is today's dashboard complete?** [Check delivery](docs/NOTEBOOK.md#can-i-review-an-incomplete-delivery) to see missing or repeated units, wrong assignments and the source coverage still needed for each arm. See the [blank notebook comparison](benchmarks/first_use/README.md) with a reusable Python alternative and the [earlier notebook sessions](benchmarks/notebook_choice/README.md).

**Data arriving in stages?** [Track follow-up and revisions](docs/FOLLOW_UP.md) by assignment time and the source's completeness guarantee. Check each delivery, perform one fixed-horizon review and flag corrections even after the earlier CSV expires. Try `.venv/bin/python examples/follow_up.py` with the installed package.

**The totals match but outcomes changed?** [Investigate a revision](docs/REVISIONS.md) against the reviewed export and the previous delivery. Register the metric unit and precision up front. Run `.venv/bin/python examples/investigate_revision.py --out dist/renewals` and compare the three HTML reports.

**Conflicting exports or reviewers?** [Resolve a source dispute](docs/RESOLUTION.md) with an owner declaration and independent reviews bound to the exact export. See when the original result must be retired and when its existing limitations still apply. Try `.venv/bin/python examples/resolve_revision.py --out dist/billing`.

**An objection returns after sign-off?** [Collect signed evidence across rounds](docs/EVIDENCE.md) and check it against an independent receipt register. Install `.venv/bin/python -m pip install '.[evidence]'` and try `.venv/bin/python examples/collect_evidence.py --out dist/rounds`. A later vote cannot silently erase a recorded objection.

**Can I rely on this agreement after replacing my laptop?** [Enroll or recover a reader](docs/FRESHNESS.md) with a current position digest obtained separately from an independent registrar. The publisher, witness and registrar must agree on every live read. Try `.venv/bin/python examples/fresh_register.py --out dist/live-example` with the evidence extra installed.

The [previous two-service study](benchmarks/freshness/README.md) exposed a rollback on first use. Protect the registrar and its backups separately from the other services. If every record of a later objection disappears, the software cannot detect it. Routine CSV analysis and local snapshot replay need no live services.

## Run a first review

In a fresh checkout, install the package, generate two synthetic snapshots and a deliberately broken export, then save the design and review.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install .
.venv/bin/python examples/experiment_review.py
digest=$(.venv/bin/ds-register assignments.csv --experiment-id checkout --assignment-snapshot log-v1 \
  --outcome-window "30 days" --unit user_id --treatment variant --treated-value B \
  --expected-treated-share 0.5 --expected-units 2000 --outcome revenue_30d \
  --outcome-type continuous --minimum-effect 1 --json protocol.json)
receipt_pin=$(.venv/bin/ds-review checkout.csv --protocol protocol.json --protocol-sha256 "$digest" \
  --assignments assignments.csv --snapshot demo-v1 --json review.json --html review.html --history review-history)
printf '%s\n' "$receipt_pin"
.venv/bin/ds-review checkout.csv --assignments assignments.csv --protocol-sha256 "$digest" \
  --check review.json --receipt-sha256 "$receipt_pin"
```

The registered JSON includes a receipt by default when every assignment matches and every outcome is present. Store the plan digest and receipt digest independently at their respective times of issue. Transfer the JSON and arrange access to the assignment log. A colleague can [check a replacement](docs/EXPERIMENTS.md#keep-a-handoff-receipt) after expiry. Keep the original data and environment for exact replay. A matching receipt preserves any statistical hold.

**Which digest goes where?** Save the `ds-register` output for `--protocol-sha256`. Save the `ds-review --json` output for `--receipt-sha256`. In Python, get the second value with `receipt_digest(report)` at issuance when `report["handoff"]["status"] == "issued"`. The `review_sha256` inside the JSON identifies the report. It cannot serve as the independent receipt digest. Never create an expected digest from the file being checked.

Read **Limits on interpretation** before using the estimate. A [declared override](docs/EXPERIMENTS.md#record-a-departure) keeps the original analysis visible, explains the separate action and puts decision support and ROI on hold.

Open `review.html`. The estimated increase is **1.80 per user**. The 95% interval of **0.93 to 2.68** includes the minimum worthwhile improvement of 1.00. The result supports an increase and leaves the business case unresolved.

Now try the broken export in the same shell.

```bash
.venv/bin/ds-review swapped.csv --protocol protocol.json --protocol-sha256 "$digest" \
  --assignments assignments.csv --snapshot reversed-labels --json blocked.json --html blocked.html
```

This command exits with **1**. Open `blocked.html` to see why the review withheld the estimate. The count and split are unchanged, but all 2,000 labels conflict with the log.

When a replacement fails validation, [inspect the assignment diagnostics](docs/EXPERIMENTS.md#diagnose-a-rejected-export). Workbench distinguishes missing and unexpected accounts, repeated IDs and wrong treatment assignments. It reports aggregate counts without listing individual IDs. A failed check blocks comparison.

**For real work**, fix the design ahead of time. Bind the independent assignment log before viewing outcomes and keep the digest in a separately controlled, dated record. The shell variable here is only for the demonstration. The software cannot establish when a plan was written, who generated the log or whether an outcome window has matured.

**Scientific scope.** In simulations with no true effect, an 8:1 experiment with rare positive revenue gave false directional claims in 24.4% of trials. The current build withholds this analysis. Read the [independent R comparison and calibration results](docs/SCIENTIFIC_VALIDATION.md) before interpreting a review. The [matched persona study](docs/RELEASE_PERSONAS.md) found that a same-arm swap survived aggregate checks. Workbench can [compare exports by unit](docs/EXPERIMENTS.md#compare-two-exports). Human validation is still pending.

**Can a colleague reproduce the review?** In the [prospective handoff study](docs/PROSPECTIVE_HANDOFFS.md), each scientist issued receipts during the original reviews. With the original exports gone, recipients could distinguish value edits from reordered rows. Recover the historical files for exact replay or a count of the changes.

The [public field study](docs/PUBLIC_FIELD_STUDY.md) compared first-time use with ordinary Python on email, fundraising and callback experiments. All four recipients caught a customer-level change that left the group means intact. The study distinguishes checking saved evidence from recomputing a result.

In the [follow-up with default receipts](docs/DEFAULT_HANDOFFS.md), both groups identified all nine replacement files after losing the author's script as well as the original data. Both Workbench authors used the same receipt format. Both Python authors built their own.

The [human handoff pilot](examples/handoff_pilot/README.md) pairs four authors with four reviewers. Each scientist tries ordinary Python and Python with Workbench. The pilot measures time to a correct explanation, missed changes and the effort required from both people. Human sessions are pending. A [model rehearsal of the pilot](docs/PEER_REHEARSAL.md) found that reviewers could reproduce the estimate yet leave the reason for rejecting a file unclear.

**Pilot facilitators** should continue using the frozen 0.3.0a2.dev0 kit and its original wheel. The [v0.4 staged comparison](benchmarks/maturity/README.md) is separate. To rebuild the human kit use the [frozen revision](https://github.com/ryancburke/ds-workbench/tree/63617710d32bb5c79f4a792819fbebaa0229a271/examples/handoff_pilot).

In the separate [assignment diagnostics exercise](benchmarks/assignment_diagnostics/README.md), fresh model reviewers got every case right with both toolkits. The latest Workbench scripts used a median of 32 nonblank lines versus 61 for ordinary Python. Script length does not measure human effort.

Before every tag, run the [matched author sessions](benchmarks/release_personas/README.md) and [cross-scientist handoffs](benchmarks/handoffs/README.md) with the tested wheel. Commit both evidence records.

See [Python usage, replay and assumptions](docs/EXPERIMENTS.md), [validation evidence](docs/VALIDATION.md) and [pilot criteria](ROADMAP.md).

## Explore a single table in Python

Without an independent assignment log, use `review_experiment` for exploration. It cannot issue a receipt or support a session decision or ROI calculation. This example uses the generated checkout file. A withheld effect has **no estimate field**. Check the result before reading it, including on a registered review.

```python
import pandas as pd
from ds_workbench import review_experiment

data = pd.read_csv("checkout.csv", dtype={"user_id": "string"})
report = review_experiment(
    data, unit="user_id", treatment="variant", treated_value="B",
    outcome="revenue_30d", outcome_type="continuous", expected_treated_share=0.5,
    minimum_effect=1,
)
if "error" in report:
    raise ValueError(report["error"])
print(report)  # includes the reasons for any hold and the limits on interpretation
if report["verdict"] == "valid" and report["override"] is None:
    print(report["estimate"]["effect"])
```

## Optional model-assisted tools and local dashboard

The existing skills cover exploratory analysis, quality, leakage, joins, causal diagnostics, feature and model suggestions, and catalog discovery. These tools are experimental. A model's interpretation requires review. The dashboard, collaboration files and catalog connector have only been exercised locally with synthetic data or test doubles for this release. For notebook-only assistant dependencies use `pip install '.[assistant]'` in your isolated environment.

The dashboard runs from the source checkout. Model-backed skills require an approved provider and may incur costs.

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env        # then set ANTHROPIC_API_KEY in .env
.venv/bin/python app.py     # http://localhost:8050
```

With `LOCAL_DEV_MODE=true` the dashboard uses built-in synthetic datasets. Unknown names fail explicitly. The table readers in real mode use the Unity Catalog adapter and require fully qualified names, credentials and a non-empty allow-list. Keep real inputs out of the dashboard until identity, retention and provider policies are reviewed.

## Try it without an API key

`ds_workbench.core` holds the deterministic checks the skills are built on. It needs no API
key, network or Databricks connection. The synthetic generators in this snippet use the source checkout with `requirements.txt` installed.

```python
import pandas as pd
import databricks_client as dc                      # synthetic datasets, no Databricks needed
from ds_workbench.core import join_stats, leakage_profile
from ds_workbench.core import causal_stats as cs

# 1. Leakage scan: which columns separate the target too well to be true?
df = dc._gen_subscription_churn()
profile = leakage_profile(df, target_col="churned")["features"]
suspects = {col: f for col, f in profile.items()
            if f.get("single_feature_auc", 0) >= 0.97 or f.get("single_class_values")}
for col, f in suspects.items():
    print(col, "AUC", f.get("single_feature_auc"), f.get("single_class_values", ""))

# 2. Join check: exact rows, fan-out and data loss, without running the join
orders, customers, key = dc.load_join_scenario("orders_customers_fanout")
s = join_stats(orders, customers, [key])
print(s["verdict"], s["verdict_reasons"], s["result_rows"], "rows")

# 3. A/B test: sample-ratio check and a CUPED estimate
ab = dc._gen_ab_test_clean()
t = (ab["variant"] == "B").astype(int).to_numpy()
print(cs.srm(t.sum(), len(t) - t.sum()))
est = cs.cuped(ab["revenue_30d"].to_numpy(), t, ab["revenue_prev_30d"].to_numpy())
print(f"effect {est['effect']:+.2f}  95% CI [{est['ci_low']:.2f}, {est['ci_high']:.2f}]")
```

That finds the two disguised leaks in the churn data, flags the orders/customers join as
dangerous (×1.12 fan-out, 25% of orders dropped) without building it, and confirms the A/B
test's split before estimating its effect. The skills add a model's judgement on top of
these numbers.

## Using the skills in a notebook

For quick local checks, start with [the three DataFrame calls](#check-the-data-in-your-notebook). The following optional skills add model interpretation and session tracking. Training preflight includes other session requirements such as a declared join audit.

The skills take pandas DataFrames. Put the repo on `sys.path` (for example as a
Databricks Repo) and make sure the API key is available to `config.py` through a `.env`
file or an environment variable.

**Start from the question.** `problem_framer.frame()` turns a business question into a
structured spec before any data is touched. It separates the decision ("should we expand?")
from the analytical questions ("did it work?"), types each question (descriptive, diagnostic,
predictive, causal, optimisation), names what must be measured, and lists assumptions, missing
information and whether the question is answerable as posed. The checks the work must pass
follow from the question types: a causal question needs data quality and the causal analysis,
not a leakage scan.

```python
from ds_workbench import WorkflowSession, problem_framer

session = WorkflowSession()
spec = problem_framer.frame("Did our spring campaign increase sales, and should we expand it?",
                            context="Marketing chose which customers received it", session=session)
session.confirm_spec(note="Exposure = received the campaign email")   # recommended
```

**Then find the data.** `data_scout.scout()` searches the catalog for tables that could measure
each concept in the spec, reading metadata only (names, types, comments, tags, owners,
freshness, lineage), never rows. It returns a ranked shortlist (investigate / maybe / reject,
with reasons for each rejected look-alike), the columns that would measure each concept,
candidate join keys, assumptions a domain expert should confirm, and which concepts no table
covers. Every table, column and join it reports is checked in code against what the catalog
returned, so it can't invent one. Join keys are unverified until audited against the data.

```python
from ds_workbench import data_scout

report = data_scout.scout(session=session)   # CATALOG_BACKEND=synthetic uses ds_workbench/catalogs/
```

**Then check the tables you pick against the data.** You choose the shortlist; verification
runs deterministic checks as aggregates where the data lives (nothing is copied out): rows,
freshness, deprecated tags, how full the mapped columns are, join match rates and
cardinality in both directions, and, for causal questions, whether the outcome is observed
after the exposure and the covariates exist from before it. Only this step marks a join
verified. It is a readiness check: a critical finding blocks the session.

```python
from ds_workbench import data_verification

session.select_tables(["demo.marketing.campaign_exposure", "demo.crm.customers",
                       "demo.sales.customer_orders"], note="exposure, unit, outcome")
check = data_verification.verify(session=session)            # free
check = data_verification.verify(session=session, dq=True)   # + data quality skill per table (paid)
```

**Follow the plan.** `session.plan()` lays out the investigation for the question type —
causal: verify → build the analysis table → data quality → causal inference (difference-in-
differences when the exposure is a period applied to groups over time, otherwise a comparison
of exposed and unexposed units adjusting for covariates); predictive: … → leakage → features →
model; descriptive/diagnostic: … → EDA. A causal question never goes down the modelling path.
The plan is deterministic and recomputed from the session each time; a failed step blocks the
rest and the next action says what to fix. Its checks become the session's required checks.

Building the analysis table stays with you: the plan gives a recipe (join path over verified
keys, which exposure to keep, outcome and pre-period windows, which covariates not to use and
why, verification warnings to watch) and the columns the table must have. Then `run_next`
calls each skill with arguments from the plan:

```python
session.plan()            # steps, method and why, recipe, column contract, next action
session.run_next(df)      # register the analysis table you built (checked against the contract)
session.run_next()        # data quality on it
session.run_next()        # causal inference: analyze(..., randomized from the spec) or did(...)
session.digest()
```

**Review the evidence.** `session.decide()` produces a deterministic report with numbered evidence and no provider calls. Analytical readiness tracks whether required checks passed. A supported decision conclusion also requires a confirmed, answerable randomised question and a registered experiment on the same DataFrame. Bind the digest to the question with `session.confirm_spec(protocol_sha256=pinned)` before running checks. Use `review_registered_experiment(..., session=session)` in place of the exploratory causal step. Model-selected estimators, observational studies and other question types remain exploratory. They can still produce a report describing the evidence gaps.

A return scenario requires clean checks, a positive cost, a unit count and an explicit value per outcome unit. Units default to the observed treated count. A threshold comparison uses the unrounded interval, propagating only uncertainty in the effect. Scenario assumptions and deployment guardrails need separate review.

```python
session.decide(inputs={"cost": 85_000,                  # all optional
                       "value_per_outcome_unit": 0.35,  # e.g. margin rate when the outcome is revenue
                       "roi_threshold": 0.2})
```

```python
from ds_workbench import WorkflowSession, data_quality, leakage_detector, feature_engineering, model_selector, preflight

df = spark.table("main.crm.customers").limit(200_000).toPandas()

session = WorkflowSession(context="Predict which customers churn next quarter", datasets=["customers"],
                          prediction_point="1st of each month, predicting churn in the next 30 days")
dq = data_quality.assess(df, table_name="customers", session=session)        # issues ranked by severity
ld = leakage_detector.check(df, target_col="churned", session=session)        # leaks to drop before training
fe = feature_engineering.suggest(df, target_col="churned", session=session)   # plan + runnable PySpark MLlib pipeline
ms = model_selector.select(df, target_col="churned", session=session)         # task type, assumptions, ranked models
preflight.check(session=session)                                               # go / caution / blocked, no API call

X = df.drop(columns=ld["drop_columns"])                                        # columns flagged as critical leakage
```

**Leakage and prediction time.** Whether a column leaks depends on when the model scores, so
give the session a `prediction_point` (and, optionally, `column_notes` saying when columns are
recorded). Each leakage finding says whether it rests on **timing** (the column is shown to exist
after the prediction point) or only on its **statistical** signal; without a prediction point
every finding is statistical and the output says so. A strong statistical finding stays
critical, with the action "confirm availability at prediction time, or drop". Only a person can
confirm:

```python
session.confirm_available("support_tickets_mtd", note="Counted up to the prediction date; see ETL job 42")
```

The confirmation is recorded with your name and the time, shows as info on the finding, and stops
it blocking, but only for this column, this dataset and this prediction point. Change any of them
and the finding blocks again.

With a `WorkflowSession`, later skills pick up earlier findings automatically: feature
engineering drops the leakage columns, and model selection factors in data quality.
Without a session, pass the earlier results yourself, for example
`feature_engineering.suggest(df, "churned", leakage_findings=ld)`.

| Skill | Call | Returns |
|---|---|---|
| Data quality | `data_quality.assess(df, table_name)` | findings by severity, score, profile |
| EDA | `eda.analyze(df, table_name, context=)` | insights, recommended charts, candidate targets |
| Leakage | `leakage_detector.check(df, target_col)` | verdict, findings, `drop_columns` |
| Feature engineering | `feature_engineering.suggest(df, target_col)` | per-column plan, `pyspark_code`, `imbalance_handling` |
| Model selection | `model_selector.select(df, target_col)` | task type, assumption checks, ranked models with starter code |
| Join auditor | `join_auditor.audit(left, right, join_keys)` | verdict, fan-out and data-loss findings |
| NL → PySpark | `nl_to_spark.generate(question, {"name": df})` | Spark SQL and DataFrame code |
| MLOps review | `mlops_reviewer.review(code)` | feasibility verdict, findings with fixes |
| Experiment tracker | `experiment_tracker.interpret(metrics)` | verdict, red flags, next experiments |
| Causal inference | `causal_inference.analyze(df, treatment_col, outcome_col, randomized=)` | verdict (valid / caution / not identified), effect with CI, threats such as sample-ratio mismatch, bad controls, confounding |

A failed call returns `{"error": "..."}` with the reason (a refusal, a reply cut off at
`max_tokens`, or a missing tool call) rather than raising.

## Connecting the Data Scout to Unity Catalog

```bash
.venv/bin/pip install -r requirements-databricks.txt
# .env: CATALOG_BACKEND=unity_catalog, CATALOG_ALLOWLIST=sandbox.marketing,sandbox.sales,
#       DATABRICKS_HOST, DATABRICKS_HTTP_PATH, DATABRICKS_CLIENT_ID, DATABRICKS_CLIENT_SECRET
```

The adapter (`ds_workbench/catalogs/unity_catalog.py`) answers the same questions as the
synthetic catalog, and a test runs its SQL against the same data to prove the answers match.
It runs **single read-only SELECT statements only** (anything else is refused before it is sent),
only on **allow-listed** schemas, with bound parameters, a statement timeout and query tags
(`app: ds-workbench`) so the platform team can see what ran. It runs as whoever the credentials
belong to: a scoped, read-only service principal for a pilot, so Unity Catalog grants apply.

What reaches the model, step by step:

| Step | Sent to the model |
|---|---|
| Problem framing | the question and context you type |
| Data Scout | table and column names, types, comments, tags, owners, last-change dates (no rows) |
| Verification | nothing: it's code (aggregates such as row counts, null rates and date ranges stay local) |
| Data quality (`dq=True`) | a profile of a capped sample of each selected table |
| Analysis skills | profiles and statistics of the analysis table you built |
| Decision summary | the findings and estimates in the evidence ledger |

**Pilot evaluation.** `benchmarks/pilot.py` compares the Scout with plain catalog search on real
past questions, rated blind by the people who know the data:

```bash
.venv/bin/python -m benchmarks.pilot prepare questions.json --out runs/pilot   # see pilot_questions.example.json
# experts fill runs/pilot/relevance_sheet.csv (lists A/B, no method names) and scout_notes_sheet.csv
.venv/bin/python -m benchmarks.pilot score runs/pilot   # recall@5, precision@5, relevance, confident-but-wrong, cost
```

## Benchmarks: is a skill actually good?

Ground-truth cases live in `benchmarks/answer_keys/<dataset>/<benchmark>.json`. Some use synthetic datasets with planted issues, such as disguised leakage, high-cardinality
IDs or a 32:1 class imbalance. The cases also include precision cases, where a strong
legitimate feature must *not* be flagged.

```bash
.venv/bin/python -m benchmarks.runner --filter decision/  # offline decision cases only
.venv/bin/python benchmarks/runner.py                    # live model calls, costs apply
.venv/bin/python benchmarks/runner.py --filter leakage   # a subset
.venv/bin/python benchmarks/runner.py --score-only       # re-score cached outputs, no API calls
.venv/bin/python benchmarks/report.py                    # latest results in the terminal

# Compare models or effort levels on the real skills: mean, spread, $/run
.venv/bin/python benchmarks/model_compare.py --filter leakage \
    --arms claude-opus-5-5:medium claude-sonnet-5-5:high --trials 3
```

Results also appear on the app's **Benchmarks** page. Run the suite before shipping a
skill change. Prompts must never contain a benchmark's planted answers; a test enforces
this.

## Agent simulations and the feedback loop

Three personas (a lead data scientist, an ML engineer and an analyst) work through a
business scenario with the skills. They rate each output and finish with improvement
suggestions. Run simulations manually from the **Feedback** page or with
`.venv/bin/python run_sim.py [scenario_id]` (about $0.60 each). Set `SIM_INTERVAL_HOURS`
to schedule them instead.

On the Feedback page, **Approve & Draft** asks Claude for a small, checked edit to the
right file. **Export Patch** writes it to `feedback/patches/` so you can apply it on a
branch. The app never edits its own source.

## Sessions: the team view

Standalone experiment reviews have no implicit persistence. `WorkflowSession(persist=False)` keeps a notebook investigation in memory. The default `WorkflowSession()` and the dashboard save local session records for the **Sessions** page. Do not treat these files as a shared production audit log.

Reframing the question, changing the table selection, replacing the data or editing the bound DataFrame invalidates dependent evidence. Use the session methods to make changes. A failed rerun supersedes the earlier check. Simulation runs are isolated. The **Sessions** page lists the most urgent work first.

- **Verdict:** blocked, incomplete, caution or ready for review, from the one readiness policy
  (`ds_workbench.core.readiness`). A check that failed or never ran is never counted as passed.
- **Gates:** data quality, leakage, features and model, each passed, warned, blocked or skipped.
  Modelling without the data-quality and leakage checks makes the session incomplete.
- **Prediction point and confirmations:** columns a person confirmed available, with who, when
  and their note.
- **Blockers:** the top blocking issues.
- **Headlines:** one line per step, in the order the steps ran.
- **Change:** blocker count against the previous session on the same data.
- **Cost:** taken from the usage ledger.

## Costs

Every Claude call is recorded in a usage ledger (`skills/usage.py`, `feedback/usage.jsonl`):
user, skill, run, model, effort, tokens (including cache), latency, outcome and estimated cost.
Only metadata is recorded, never prompts or data. The **Costs** page shows spend by day,
skill, user and model, cost per successful run, and what failures cost. Costs are list-price
estimates; the platform team can reconcile them with the Anthropic Usage & Cost Admin API.

- **User attribution:** the signed-in user from the app's request headers (Databricks Apps
  forwards `X-Forwarded-Email`), else `WORKBENCH_USER` / `DATABRICKS_USER`, else the OS user.
  In a notebook, `with call_context(user=...)` sets it explicitly.
- **On Databricks:** schedule `skills.usage.export_to_delta(spark, "main.ds_workbench.usage")`
  to load the ledger into a Delta table for platform dashboards.

## Configuration

Everything is read from `.env` by `config.py`; see `.env.example`.

| Setting | Default | Purpose |
|---|---|---|
| `ANTHROPIC_API_KEY` | required for the Anthropic API | API access |
| `ANTHROPIC_PROVIDER` | `anthropic` | route to Claude: `anthropic`, `aws`, `bedrock`, `vertex`, `google_cloud`, `foundry` (platform routes use their own credentials and model IDs) |
| `ANTHROPIC_BASE_URL` | — | an approved gateway or proxy |
| `LOCAL_DEV_MODE` | `true` | synthetic data instead of Databricks |
| `DATABRICKS_HOST` / `DATABRICKS_TOKEN` / `DATABRICKS_HTTP_PATH` | — | SQL warehouse connection when `LOCAL_DEV_MODE=false` |
| `SIM_INTERVAL_HOURS` | `0` (manual) | scheduled simulations |
| `CATALOG_BACKEND` / `CATALOG_FIXTURE` | `synthetic` / `retail_marketing` | where the Data Scout searches (`synthetic` or `unity_catalog`) |
| `CATALOG_ALLOWLIST` | — (required for Unity Catalog) | `catalog.schema` entries (or `catalog.*`); nothing else is searched or read |
| `CATALOG_LINEAGE` / `CATALOG_STATEMENT_TIMEOUT` | `false` / `120` | lineage from system tables; seconds per catalog query |
| `DATABRICKS_CLIENT_ID` / `DATABRICKS_CLIENT_SECRET` | — | service principal (OAuth M2M) for Unity Catalog, preferred over a token |
| `REQUIRE_CONFIRMED_SPEC` | `false` | require `session.confirm_spec()` before scouting |
| `SCOUT_MODEL` / `_EFFORT` | Sonnet 5.5 / medium | Data Scout search loop |
| `REASONING_MODEL` / `_EFFORT` | Sonnet 5.5 / high | data quality |
| `LEAKAGE_MODEL` / `_EFFORT` | Opus 5.5 / medium | leakage detection |
| `ANALYSIS_MODEL` / `_EFFORT` | Sonnet 5.5 / high | model selection, join auditing |
| `GENERAL_MODEL` / `_EFFORT` | Sonnet 5.5 / high | EDA, FE, NL → PySpark, MLOps, tracker |
| `STRUCTURED_MODEL` | Haiku 5.5 | structured extraction (second pass) |
| `SIM_MODEL` / `_EFFORT`, `SIM_JUDGE_MODEL` / `_EFFORT`, `CODE_MODEL` / `_EFFORT` | Sonnet low / Opus low / Sonnet medium | simulation and drafting |

Model IDs are never hardcoded outside `config.py`; skills ask for a role via
`skills.models.role()`.

## Development

```bash
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest          # offline suite (a few seconds, no API calls)
RUN_BROWSER_TESTS=1 .venv/bin/python -m pytest tests/test_browser.py   # headless Chrome (~1 min)
```

Set `DEBUG=false` in `.env` to run the app without Dash's dev tools, for demos.

- Work on a feature branch and open a pull request; don't push to `main`.
- Always use the virtualenv (`.venv/bin/python`); the shell doesn't activate it.
- Live runs cost money; keep their outputs in the git-ignored `runs/` folder.
- `CLAUDE.md` has the architecture notes and the settled design decisions.

```
skills/            skill implementations (pure Python, no Dash), notebook rendering (result.py)
ds_workbench/      the notebook import surface
pages/             Dash pages; pages/home.py is the Workbench
workbench/         Workbench renderers, callbacks and session panels
agents/            simulation personas and the scheduler/feedback loop
benchmarks/        runner, scorers, answer keys, model comparison
tests/             offline pytest suite
```

## License

MIT — see [LICENSE](LICENSE).
