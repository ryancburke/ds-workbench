# Which reader would you use for the next launch review?

**The revised Workbench screen was preferred after comparison. First choice stayed the same in the matched groups.** Every initial reviewer preferred the team's Python command after seeing both. Eleven of twelve in a fresh repeat preferred Workbench. Seven of those eleven had used Python for the brief.

| Group | Relied on Workbench | Relied on Python | Preferred Workbench in interview | Correct GO | Correct HOLD |
| --- | ---: | ---: | ---: | ---: | ---: |
| Initial, 0.5.0.dev16 | 7/24 | 17/24 | 0/24 | 12/12 | 12/12 |
| Initial subset matched to repeat | 4/12 | 8/12 | 0/12 | 6/6 | 6/6 |
| Fresh repeat, 0.5.0.dev17 | 4/12 | 8/12 | 11/12 | 6/6 | 6/6 |

The middle row is a subset of the first. Each of the 36 contexts used just one reader for the brief. The tool opened first and the filed route agreed in every session. The initial menu didn't preview either screen. These are first choices under brief descriptions. The preference question came after both screens were shown in a separate interview.

## Six decisions

The [prompt](task.md) required independent records, the right assignments, supporting arithmetic, no recorded hold and **both** lower bounds reaching their respective floors. The owner separately attested to study conduct. GO meant recommending committee review for a limited launch. It did not authorize deployment.

| Case | Gross lower vs 1.65 | Old net lower | New net lower vs 0.95 | Result | Preferred Workbench in repeat |
| --- | ---: | ---: | ---: | --- | ---: |
| Narrow | 2.153285 | 1.703285 | 0.953285 | GO by less than a cent | 2/2 |
| Discount | 2.153883 | 0.703883 | 1.253883 | GO after a price cut | 2/2 |
| Short | 2.146845 | 1.696845 | 0.946845 | HOLD after a price rise | 2/2 |
| Conflict | 2.545081 | Withheld | Withheld | HOLD on a balanced assignment swap | 1/2 |
| Gross | 1.647158 | 1.197158 | 1.047158 | HOLD despite both net rows passing | 2/2 |
| Clear | 2.448640 | 1.998640 | 1.248640 | GO at either fee | 2/2 |

All 18 recommendations to advance and 18 to hold had the expected reason. No missed blockers or unnecessary holds were observed. On reading the submitted briefs, each included the interval, minimum, relevant checks, limits on replay and a next step. Where permitted they gave the revised net interval and explained whether eligibility changed. The six with conflicting assignments withheld fees. Several reviewers used far more precision than Finance would need. No one claimed to have replayed outcomes.

## Why the first version lost

- The [team command](team.py) checks the original shop-to-arm mapping, protected plan and report digest. It reproduces Welch limits using SciPy, calculates fixed fees and names the conflicting record. This addresses the previous exercise’s vague ledger warning.
- Initial C01, C03 and C24 had to look for Workbench’s original hold status. C05, C11, C17 and C23 all noted that the lower endpoint looked coincident with the gross minimum. A prominent net pass risked drowning out the gross failure.
- The [revision](../../docs/READER.md) groups gross and both fee rows with their individual floors, labels the signed difference and calls out a gross miss before a net pass. It says which IDs and arms matched, shows arm statistics, states the recorded hold status, and explains when fees are unavailable.
- Repeat C01 and C07 noticed the sub-cent margin. C03 and C09 valued the warning. C16 preferred the action beside the failed record. C22 preferred Python because the estimate, endpoints and gross floor appeared together even on a blocked case. Reviewers still asked for easier access to exact bounds, clearer separation of matched evidence from approval and a way to copy the decision table.

## What this comparison can tell us

[Initial plan](PLAN.md) · [Frozen initial results](results.json) · [Repeat plan](REPEAT.md) · [Repeat results](repeat_results.json) · [Interview](interview.md)

Each task had four initial and two repeat contexts. Both Astra generations and both listing orders were represented. Seven of twelve GPT-6.3 contexts initially used Workbench, compared with zero of twelve GPT-6.2 contexts. In the repeat those counts were four of six and zero of six. All twelve initial 6.3 contexts and five of six repeat 6.3 contexts requested details. No 6.2 context did. Initial Workbench use was 3/12 when listed first and 4/12 when listed second. Repeat use was 2/6 in each order. In the repeat 6/6 preferred Workbench when shown it first in the interview and 5/6 when shown it second. Within a repeat case that order was fixed.

The [captures](capture.py) used real offline Chrome screens and unedited Python stdout in a local monospace window. Inputs were preloaded. This measures interpretation and expressed preferences on specific screens. It cannot measure file selection, setup, human usability, speed or adoption. The repeat changed multiple display cues together and used new contexts. In particular Workbench made the absence of a hold explicit while the command reported a hold only when present. We cannot isolate a single change or infer a causal preference shift.

The next useful test is whether a returning reviewer voluntarily opens Workbench when a fresh report arrives, especially from an existing Python notebook. Give both tools equally explicit hold wording. Include a realistic missing source attestation. Keep the existing human pilot frozen.

## Audit

Run `python -m benchmarks.compact_review.audit` in the checkout to check allocations, comparison order and reported use. In the extracted study archive run `python -m benchmarks.compact_review.audit .` to check original inputs, screenshots, action logs, interviews and submission digests. Both comparison screens were requested in the assigned order in all 36 sessions. Files and tasks were checked before and after the interview. The archive verifies the saved material. Reasoning quality required human-readable review of the briefs. [Independent tests](../../tests/test_compact_review_study.py) regenerate the cases and check numerical agreement and blocker handling. This exercise is separate from the [frozen human pilot](../../examples/handoff_pilot/README.md).
