# Which checks did analysts bring into a new notebook?

**Eight of 14 initial Workbench users filed a second decision that ran a check loaded from their own earlier notebook.** Four more returned to Workbench with a newly written definition. Two switched to custom pandas. Both switches came when the new assignment no longer required timing checks.

Sixteen fresh simulated analysts each handled two synthetic dashboard decisions in IPython. Both a reusable team Python package and Workbench were available throughout. **Nobody chose the team library.** This round gives no estimate of which library people would reuse more often. All four custom pandas submissions on the second job made the right decision too.

## What changed

We [fixed the study](PLAN.md) before the first assignment. Each first job showed both libraries and examples of how to open a prior definition. The [team library](team.py) used independent pandas code with a saved-rule reader, named indexes, timing, a guard before aggregation and support for multiple approvals. Each analyst could use either library, both, or custom code.

We locked the first notebook, brief and call log before introducing Payments. A fresh directory held a new schedule and releases, a different ID stored in the index, and a byte-for-byte copy of the analyst’s own Courier notebook. The second [request](dispatch.md) mentioned the file and a way to view the previous cells. It named no library. Every Payments file needed its own owner sign-off **and** Finance approval. We locked both submissions before asking the [interview questions](interview.md).

| Observed or stated choice | Courier | Payments | Stated next choice |
| --- | ---: | ---: | ---: |
| Workbench | 14 | 12 | 12 |
| Team Python | 0 | 0 | 0 |
| Custom pandas | 2 | 4 | 2 |
| Depends on the work | — | — | 2 |

The primary measure required actual use of a recovered definition in the second decision. We checked the recorded calls and read the submitted cells. N01, N02, N04, N06, N07, N09, N10 and N11 loaded their own check and used its result to gate the calculation. That is **8/16 overall and 8/14 eligible**. The team library had 0/16 overall and no eligible starters. Broader repeat use was 12/14 for Workbench. Neither of the two custom pandas starters switched.

| Assignments or group | Analysts | Workbench first | Used it twice | Ran the earlier definition |
| --- | ---: | ---: | ---: | ---: |
| Corrected roster → balanced label swap | 4 | 3 | 3 | 2 |
| Corrected roster → add timing at exact limits | 4 | 3 | 3 | 3 |
| Reporting delay → new durations and pending Finance | 4 | 4 | 4 | 2 |
| Reporting delay → timing confirmed independently | 4 | 4 | 2 | 1 |
| **All** | **16** | **14** | **12** | **8** |
| Workbench listed first | 8 | 8 | 7 | 6 |
| Team Python listed first | 8 | 6 | 5 | 2 |
| GPT-6.3 Astra | 8 | 7 | 7 | 3 |
| GPT-6.2 Astra | 8 | 7 | 5 | 5 |

The task, order and model sections describe the same 16 participants. N03 alone used the earlier-cell viewer, then wrote a new rule. N13 opened the check in scratch and filed a standalone definition so the new notebook could travel by itself. N15 and N16 described working from memory. None of those four count as running a reopened definition. We observed 11 Courier and 17 Payments scratch runs, all successful, and one failed submission before successful filing. No submitted decision combined both libraries.

## What the interviews changed

- **Preserve requirements when adding one.** Seven of eight who loaded a saved rule used `.replace()` and listed both approvals again. N11 initially tried `.use(required=...)` and recovered from the error using `also_require`. N03, N07, N10, N15 and N16 wanted examples with two flags. On dev21 both `past.use(also_require="finance")` and `check.replace(also_require="finance")` preserve earlier names. The inline examples show how to supply current evidence and recognize a missing clearance.
- **Explain the two versions together.** N05, N08, N09 and N12 wanted a short line showing the roster, approvals and blocker for each file. Nobody used the available `.compare()` in the filed work. N02, N06 and N10 calculated UTC deadlines in pandas despite the existing result fields. The [walkthrough](../../examples/reopen_checks.ipynb) and notebook help now show a compact comparison and the direct deadlines.
- **Keep the analyst in control.** N05 and N14 preferred tracing each count back to an assigned ID in pandas. N08 and N12 preferred Workbench for time windows and custom pandas for simple joins. Interviewees still had to decide which approval strings were valid, verify the version and choose the operational response. A recorded Boolean cannot authenticate a sign-off.

Next, test whether scientists can carry a review through a **third** project after the first notebook disappears. Give them a chance to keep a self-contained definition without retyping the version loop. Check whether they can find the compact comparison and notice a missing approval. This remains separate from the frozen human pilot.

## Correctness and evidence

All 32 decisions matched the [key](PLAN.md#withheld-key). All 16 GO briefs gave the expected totals in cents. The 16 holds cited the applicable delay, assignment error or approval. All 32 fresh runs reproduced the saved notebook output and tracked calls. The inherited margin function ran once on each eligible latest file and never on a held delivery.

All 92 modified inputs produced the expected aggregation behavior. There were 16 repairs, 24 withheld owner approvals, 16 pending Finance decisions, 20 assignment changes and 16 one-second timing shortfalls. Each Payments challenge started from an eligible file, repairing a held file first. The [tests](../../tests/test_notebook_history.py) also compare both libraries directly on all six original scenarios and the modified inputs. Success on these fixtures cannot establish the validity of real data or a treatment effect.

The field sessions used dev20. Replaying all 124 runs on [dev21](https://github.com/ryancburke/ds-workbench/commit/40988f715039b9ec28fa7bcf263cae7ed2719e23) reproduced every recorded trace, including text output and calls. The new shortcuts and worked examples were tested separately. The interviewees did not evaluate the revisions.

```sh
python -m benchmarks.notebook_history.audit
python -m pytest -q tests/test_notebook_history.py tests/test_check_history.py
python -m benchmarks.notebook_history.practice lessons
```

The [results](results.json) contain choices, calls, attempts, replays and per-participant evidence digests. The [audit](audit.py) can also take an extracted evidence directory. It verifies the starting files, previous notebooks, submissions, feedback and both sets of traces without executing participant code. The optional generator creates four practice folders. Start with `worked.ipynb` in any folder. The examples contain synthetic inputs and two implementations.

## Limits

These were consecutive tasks in one model context per participant with access to previous work and prior exposure to both examples. Folder boundaries were instructions on a shared host. N14 and N15 reported a failed attempt to locate the interview file before reading it in the assigned directory. Neither reported seeing outside content. The interface showed text output from real notebook cells. It did not measure graphical discovery, human preference, time saved or retention after a delay. Model answers may be correlated. Example order, model and task appear to matter. The [earlier study](../check_reuse/README.md) had different prompts, available files, requirements and software, so differences between cohorts cannot be attributed to this feature.
