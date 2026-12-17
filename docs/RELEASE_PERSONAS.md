# Release rehearsal · launch decisions and overnight refreshes

**17 December 2026 · synthetic study, v0.3.0.dev3 and v0.3.0.dev4.** The most useful difference appeared when another scientist challenged a saved decision. Both tools produced correct calculations. Workbench automatically left a report that could detect a change invisible in the submitted aggregate summaries.

The [cross-scientist handoff study](HANDOFF_STUDY.md) then gave these exact launch submissions to fresh recipients from the other model. It tested replay, changed conclusions and missing historical exports.

## What held up after sign-off

In a separate follow-up after scoring dev4, we swapped two different margin values between accounts in the same arm of P17. The roster, row order, arm means, interval, p-value and decision stayed fixed. All four launch scripts still recommended guardrail review when rerun on the revised file.

| Evidence the analyst had saved | What happened when the export changed |
|---|---|
| Two ordinary Python submissions | Both decision files and the one additional audit summary were unchanged. Neither submission preserved an outcome fingerprint. |
| Two Workbench submissions | Both original reports reproduced against the original data. Both rejected the revised file with exit 3 and named the analysis data fingerprint. |
| Direct dev4 comparison against the retained original | Two outcomes changed. Zero units moved rows. Neither identity appeared in the output. |

This was an exploratory challenge chosen after seeing the submissions. It is now a [regression test](../tests/test_release_personas.py). Python can implement the same check. In fact, the dedicated overnight Python scripts did so successfully when the task required it. A team that has already standardised its own fingerprints and replay tooling may gain less. Keeping an independently controlled original is essential. Replacing both records defeats this comparison.

## Matched tasks

GPT-6.3 Astra (X) and GPT-6.2 Astra (Y) each ran both jobs with ordinary Python and with Workbench plus the same Python tools. We used one fresh context per combination, eight sessions per version. Each condition received the same policy and files within a job. Workbench also received one page of command syntax. We froze the input hashes and expected answers before each round. The second round used a new shuffle and an updated command card. The cases and numerical targets stayed fixed.

| Job | Ordinary Python, dev3 | Workbench, dev3 | Ordinary Python, dev4 | Workbench, dev4 |
|---|---:|---:|---:|---:|
| Launch decisions and required numbers | 12/12 | 12/12 | 12/12 | 12/12 |
| Delivery classifications | 20/20 | 20/20 | 20/20 | 20/20 |
| Original submission decisions reproduced | 4/4 | 4/4 | 4/4 | 4/4 |
| Submitted analysis reports verified using strict replay | — | 10/10 | — | 10/10 |

The counts pool the two model runs. Each delivery script saw a single unchanged example. We exercised it unchanged on that example and nine further deliveries in fresh folders. The scripts caught the same-arm exchange, one-cent revision, account replacement, duplicate, missing outcome, joint log and export rewrite, and changed plan. They distinguished row movement from changed values. A harmless note and formatting change passed. There were no unsafe reuse decisions or unnecessary holds in these deliveries.

### What the launch queue required

| Case | Expected action and reason |
|---|---|
| P17 | Advance to guardrail review. The margin difference of +2.50 had a 95% interval of +2.14 to +2.86, above +1.20. Preserve literal control label NA and treated label 01. |
| C64 | Withhold direction. The Newcombe interval excluded zero but the two-sided Fisher p-value was 0.05764. |
| L28 | Withhold for pooled skewness of 2.66 with a planned 4 to 1 split. |
| A91 | Retrieve the frozen log. Both migrated tables agree with each other and disagree with the original assignment commitment. |
| D35 | Stop before estimating. The operations note says 700 seats inherited assignments from 140 workspaces. This decision required the analyst. The tool cannot infer randomisation from rows alone. |
| M52 | Rule out the minimum of +0.95. The margin interval of −0.38 to +0.57 includes zero. |

### How much the analysts implemented

Nonblank, non-comment lines in the submitted Python scripts, including any extra validation and handoff formatting, are a descriptive measure of code written. They cannot establish time saved.

| Job and version | X with Python | X with Workbench | Y with Python | Y with Workbench |
|---|---:|---:|---:|---:|
| Queue, dev3 | 100 | 57 | 67 | 36 |
| Queue, dev4 | 100 | 51 | 72 | 37 |
| Refresh, dev3 | 101 | 107 | 56 | 69 |
| Refresh, dev4 | 113 | 95 | 64 | 57 |

In the first round, both Workbench users built their own account-level comparison. A strict replay says whether the reports match. A reorder and a within-arm swap can both change the analysis fingerprint. The [dev4 comparison](EXPERIMENTS.md#compare-two-exports) distinguishes the two using the original and new exports. The installed command alone classified all ten deliveries correctly. Both follow-up sessions still included supplementary decimal checks. The Workbench card changed as well, so the change in script length cannot be attributed to the command alone.

## Interpretation and release use

Prioritise handoff, replay and diagnosis of changed data. A second analyst can check a past decision without reading or running the original analyst's script. Both methods tied on the prespecified decisions. In the next human study measure whether a colleague can independently find a change, explain it and decide what to do with the old report.

All inputs were synthetic. Sessions used separate directories and fresh contexts on a shared machine with instruction-based separation. A facilitator read the briefs, inspected scripts and reran them in clean directories. No live notebook, adoption, trust or human time was measured. Repeated scenarios and related models make these observations dependent. No external statistical validation is implied.

See the [dev4 evidence record](../benchmarks/release_personas/records/0.3.0.dev4.json), [release procedure](../benchmarks/release_personas/README.md), [earlier pilot](MODEL_USABILITY.md), [practitioner study](../examples/usability/FACILITATOR.md) and [independent review brief](../benchmarks/validation_v03/REVIEWER.md).
