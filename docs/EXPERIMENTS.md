# Reviewing a fixed-horizon experiment

Use this workflow for one prespecified outcome in a two-arm randomised experiment. It answers a specific question. How large is the difference in mean outcome per assigned unit, and which effects remain compatible with the observations?

Start with the [runnable notebook](../examples/experiment_review.ipynb). The [command-line example](../examples/experiment_review.py) generates the same synthetic assignment roster. The fixed seed produces an estimated increase of 1.80 per user with a 95% interval of 0.93 to 2.68. The interval excludes zero and includes the minimum worthwhile improvement of 1.00. The business case remains uncertain.

## Before looking at outcomes

1. Record the hypothesis, randomisation unit, assignment probabilities, outcome window, analysis date, exclusion policy, decision threshold and guardrail metrics. Keep an independent assignment log. Software cannot verify that this plan was fixed in advance.
2. Start with **all assigned units** and left join the outcome. Include non-adopters and retain missing outcomes. Encode a true zero only when instrumentation and follow-up establish that no event occurred.
3. Check eligibility, missing IDs, duplicate assignments, identity resolution, interference and common follow-up. Supply the number of randomised units from the log as `expected_units`. Even a matching count cannot establish membership or detect replacement users.
4. Choose `outcome_type="binary"` for observed 0/1 indicators or `"continuous"` for a numeric mean. For binary outcomes, 0.01 denotes one percentage point. Define the treated label, planned treatment share and optional minimum **increase** in absolute outcome units. For lower-is-better metrics, omit the improvement threshold and review the signed interval.

### Python

```python
from ds_workbench import review_experiment

result = review_experiment(
    frame, unit="user_id", treatment="variant", treated_value="B",
    expected_treated_share=0.5, expected_units=2000,
    outcome="revenue_30d", outcome_type="continuous",
    minimum_effect=1.0, snapshot="synthetic-checkout-v1",
)
if "error" in result:
    raise ValueError(result["error"])
if result["verdict"] != "valid":
    print(result["summary"], result["next_steps"])
else:
    print(result["estimate"], result.get("practical_effect"))
result
```

This function reads a pandas DataFrame, returns a dictionary with notebook rendering, and makes no network calls. It saves nothing by default. A caller can explicitly pass a workflow session, which can retain evidence locally. The standalone review does not use a model to select a method or interpret outcomes.

### Files and replay

After installing the project in an isolated environment, run these commands from the repository root in a directory without existing files at the output paths.

```bash
.venv/bin/python examples/experiment_review.py
.venv/bin/ds-review checkout.csv --unit user_id --treatment variant --treated-value B \
  --expected-treated-share 0.5 --expected-units 2000 --outcome revenue_30d \
  --outcome-type continuous --minimum-effect 1 --snapshot synthetic-checkout-v1 \
  --json review.json --html review.html
.venv/bin/ds-review checkout.csv --check review.json
```

The CSV reader treats unit IDs and assignment labels as text. Use UTF-8, a unique header, one record per unit and numeric outcome values. Empty outcomes, `NA`, `NaN` and `null` are missing. The HTML report requires no scripts or network connection. JSON goes to standard output unless a new file is specified.

| Exit | Meaning | Response |
|---|---|---|
| 0 | All implemented checks passed | Review the interval, assumptions and practical threshold. |
| 1 | Withheld or caution | Inspect the findings and reconcile the design. Replay preserves this exit code on an exact match. |
| 2 | Invalid input or file problem | Correct the input or choose new output paths. |
| 3 | Replay mismatch | Compare source snapshots, analysis parameters and software versions. |

Replay recomputes every result from the supplied CSV and stored design. It compares all fields, including runtime versions. Preserve the environment as well as the data. The fingerprint feeds column names, data types and pandas row hashes, including index and order, into SHA-256. It covers the three analysis columns, so changing an unrelated column will not change this fingerprint. A session separately tracks the whole bound frame. The fingerprint helps detect changes. An independently controlled source of truth is still necessary for provenance.

## What the review checks

* **Allocation.** Against the planned split, the review uses Pearson's chi-square statistic with one degree of freedom, switching to a two-sided exact binomial test if an expected count is below five. A p-value below 0.001 triggers an investigation. This is a conservative product setting. Passing cannot validate randomisation. See the [Microsoft study of sample-ratio mismatch](https://www.microsoft.com/en-us/research/publication/diagnosing-sample-ratio-mismatch-in-online-controlled-experiments-a-taxonomy-and-rules-of-thumb-for-practitioners/).
* **Completeness.** Missing outcomes, a roster count mismatch or an allocation alert withhold the effect. Do not repair these by dropping cases. Investigate instrumentation and follow-up. Blank assignments, duplicate unit IDs, invalid numbers and insufficient variation produce input errors.
* **Continuous outcome.** The contrast is treated mean minus control mean. Unequal arm variances are allowed. The two-sided 95% interval and test use Welch–Satterthwaite degrees of freedom. Compare with [SciPy's independent samples t-test](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.ttest_ind.html) using `equal_var=False`. Small samples and heavy tails can make this approximation poor. Inspect distributions and outlier handling before acting.
* **Binary outcome.** The effect is the absolute risk difference. The interval combines Wilson limits using [Newcombe's method 10](https://pubmed.ncbi.nlm.nih.gov/9595617/). The separate [two-sided Fisher exact test](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.fisher_exact.html) conditions on margins. It can be very conservative with sparse events. The descriptive standard error can be zero at a boundary. The interval and test do not use that standard error. When the test and interval disagree at 5%, the review returns caution and withholds a directional decision.
* **Practical importance.** An interval entirely at or above the minimum clears it. An upper bound below the minimum rules out that size of improvement under the stated assumptions. Otherwise practical benefit remains uncertain. A result compatible with zero leaves equivalence unresolved.

## Where to stop

This release assumes independent randomised units, correct assignment, complete ascertainment and one fixed analysis horizon. Stop for clustered or paired randomisation, repeated looks, multiple arms or primary hypotheses, user-level ratios with changing denominators, interference, missing-data modelling, non-inferiority or adaptive allocation. Choose a design-specific analysis with a statistician. A passing review does not authorise a rollout.

Exploratory regression, CUPED, IPW and difference-in-differences remain separate notebook tools. The regression implementation uses one scaled singular-value decomposition for the coefficient and robust covariance, and rejects deficient designs. See [statsmodels on ill-conditioned regressors](https://www.statsmodels.org/stable/pitfalls.html). A failed pre-trend diagnostic blocks causal interpretation. Passing that diagnostic cannot establish parallel trends.

## Evidence handling

The report includes names, labels, aggregate statistics, software versions, a data fingerprint and the supplied snapshot identifier. Use non-sensitive labels and store reports according to your data policy. The assistant features can send metadata, statistical summaries and user-provided context to configured providers. Removing raw category labels reduces exposure, while small groups or unusual numeric values can still be sensitive. Session files are local JSON. They have no built-in access controls, retention policy or multi-user transaction guarantees. Keep the dashboard on a trusted local machine for this alpha.
