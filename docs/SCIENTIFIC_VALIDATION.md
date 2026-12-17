# v0.3 scientific validation · 17 December 2026

**Decision — retain the development label.** Two unsafe statistical regimes were found in simulation. The revised build withholds those reviews and fixes a separate numerical precision error. It matched the independent R implementation on both batches. A human working under separate custody has yet to evaluate unseen cases. Human usability sessions have yet to run. The separate [model pilot](MODEL_USABILITY.md) examines workflow failures.

## What was independent

The first candidate was [f597e4d](https://github.com/ryancburke/ds-workbench/commit/f597e4d4019fa86bc991ce67515f6dba7d914619). The [plan and reference digests](../benchmarks/validation_v03/PLAN.md) were frozen in `578197b`. [Base R](../benchmarks/validation_v03/reference.R) saw only the synthetic inputs. It performed its own joins, allocation checks and inference. The Python runner exercised the installed package's registration, CSV review and replay entry points without opening a reference key. Results were hashed in [the run register](../benchmarks/validation_v03/runs.json) before comparing the corresponding R answers. The first screen was locked at `20a3c7a`. The revised candidate was locked at `6ee1252` and the confirmation reports at `cfb527f`.

The same development effort controlled the scripts, storage and scoring. These are separate computational implementations with a delayed comparison. The confirmatory batch shares case families and some binary counts with screening. Neither batch satisfies the independent human holdout requirement.

| Evaluation | Result | Interpretation |
|---|---|---|
| Initial [screen](../benchmarks/validation_v03/initial.json) | 35 of 36 | Adding 2^40 to both groups changed the effect by 0.00000797 and moved the interval. The CSV reader preserved the values. Subtraction of rounded means lost precision. |
| Corrected [screen](../benchmarks/validation_v03/screen_results.json) | 36 of 36 | Centering within each arm and summing the differences accurately fixed the offset problem. |
| Sealed [confirmation](../benchmarks/validation_v03/confirm_results.json) | 36 of 36 | 152 numerical comparisons in this batch. The largest absolute discrepancy was below 1e-14 against a 1e-10 limit. Every report replayed exactly in the installed environment. |

Each batch included 25 estimates, seven withheld reviews and four invalid inputs. The checks cover point estimates, standard errors, interval endpoints, both types of p-value, assignment conflicts, direction, practical threshold, status and absence of unsupported estimates. The R cases assess agreement on the specified designs. The new distribution restrictions are assessed separately below.

## Cases where agreement was insufficient

The [initial null simulations](../benchmarks/validation_v03/initial.jsonl) used 4,000 trials per design. With 400 controls and 50 treated units, both arms independently had a 3% chance of positive lognormal revenue. The other outcomes were zero. There was no true treatment effect. The original review issued **977 false directional claims in 4,000 trials (24.425%)**. Its 95% interval covered zero only 75.575% of the time. The smaller arm often had no purchases, so its observed variance understated its uncertainty.

After restricting sparse outcomes, the [first follow-up](../benchmarks/validation_v03/repeat66201.jsonl) found **584 false claims in 4,000 trials (14.6%)** for a lognormal outcome with log SD 2 and the same 8:1 split. This failure occurred without ties. See the [follow-up protocol](../benchmarks/validation_v03/FOLLOWUP.md) for the resulting scope change and seeds.

### Final fresh null simulations

Each row represents 4,000 new trials. The unrestricted calculation is retained for comparison. Coverage and released false claims use **only reviews with intervals** as the denominator. A dash means no intervals were issued.

| Design (control / treated) | Unrestricted Welch rejections per trial | Withheld or undefined | False claims among released | Coverage among released |
|---|---:|---:|---:|---:|
| Normal 100 / 100 | 5.18% | 0 | 207 / 4,000 | 94.83% |
| Unequal variance normal 100 / 50 | 4.50% | 208 | 147 / 3,792 | 96.12% |
| Lognormal 200 / 200 | 3.03% | 0 | 121 / 4,000 | 96.98% |
| Sparse 100 / 100 | 3.40% | 6 | 136 / 3,994 | 96.59% |
| Sparse 400 / 50 | 24.30% | 4,000 | — | — |
| Sparse 50 / 400 | 24.13% | 4,000 | — | — |
| Sparse 100 / 50 | 4.20% | 4,000 | — | — |
| Lognormal 400 / 50 | 13.90% | 4,000 | — | — |
| Normal 400 / 50 | 4.90% | 0 | 196 / 4,000 | 95.10% |
| Sparse 99 / 50 | 3.63% | 42 | 145 / 3,958 | 96.34% |

[Machine-readable results](../benchmarks/validation_v03/repeat77201.jsonl). The new restriction deliberately sacrifices availability. It suppressed a well-behaved 2:1 sparse design, 208 normal reviews with unequal variance, and one earlier synthetic reference with normal arms. The 99/50 and 100/50 comparison illustrates the policy boundary. No discontinuity in statistical validity is implied. Other distributions can evade these checks. All-withheld rows provide no evidence that the underlying estimator has improved. Never change planned allocation, drop users or modify the outcome to pass the check.

### Binary uncertainty

At 25 units per arm the exact calculation integrated over all 676 count pairs for five risk pairs. With both risks 50%, the two-sided Fisher rejection probability was 3.28% and coverage of the separate nominal 95% Newcombe interval was **93.51%**, just above the prespecified 93.5% screening threshold. At 1% risk in both arms the test was extremely conservative. A passing numerical comparison does not imply exact nominal interval coverage, adequate power or equivalence.

## What remains

1. Have an independent statistician control the next blind batch, including more than the tested distributions and an explicit review of over-withholding. Use the [reviewer instructions](../benchmarks/validation_v03/REVIEWER.md).
2. Run the separate [five-practitioner usability study](../examples/usability/FACILITATOR.md) on synthetic data. Review every mistaken endorsement, override and failed replay.
3. Require a design-specific alternative and further calibration before admitting sparse or strongly skewed unequal-allocation analyses. Keep live decision use and enterprise deployment out of scope.
