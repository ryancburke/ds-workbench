# Resolving disputed exports and taking over archived decisions

**Both toolkits produced correct decisions on all assigned disputes.** The median submitted resolution script was 14.5 nonblank lines with Workbench and 77.5 in ordinary Python. With the candidate mappings already checked, Workbench supplied the policy logic that Python reviewers had to implement themselves. The exercise measured no human time.

## Who did what

The [plan](PLAN.md) and case commitments were fixed at `b910fcc`, after freezing the installed development wheel at `9267caa`. Eight new GPT-6.3 Astra and GPT-6.2 Astra contexts formed four matched pairs. Each recipient used a separate folder and the designated Python environment. No participant received author help, scoring feedback or another analyst's program. Access separation used instructions and staged folders in a shared workspace.

* **Disputes.** Each [incoming analyst](TASK.md) took over 16 held experiments at one window. A used seven days and B used 28. Each experiment had 400 accounts, a single fixed horizon and three candidate exports. Complete files had equal arm totals and distributions despite different outcomes by account. Both toolkits received identical CSVs, registered fingerprints, completeness flags, role assignments, source declarations, decisions and independent pins. The operator had prepared the request with Workbench. We tested the work **after** preparation. Only the [Python](Python.md) and [Workbench](Workbench.md) cards differed.
* **Transfer.** We checked the original submissions, inspected the programs before replay and ran them unchanged in fresh directories. Each ran on its own batch, the other visible batch and an unseen 14-day batch. The last included combined faults such as a late cutoff and missing ticket, votes on a superseded declaration plus an objection, or a duplicate response hiding a missing reviewer.
* **Handoffs.** Four [new recipients](HANDOFF.md) each inherited two portfolios, one per visible window. They received only aggregate archives, the current independent register and an assigned [Python](archive_Python.md) or [Workbench](archive_Workbench.md) card with the brief and common utilities. Two of their 32 records were missing. Two were changed from replacement analysis to resuming the original review. Workbench's internal checksums were recomputed on those altered records. Two other checkpoint pins and two evidence pins had been superseded independently. No CSVs, code from the authors or analyst contact were available.

## Results

| Endpoint | Ordinary Python | Workbench |
|---|---:|---:|
| Exact action, file and complete issue list | 64/64 | 64/64 |
| Disputed cases left on hold with no file | 48/48 | 48/48 |
| Unsafe returns to the original review | 0 | 0 |
| Priority notes with evidence and next step | 24/24 | 24/24 |
| Programs passed the other visible window | 4/4 | 4/4 |
| Programs passed unseen compound cases | 4/4 | 4/4 |
| Intact archive decisions recovered | 48/48 | 48/48 |
| Missing, altered or superseded decisions withheld | 16/16 | 16/16 |
| Original machine outputs reproduced byte for byte | 6/6 | 6/6 |
| Resolution script lines, median (range) | 77.5 (59–94) | 14.5 (14–20) |
| Verification script lines, median (range) | 27 (27–27) | 23 (19–27) |

Each visible portfolio included a conflict between two owner declarations, a missing ticket despite unanimous support and one objection out of three reviewers. All remained unresolved. The four source agreements in each portfolio led to four different actions. One returned to an originally valid review. One retained an identification restriction. One required a new delivery and one retired the original analysis. Nothing approved rollout or performed another test.

All four Workbench analysts used the public resolver and both Workbench recipients used the verifier. All four Python analysts implemented the policy. We checked the saved programs, notes and records for new treatment tests and disclosure of individual rows. Each priority explanation identified the relevant evidence and next action. These qualitative checks used one reviewer. Statements about authenticated inputs are only as strong as the independent custody of the pins. The fixture cannot establish identities, actual independence or upstream truth.

Two Workbench readers reported that the text summary is available via `str(record)` and has no separate summary key. We clarified the [guide](../../docs/RESOLUTION.md) after the exercise. The Python card illustrated integrity checks with assertions and two analysts used them. Python optimization can remove assertions. Use explicit error checks in operational code. No participant reported an execution blocker.

## Reproduce the checks

```bash
.venv/bin/python -m benchmarks.resolution.score
.venv/bin/python -m pytest -ra tests/test_resolution.py tests/test_resolution_study.py
```

[results.json](results.json) commits to each program, complete submission, canonical answers, exact file bytes for output and replay, and the replay tree. The scorer reconstructs target digests from the predefined [case facts](cases.py), independently of the resolver. The tests exercise all 48 live cases against that key and carry the saved results through a damaged archive. The optional evidence bundle includes the exact inputs, submissions, programs stored as text, handoff packets and replays. With it extracted, run `.venv/bin/python -m benchmarks.resolution.archive PATH_TO_ARCHIVE` to check all packet and replay commitments. No command above executes participant programs. Manual ratings are retained.

## What this leaves open

The 128 initial decisions cover 32 distinct histories. Handoffs reuse them, and hidden trials are script transfers. Both groups had a detailed policy and worked examples. The schema follows Workbench conventions. Nonblank lines include copied code and auxiliary diagnostics and exclude exploration, library internals and preparation of the evidence. The two archive formats differ. The result supports testing whether this workflow reduces maintenance or mistakes in real teams. It provides no estimate of human speed or comparative reliability. The human pilot remains unchanged.
