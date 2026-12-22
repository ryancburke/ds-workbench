# Which checks did analysts reuse on the next notebook?

**None of the four Workbench users returned unprompted.** None of the five team library users returned either. All 16 analysts wrote their own pandas logic on the second job. Three of the four Workbench users still picked it in the interview. The fourth would use it for timed work.

These are consecutive jobs in fresh model contexts, with the same analyst on both jobs. We did not measure long-term retention, human adoption or time saved. The [human pilot](../../examples/handoff_pilot/README.md) remains frozen.

## Primary exercise

[Plan and decision key](PLAN.md) · [Messages](dispatch.md) · [First and second notebooks](prepare.py) · [Results and run traces](results.json) · [Interview](interview.md)

| First job | Analysts | Same approach on second job | Would choose first approach again | Depends on the job |
| --- | ---: | ---: | ---: | ---: |
| Workbench | 4 | 0 | 3 | 1 |
| Team Python | 5 | 0 | 3 | 2 |
| Custom pandas | 7 | 7 | 7 | 0 |

All nine analysts using a library chose **the first example listed**. With Workbench first, four used it and four wrote custom pandas. With the team library first, five used it and three wrote custom pandas. GPT-6.3 Astra used Workbench, team Python and custom code in 3, 3 and 2 sessions respectively. GPT-6.2 Astra used them in 1, 2 and 5. The small differences in first choice are poor evidence about the relative products.

The first notebook contained two optional Markdown examples. Neither helper ran automatically. Analysts could use either, both or plain pandas. The [independent team implementation](ops.py) uses [pandas](../pandas_choice/team_pandas.py) to reconcile string IDs, overlapping defects and elapsed windows. Both libraries were installed throughout. We supplied no help beyond the notebook and inline Python help.

Only after filing did the same analyst receive a payments notebook with a fresh namespace, different inputs and a named outlet index in place of a shop column. The request and notebook contained no tool names or shortcut examples. Analysts received no feedback between jobs. Four exploratory runs on payments also contained no tracked library call. We counted actual checks in the filed code, excluding imports, help and exploration. No one mixed libraries or first used one on the second job.

## What changes when the environment is explicit?

After the primary interviews we froze a [separate comparison](REPEAT.md) and repeated eight conditions with new contexts. Only the second request added “Both departments use the same Python environment.” No tool was named. [Repeat results](repeat_results.json) reuse the original condition keys. We call these sessions R rather than N below to distinguish participants.

| Condition | First use, Workbench / team / custom | Repeat Workbench | Repeat team | Repeat custom |
| --- | --- | ---: | ---: | ---: |
| Matched subset of the primary 16 | 1 / 3 / 4 | 0/1 | 0/3 | 4/4 |
| Eight fresh contexts | 2 / 3 / 3 | 1/2 | 2/3 | 3/3 |

All three returning library users reused the function they had already seen. R10 and R14 used different roster functions but both wrote the five time categories by hand. Both libraries already provide them. R15 reused the team's delivery function. R10 and R15 unnecessarily reset the outlet index. The repeat interviews favored Workbench once, team Python twice and custom pandas three times, with two conditional answers.

These are small, separate groups with different initial choices. The observation motivates testing how analysts establish what is available. It cannot isolate the effect of the message. Task complexity and the second decision are also linked in this design.

## What the interviews suggest

- **Make a second check easy to find.** N02 wanted the timing breakdown and deadlines after already using the roster audit. N03 described the correct delivery call in the interview after writing the timing code by hand. Show the related call on the result with the current column names.
- **Keep the evidence inspectable.** N04, N06, N07 and N11 chose pandas to see the denominator, overlap and time comparisons. N01 resubmitted after truncation hid affected counts. N05, N08, N13 and N14 reported similar display friction with the team table. Show a short, complete table and keep the underlying pandas values available.
- **Preserve the analyst’s own policy.** N07, N12 and R11 wanted the actual blocking reason. A clean roster and complete timing still leave the exact version's owner sign-off to check. R15 explicitly separated this from the library's readiness flag.
- **Next test.** Let analysts take a reusable cell into a different project. Give both options equal space, vary example order and keep the next request neutral. Look for actual reuse, successful handling of a new check and safe failure when approval is missing. Test human return after a real interval separately.

## Correctness and repeatability

All 16 GO and 16 HOLD briefs in the primary exercise and the separate eight GO and eight HOLD briefs in the repeat gave the expected decision and reason. GO authorized only a synthetic dashboard refresh. We read the notebooks and briefs for counts, applicable deadlines, sign-off and eligible totals. Each analyst withheld margin for a blocked latest file. No one missed the balanced swap or treated draft approval as covering a new version.

All 48 notebooks preserved the inherited cells and reproduced their output and tracked calls exactly in fresh IPython runs. Separate [changed-input runs](probes.py) exercised the filed code in copies. We removed sign-off and broke one assignment separately on every GO. For HOLD we repaired the swap, supplied sign-off or moved the extract to the earliest valid time. The inherited margin function ran exactly when expected in all 48 primary and 24 repeat checks. These tests cover the supplied cases. They cannot establish general robustness or real approval provenance.

**Procedure notes.** Each stage ran through a text interface to IPython on one host. Desk isolation was by instruction. N01 on payments, N02 and N03 on courier and R15 on courier received neutral resume messages after stalled sessions. N02 also received a technical blocker check. The same contexts continued, with no tool or decision hints. N04, N14 and N15 reported lost launcher or session variables. N09, N12 and R05 reported initially missing the interview path. No replacement participants or recorded notebook execution failures. Traces cover the submission interface. They cannot reconstruct unlogged shell behavior. The specific examples, limited environment and linked model families can shape choices.

## Inspect or reproduce

Run these commands from the repository root with the project's Python dependencies installed.

```bash
python -m benchmarks.notebook_return.audit
python -m pytest tests/test_notebook_return.py
python -m benchmarks.notebook_return.practice practice
```

Open any generated `worked.ipynb` in its folder. Change `method` to compare Workbench with team Python on the same DataFrames. The worked examples were written **after** the interviews. Participants saw only the starting notebooks. The generator provides the Workbench-first order for practice. The [issued manifests](inputs.json) retain both orders.

With the separate evidence bundle, run `python -m benchmarks.notebook_return.audit /path/to/extracted-study` to verify the filed notebooks, briefs, interviews, logs and reruns against the recorded digests. The audit never executes participant code. The optional [runner](runner.py) executes trusted cells and requires IPython. Replaying a notebook requires reviewing its code and using a fresh environment. The study is independent of the [offline reader exercise](../compact_review/README.md) and does not resolve independent scientific validation.
