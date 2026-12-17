# v0.3 scientific validation plan

Candidate [f597e4d](https://github.com/ryancburke/ds-workbench/commit/f597e4d4019fa86bc991ce67515f6dba7d914619). Freeze this plan and both sets of reference digests before running the product on these inputs. Use only synthetic data. This is an independent computational implementation with a single developer controlling both runs. Separate custody and human review remain open.

## Locked cases

Generate each batch with CPython 3.12 and the listed seed. Each batch contains 36 cases. Base R 4.6.0 in WebR 0.6.1 produced both keys with only the four CSVs visible. It reads no product output. Store keys separately until the corresponding candidate report digest is committed. Never select cases based on results. Do not inspect confirmation results until any screening changes have been fixed and committed. The two draws share case families, including some fixed binary counts, so the second tests reproducibility within these families. It does not measure transfer to unrelated designs.

| Batch | Seed | Input SHA-256 from cases.py | R answer CSV SHA-256 |
|---|---:|---|---|
| screen | 901787 | 555962a329bffb70c18718657fe84bcbd81f7d34b0044b1567b093d7a0ff33af | 8fb8835a146cbb622c54ec6ecfd18ca557cb06893ec16361f424886fae0bf02d |
| confirm | 489901 | ab082f263bd684bca8ac53967da71155a3afb4a25e6c71eb1065d0ddb78dbdb0 | 54e138ceef602fd700d10928bb3e09351046a702895c36a36b7a376cbe80903e |

Use the installed CSV entry points for registration, review and replay. Require exact agreement on validity, withheld findings, direction, practical threshold, reconciliation counts and exit status. Invalid inputs must fail explicitly without a report. Require absolute error at most 1e-10 for each effect, standard error, both confidence limits, two-sided p-value and allocation p-value. Zero tolerance for failures, missing cases or spurious estimates. Retain the original results if a correction is needed. A second implementation of a flawed estimator can still agree.

### Methods

R independently joins both sources to the original log, applies the planned allocation and completeness checks and estimates treated minus control. Continuous cases use a common offset and [Welch's test](https://www.stat.ethz.ch/R-manual/R-devel/library/stats/help/t.test.default.html). The binary reference combines two R score limits without continuity correction following [Newcombe method 10](https://pubmed.ncbi.nlm.nih.gov/9595617/) and separately evaluates [Fisher's two-sided test](https://www.stat.ethz.ch/R-manual/R-devel/library/stats/html/fisher.test.html). No outcome-dependent model selection. A binary disagreement at 5% requires caution.

## Calibration against known truths

Use the public registered API. For each of five independent continuous nulls run 4,000 trials with NumPy PCG64 seeds 81471 through 81475 in order. Fix assignment and draw independent outcomes per unit.

| Scenario | Control and treated sizes | Outcomes |
|---|---|---|
| Normal | 100, 100 | Standard normal |
| Unequal variance | 100, 50 | Normal with SD 1 and 3 |
| Skewed | 200, 200 | Lognormal with log mean 0 and log SD 2 |
| Sparse, balanced | 100, 100 | 3% chance of lognormal with log mean 0 and log SD 0.6, otherwise zero |
| Sparse, unequal | 400, 50 | Same sparse distribution |

Also enumerate all 676 count pairs at 25 units per binary arm. Weight with independent exact binomial masses for risks (0.01, 0.01), (0.1, 0.1), (0.5, 0.5), (0.1, 0.3), (0.8, 0.2). Measure raw test rejection, interval coverage conditional on interval availability, missing intervals and directional claims. Direction requires a valid review, p < 0.05 and a 95% interval excluding zero.

Flag a regime if the null rejection or directional claim rate exceeds 6.5%, or coverage is below 93.5%. These are diagnostic engineering thresholds, not guarantees. At nominal 5% and 4,000 trials, the Monte Carlo standard error is about 0.34 percentage points. Examine conservatism and missing intervals separately. A failure limits the supported scope even when implementations agree. Do not drop a failing regime or relabel its original performance. Validate any new guard on fresh draws and retain the unrestricted results.

## Release gate

Keep v0.3 in development. Before a supervised pilot, a separate reviewer must hold at least 20 additional unseen cases and independently signed-off expectations, compare all outcomes and review failures and limitations. A known invalid regime must be corrected or explicitly excluded from decision use. No publication or deployment follows automatically from passing these calculations.
