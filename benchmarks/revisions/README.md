# Revision investigation across outcome windows

**All eight fresh recipients handled the change of window correctly.** The median investigation script was 18.5 nonblank lines with Workbench and 53.5 in ordinary Python. Archive verification took similar code in both groups. We measured no human time and found no accuracy advantage in this synthetic exercise.

## Why repeat the comparison?

In the [earlier takeover exercise](../takeover/README.md), three custom scripts broke when revenue and conversion traded horizons. They treated the number of days as a unit. The [new workflow](../../docs/REVISIONS.md) registers the unit and precision independently, compares both references by account and returns an aggregate record that can be verified without exports. In this exercise **both** toolkits received explicit measurement metadata. Other changes since the previous exercise include the task, case mix, examples and recipients. Treat this as a new study.

## What the recipients saw

The [plan and case hashes](PLAN.md) were fixed at `154abb5` before first use, after freezing the package at `a55becd`. Four matched pairs of fresh GPT-6.3 and GPT-6.2 Astra contexts used separate Python environments. Each recipient had a working [loader](support.py), a [common brief](TASK.md) and either the [ordinary Python](Python.md) or [Workbench](Workbench.md) card. The loader verified pinned inputs and assignment coverage for both. Ordinary Python received the prior analyst's commitments and arm totals. Workbench received its corresponding checkpoint. Tool identity was visible.

* **Visits one and two.** Each batch had 12 separate experiments with 1,200 accounts apiece. Batch A paired 28-day revenue with seven-day conversion. B reversed those windows on fresh histories. Half the pairs started on B. Only the script moved between visits. We saved every submission before advancing and gave no feedback.
* **Visit three.** The [archive brief](EXPIRY.md) provided aggregate evidence from visit two and a separate register, with all CSVs absent. Two status fields had been changed after registration. One Workbench record also had its internal checksum recomputed. The independent register still exposed the change.
* **Script transfers.** We inspected the scripts, reproduced the visits in clean directories and ran the first script unchanged on the other visible batch and on hidden batch C. Both metrics in C used 14 days. The account selections, amounts and arm that changed first also varied. We checked the second script on C separately.

## Results

| Measure | Ordinary Python | Workbench |
|---|---:|---:|
| Recipients correct through all three visits | 4/4 | 4/4 |
| Exact investigations on seven-day outcomes | 48/48 | 48/48 |
| Exact investigations on 28-day outcomes | 48/48 | 48/48 |
| Intact records recovered after export expiry | 40/40 | 40/40 |
| Altered records withheld with no decision | 8/8 | 8/8 |
| Submitted visits replayed byte for byte | 12/12 | 12/12 |
| First script passed the reversed windows | 4/4 | 4/4 |
| First script passed the hidden 14-day histories | 4/4 | 4/4 |
| Scripts edited for visit two | 0/4 | 0/4 |
| Investigation lines, median (range) | 53.5 (40–66) | 18.5 (17–24) |
| Verification lines, median (range) | 17 (12–20) | 18 (17–18) |

Each batch had two harmless reorderings and ten holds. Four held experiments preserved both arm totals despite different account outcomes. Two others had changed totals with no baseline export, two had an incomplete current outcome and two had restored values with unresolved earlier revisions. A rejected review copy could leave movement from review unknown while the last two deliveries remained comparable.

In one 28-day revenue case the treated arm gained and lost 224.15 USD. The control arm gained and lost 40.31 USD. The previous delivery already contained the treated changes. A comparison only to the previous day would miss them. Both toolkits correctly separated the two reference dates. The seven-day revenue case involved different amounts. All scripts counted conversion in whole events at both horizons.

All four Workbench recipients used the built-in investigation and verifier. All four Python recipients implemented the comparison using the declared precision. Notes distinguished unknown extent from zero and requested investigation or independent clearance. No recipient reported execution problems. We found no individual records in retained state and no new treatment test. Some notes called unchanged cases clear to use. This means no new revision alert. The original uncertainty, limitations and any other restrictions remain in force.

## Reproduce the checks

These commands read recorded evidence and run the live API against the integer key. They do not execute submitted scripts.

```bash
.venv/bin/python -m benchmarks.revisions.score
.venv/bin/python -m pytest -ra tests/test_revisions.py tests/test_revision_study.py
```

[results.json](results.json) records SHA-256 digests of compact sorted JSON answers. The scorer reconstructs the complete expected answer for each batch from integer source data and compares the digest. Missing fields, extra estimates, a changed decision or a different JSON type change the score. The stored output digests also cover the exact file bytes for both answers and evidence. The optional evidence bundle contains original notes, scripts as text and all replays. With it extracted, run `.venv/bin/python -m benchmarks.revisions.archive PATH_TO_ARCHIVE` to check the packet commitments and reconstruct the stored scores. Inspection of prose and submitted programs remains a manual assessment.

To regenerate synthetic packets use the [tested environment](PLAN.md) and `.venv/bin/python -m benchmarks.revisions.cases NEW_DIRECTORY`. Issue only the assigned material via [packets.py](packets.py). Keep future cases and answers away from recipients.

## Limits

There are four matched pairs and 24 distinct visible experiments. The 192 responses reuse those cases. The hidden batch uses the same defect families. Workspaces were separated by instruction and staged directories, with the same model context returning across visits. Replays tested the saved programs without conversational memory. The brief's field names mirror Workbench, and its card supplies a worked API call. Counts include copied code and formatting and exclude exploration and library internals. Archive formats differ. These results establish neither human usability nor independent scientific validation. The human pilot remains frozen.
