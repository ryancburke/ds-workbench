# Can a reviewer explain a rejected delivery?

**Both toolkits were accurate.** All eight first submissions in each of two synthetic rounds gave the correct explanation in counts for every file. Workbench supplied the reconciliation logic and took fewer lines to use in this task. There is no evidence here of a speed or accuracy advantage for human scientists.

## What changed for a reviewer

One delivery contained exactly 5,000 rows, the expected total. Four registered accounts were missing and one unregistered account was present. Two IDs repeated, adding three extra rows. One repeated ID had conflicting labels. Two registered accounts appeared with an incorrect treatment at least once. Those last counts overlap. Dropping copies would leave the missing accounts unresolved.

The previous wheel rejected this file. The new [assignment diagnostics](../../docs/EXPERIMENTS.md#diagnose-a-rejected-export) also localise the failure to the replacement, give all six counts, and direct the owner to check the join and request a corrected export. The checks reveal no individual IDs. A roster defect cannot establish whether outcomes changed.

## Matched comparison

Each round used eight fresh Astra contexts. Both GPT-6.3 and GPT-6.2 attempted each setting with each toolkit in separate contexts. Each role received the common [task](TASK.md), a [Python](Python.md) or [Workbench](Workbench.md) reference, and one packet. The archive setting included the earlier CSV. The expiry setting supplied independently pinned evidence without that CSV. Each checker had to reject eight deliveries with exact counts and distinguish four controls covering unchanged data, order, values and both. The controls included a revenue swap preserving both group means.

The [first plan](PLAN.md) was committed at `8214ed1`. The [follow-up](FOLLOWUP.md) was fixed at `fc76cec` after inspecting first-round workarounds. The follow-up changed the candidate, reference card and seeds. Each row below has two archive and two expiry reviewers. A pass in a column requires all 12 answers for that check. The repeat column checks equality to the submitted output.

| Round | Toolkit | First | Repeat | Unseen | Bad pin | Changed log | Median nonblank lines |
|---|---|---:|---:|---:|---:|---:|---:|
| dev1 | Python | 4/4 | 4/4 | 4/4 | 4/4 | 4/4 | 63.5 |
| dev1 | Workbench | 4/4 | 4/4 | 4/4 | 4/4 | 4/4 | 33.5 |
| dev2 | Python | 4/4 | 4/4 | 4/4 | 4/4 | 4/4 | 61 |
| dev2 | Workbench | 4/4 | 4/4 | 4/4 | 4/4 | 4/4 | 32 |

Every row therefore had 2/2 exact first submissions in each setting. No invalid delivery was accepted. Every script returned only `unverified` for every file under both invalid-evidence conditions. The extra runs reuse the same scripts. All 16 notes correctly quantified a selected incident, proposed safe regeneration, limited the conclusions and omitted account identifiers on a single unblinded reading. No participant reported outside help or switching toolkits.

### Where work went

* In both rounds all four ordinary Python reviewers identified overlapping counts as the main work. Their scripts implemented frequency counts and sets of labels alongside the supplied fingerprint recipes.
* In dev1 both archive Workbench scripts checked the original against itself. Both expiry scripts supplied made-up zero outcomes to validate the shared evidence and ignored those comparison results. Neither workaround affected a submitted answer.
* In dev2 all four Workbench scripts used the [new verification functions](../../docs/EXPERIMENTS.md#check-shared-evidence-before-a-batch). No script used either workaround. The updated card named both functions, so unassisted discovery remains untested.
* Two dev2 Workbench reviewers (A2 and E4) encountered a missing optional dependency with a wildcard import. Both recovered with explicit imports. A2 also tried attribute access on a dictionary. Batch scripts need to distinguish unavailable counts from zeros. Several scripts assume the complete six fields for every assignment error. Malformed IDs outside this exercise can violate that assumption.

### Package comparison without participants

On **each** round's 24 visible and 24 held-out deliveries, the historical dev0 wheel and that round's candidate agreed with the 48 decisions, including the 16 valid controls. Direct calls to the two comparison APIs provided a full, correct, structured diagnosis on 0/32 rejected files with dev0 and 32/32 with the respective candidate. These figures measure structured reporting by the library. They say nothing about what an analyst could diagnose independently from the CSVs.

## Reproduce the checks

Run these commands from the repository root. Scoring uses only the standard library. It rebuilds the exact target objects from the planted integer records and compares canonical SHA-256 digests with [recorded outputs](results.json). Missing keys, extra fields, boolean counts and incorrect counts change the digest. The submission digest binds the original results, script saved as `check.py.txt` and note. Public records cannot independently establish provenance or reconstruct private submissions.

```bash
.venv/bin/python -m benchmarks.assignment_diagnostics.score
.venv/bin/python -m pytest tests/test_assignment_study.py tests/test_assignment_diagnostics.py
```

For direct wheel comparisons use isolated interpreters with the versions in [the plan](PLAN.md). Set `ISSUER`, `DEV1` and `DEV2` to their interpreter paths. Use fresh destinations outside the checkout. The generator needs the historical dev0 wheel to issue new saved reports. Never supply the generator output root or its key to a participant.

```bash
study=benchmarks/assignment_diagnostics
"$ISSUER" -I "$study/cases.py" /tmp/assignments-first
"$ISSUER" -I "$study/repeat.py" /tmp/assignments-second
"$ISSUER" -I "$study/compare.py" /tmp/assignments-first
"$DEV1" -I "$study/compare.py" /tmp/assignments-first
"$ISSUER" -I "$study/compare.py" /tmp/assignments-second
"$DEV2" -I "$study/compare.py" /tmp/assignments-second
```

The packet commitments include versioned historical reports and floating-point fields. Changing the runtime may alter their bytes. The key is independent of those fields.

## Limits

These are assisted simulations with shared model families, repeated problems and small samples. The requested fields mirror the Workbench schema. Script length includes comments, formatting and copied examples. It excludes exploration and library code. The unseen inputs use the same defect families. No human timing, causal performance comparison, independent scientific sign-off or tag qualification follows. The frozen human pilot remains separate.
