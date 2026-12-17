# Release evidence · 0.2.0a1

**17 December 2026 · local alpha.** Changes are based on [2264edb](https://github.com/ryancburke/ds-workbench/commit/2264edb1bba94215de16eb424b5ef7a63259189c). All analytical inputs were synthetic. No production data, live warehouse, credentials, paid model calls or external deployment were used to validate the release.

## What passed locally

| Check | Observed result |
|---|---|
| Source suite with the optional Databricks dependencies | 488 passed. The two opt-in browser tests ran separately. |
| Fresh development environment without those dependencies | 487 passed. The connector signature test and two browser tests were skipped. |
| Browser behaviour | Both opt-in tests passed in headless Chrome using stubbed skills, local stylesheets and blocked external traffic. Eleven routes were checked for unexpected skill runs. The other test navigated away during an active run. |
| Installed distribution | Built and installed the wheel outside the checkout with only the base dependencies. The CLI, standalone report, strict replay and notebook cells ran without Dash, the model SDK or Databricks. Dependency checks passed. |
| Decision synthesis | All five local fixtures matched their expected status, conclusion and report checks. These are deterministic contract cases. They do not measure model quality. |
| Failure injection | The scorer gave zero and failed every one of 54 cases when given an error result. Fabricated headlines with real citation IDs failed. Multi-table errors and failed reruns remained visible. |
| Catalog fixture | The strongest name match came last alphabetically among 201 candidates. It ranked first with three SQL statements on the cold path and one additional statement on repeat. This used the SQLite test adapter. |

The local runtime was macOS arm64 with Python 3.12.12, pandas 3.0.6, NumPy 2.5.4 and SciPy 1.18.0. The browser check used an existing Chrome 159 installation with a cached ChromeDriver 155 and version checks disabled. The report was inspected in memory at 980 and 500 CSS pixels because direct browser file navigation stalled. The [CI configuration](../.github/workflows/test.yml) adds Python 3.11 with pandas 2 and Python 3.12 with pandas 3. Hosted CI has not run on this local change.

## Statistical checks

Run `python -m benchmarks.experiment_calibration` from the repository root with the development environment active. The [script](../benchmarks/experiment_calibration.py) uses a nominal two-sided 5% level. The [regression tests](../tests/test_experiment_review.py) independently calculate the adjusted standard error using projection with QR and compare the unadjusted interval to SciPy.

| Synthetic design | Observed result | Interpretation |
|---|---|---|
| 2,000 normal null experiments, control n = 100 and SD = 1, treatment n = 50 and SD = 3 | 105 rejections, 94.75% interval coverage | Consistent with nominal coverage in this setting. The Monte Carlo standard error near 95% is about 0.49 percentage points. |
| 500 null regressions, same covariate measured at scales 1 and 100,000,000 | 24 rejections at each scale. Each pair of p-values matched within the test tolerance. | The original audit observed 24 and 500 rejections respectively. The scaled design and covariance calculations resolve this counterexample. |
| Two independent binomial arms, n = 50 and event probability 1% in each arm | Across all 2,601 count pairs, exact-test rejection probability 0.00132% and interval coverage 99.9823% | Very conservative. A high p-value here conveys little about equivalence. |
| 40-store synthetic rollout with a pre-existing slope difference and zero true effect | A stubbed reviewer returned valid. The diagnostic overrode it and withheld identification. | The pre-trend check catches this failure. It cannot certify parallel trends. |

The data checks include target-preserving large samples, boolean proxies, string outcomes, and out-of-sample categorical rates. The categorical signal uses fold-specific training rates and compares pairs from the same held-out fold, following the leakage-prevention principle behind [cross-fitted target encoding](https://scikit-learn.org/stable/modules/generated/sklearn.preprocessing.TargetEncoder.html). Timing and availability still need human verification.

## How to reproduce

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install . -r requirements-dev.txt
.venv/bin/python -m pytest -ra
.venv/bin/python -m benchmarks.experiment_calibration
.venv/bin/python -m benchmarks.runner --filter decision/
.venv/bin/python -m pip install -r requirements-databricks.txt
.venv/bin/python -m pytest -ra
RUN_BROWSER_TESTS=1 .venv/bin/python -m pytest tests/test_browser.py -ra
```

The browser tests require a compatible local Chrome and driver. The decision-only command writes local benchmark history. Other benchmark filters can invoke paid providers. The [experiment guide](EXPERIMENTS.md) covers CSV review, replay, assumptions and failure handling.

## Remaining release risks

* No blinded evaluation on independently held-out organisational experiments. Product usefulness, review time and willingness to adopt are unmeasured.
* The primary review is for independently randomised units at a fixed horizon. Sparse events, heavy tails, multiplicity, sequential monitoring and clustered designs need separate validation.
* Snapshots and reports are user-controlled. A matching replay does not establish prior registration, source completeness or authenticity. The session mechanism assumes a single analyst and is not a concurrent multi-user store.
* The catalog test double cannot establish live SQL dialect compatibility, privileges, warehouse latency or query cost. Candidate retrieval is capped and name prioritisation can still miss a stronger match in other metadata.
* The other skills remain experimental. The release has no fresh live-provider quality scores. Sanitising categorical labels does not address all disclosure risks. Identity, access control, retention, sandboxing and provider review are outstanding.
