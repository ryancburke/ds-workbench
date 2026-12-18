# Following an experiment across three visits

**Both toolkits handled the deliveries correctly.** The Workbench reviewers wrote shorter scripts and used the package's saved checkpoint to resume. Each ordinary Python reviewer rebuilt the previous mature group from its saved cutoff. This exercise found no accuracy difference and measured no human time.

## What the reviewer saw

Eight fresh Astra contexts each followed one 2,400-account experiment, with two model families in each setting and a separate context for each toolkit. We fixed the [roles, scoring rules and fixture hashes](PLAN.md) in `7916808` before releasing visit one. Each context received the common [task](TASK.md), its [ordinary Python](Python.md) or [Workbench](Workbench.md) card and one visit at a time. We preserved submissions before releasing the next batch without feedback. Prior exports were absent from the new working directory. We transferred only the previous script and aggregate state alongside the new inputs and common materials. Restrictions on access to other folders were by instruction in a shared workspace.

| Visit | Deliveries | What the answer required |
|---|---|---|
| 1 | 1–2 | Resist a misleading provisional difference. End with 997 ready, 600 still open, 800 lagging and 3 mature but missing. |
| 2 | 3–4 | Hold for five missing revenue outcomes or eleven missing conversions. Run the planned analysis once on the next complete delivery. |
| 3 | 5–7 | Distinguish a reorder with changed decimal spelling from a within-arm revenue swap or a withdrawn conversion. Keep the revision hold when the original data return. |

The closed roster contains three assignment times with multiple UTC offsets. Both a minimum lag and the source cutoff can delay maturity. The revenue metric uses 28 days and two days of lag. Conversion uses seven days and one day of lag. Both examples ended with an unresolved direction. The revenue point estimate was +2.82 per account (95% interval −4.33 to +9.98). Conversion was +2.75 percentage points (−0.63 to +6.13). These are synthetic illustrations.

## Results

| Measure | Ordinary Python | Python with Workbench |
|---|---:|---:|
| All three visits correct, including state requirements | 4/4 | 4/4 |
| Correct deliveries in revenue | 14/14 | 14/14 |
| Correct deliveries in conversion | 14/14 | 14/14 |
| All visits reproduced from clean directories | 4/4 | 4/4 |
| Visit-one script passed all three unseen visits | 4/4 | 4/4 |
| Scripts edited after first submission | 0/4 | 0/4 |
| First script nonblank lines, median (range) | 58 (47–68) | 25 (20–31) |

All eight reviewers completed the same three visits without reported outside assistance or fallback. On unblinded inspection of the submitted scripts and notes, all eight deferred the comparison until every account was ready, reported one effect with uncertainty, and advised investigating the later revision. No submitted state contained individual records or per-account digests. No note endorsed rollout. One ordinary Python reviewer suggested retaining the reviewed export even though exports expire in this scenario. Their script did resume with only the saved aggregate state.

**What took work.** All four ordinary Python reviewers identified reconstructing the previous mature group or preserving enough state as the main first-visit task. The four Workbench reviewers emphasised explaining the hold. After the last delivery both groups had to explain why an apparent restoration still required investigation.

**What this leaves open.** Both conditions got a trusted file loader, roster checks and worked examples. The output names match Workbench. Ordinary Python received reference interval code and the line counts include copied code and formatting. The two streams share a schedule, the altered seeds reuse their defect families, and the same model context retained conversational context across visits. Replays tested the scripts independently of that context. Neither the 56 delivery responses nor their replays are independent participant samples. There was no human timing, masked grading or scientific sign-off. The human pilot uses its original build. This study does not qualify a version tag.

## Reproduce the scoring

From the repository root with scientific dependencies installed, run the following. These commands do not execute any participant program.

```bash
.venv/bin/python -m benchmarks.maturity.score
.venv/bin/python -m pytest -ra tests/test_maturity_study.py tests/test_follow_up.py
```

[results.json](results.json) contains aggregate responses with repeated objects stored once. Each short lookup key is the first 16 hex digits of SHA-256 over sorted JSON using Python's default separators. Each seat lists three submissions, three clean replays and three unseen replays. Submission hashes cover the sorted compact JSON map of filenames to file hashes, with the original script stored as `run.py.txt`. The aggregate-only judgment is manual. Hashes cannot establish custody or reasoning.

To regenerate the synthetic packets, run the interpreter with the tested wheel installed using `-I benchmarks/maturity/cases.py NEW_DIRECTORY`. The historical package is used only to register the timed logs. The key reconstructs the earlier set directly from integer hours and compares individual cents before formatting. It uses standard-library moments and a SciPy t quantile for revenue and a separate Wilson calculation for conversion. Both groups share mathematical assumptions. Code in [support.py](support.py) performs the common input checks. Keep the key and future deliveries outside each visit directory.
