# Would another scientist use a saved dashboard review?

**All eight successors given JSON rebuilt their checks in pandas. With a readable handoff, four of eight new successors ran the inherited review.** Two used Workbench, two used team Python. All four also wrote at least one check or assertion in the notebook, or inspected the resulting checks directly. Both approaches gave the correct release decisions in this exercise.

## Who chose what?

| Group | Workbench | Team Python | Custom pandas | Applied the inherited review |
| --- | ---: | ---: | ---: | ---: |
| Authors with both libraries and examples | 5 | 3 | 0 | All 8 adapted starter policies |
| First successors with one JSON file | 0 | 0 | 8 | 0 of 8 |
| Fresh successors with one Markdown file | 2 | 2 | 4 | 4 of 8 |

The [first protocol](PLAN.md) was fixed before assigning work. Eight model pairs handled different projects with no shared conversation. Each author started with two equivalent policies from a previous project. They chose a library or custom pandas freely, reported on three new files and saved one settings-only file for a colleague. Seven of the eight authors picked the first example listed. Four authors used GPT-6.3 Astra and four used GPT-6.2 Astra. Each successor used the other generation.

The successor received the author’s exact file, a different experiment, different ID and metric, an additional Risk clearance and a new release candidate. An eligible backup had different totals. Timed cases also changed the window and delay. The original notebook, data and analyst were unavailable. Both libraries and custom pandas remained available.

All eight original successors reported inspecting the file. Several recognized useful mappings or status values by eye. We found no original successor whose filed decision used the settings programmatically. We checked the calls and read the submitted cells. Printing a policy or matching a value by hand does not count as running it.

## What changed after interviews?

After locking these results we fixed a [separate follow-up](REPEAT.md). We generated a single readable Markdown handoff from each author’s settings, checking the same policy digest on reload. Both libraries received comparable, adaptable examples and a way to show changes. Eight new contexts received the same successor tasks and model assignments. The updated Workbench version also marks the selected release and shows UTC deadlines in the table.

| Pair | Author’s library | Successor challenge | JSON | Readable handoff |
| --- | --- | --- | --- | --- |
| P01 | Workbench | Pending Risk | Custom | Custom |
| P02 | Workbench | Exact timing limits | Custom | Workbench |
| P03 | Workbench | Approved, untimed | Custom | Custom |
| P04 | Workbench | Balanced label swap | Custom | Custom |
| P05 | Team Python | Pending Risk | Custom | Team Python |
| P06 | Workbench | Exact timing limits | Custom | Workbench |
| P07 | Team Python | Approved, untimed | Custom | Team Python |
| P08 | Team Python | Balanced label swap | Custom | Custom |

Both Workbench reuses were on the same timed GO task. Neither of the two Workbench successors facing a hold used the library. One of the three team Python successors applied a saved review on a hold. Overall, three of four timed successors and one of four untimed successors used the readable handoff. Two of four in each model generation used it. In every cohort the stated next choice matched the submitted approach. There were 11 scratch runs per cohort and no logged execution failures. The exercise did not measure speed.

### What the 24 interviews suggest

- **Keep the authorized candidate visible.** A passing backup was a recurrent concern for authors using either toolkit. A03 and A04 wanted a selected column. Two team users suggested saving the candidate. A different project can authorize a different file, so Workbench shows the choice and asks for it on each run.
- **Let reviewers verify the current requirements.** S02, S03, S05, S06, S07 and S08 wanted a way to see missing or changed requirements. G02 and G06 used `changes_from` and wanted the unchanged approvals beside it. The [example](../../examples/portable_review.ipynb) now displays the complete approval mapping as well. The comparison only knows about settings supplied by the analyst. It cannot infer a new requirement from a business request.
- **Keep the reasoning inspectable.** Several custom users preferred seeing set unions and the exact eligibility condition in a cell. G02 used the Workbench decision and recomputed eligible totals in pandas. G06 checked assignment counts independently. G05 checked team Python’s approvals and dates against the register. A useful next test is a short, inspectable explanation of the selected file, its required and observed evidence and the reason a calculation ran or stopped.

## Accuracy and verification

All 24 briefs gave the keyed decision, and all 24 original notebooks reproduced their saved output and calls on their study build. All 196 changed inputs elicited the keyed behavior at the dashboard function, including exact totals on eligible cases. The original study covered 16 originals and 128 changes. The repeat covered eight originals and 68 changes. There was no fallback to the eligible backup. The replay observes the dashboard function and instrumented library sums. It cannot detect every possible private arithmetic operation or establish that a real approval was valid.

We also reran all 144 original-study cases on dev23. Calls, decisions, saved policy bytes and dashboard outputs agreed. Five Workbench authors’ original display outputs changed with the added selection and deadline columns. The three team Python and eight custom notebooks still reproduced the original text. The [tests](../../tests/test_portable_reviews.py) compare both implementations independently of participants.

```sh
python -m benchmarks.portable_reviews.audit
python -m pytest -q tests/test_portable_reviews.py tests/test_pandas_review.py
```

The [record](results.json) contains attempts, observed calls, choices, interviews’ next choices, replay results and evidence digests. With an extracted evidence archive pass its root to the [audit](audit.py) to verify inputs, submitted work, handoff files and traces without executing participant notebooks. The [previous study](../notebook_history/README.md) measured one analyst returning with their own notebook available.

## Limits

These are simulated decisions on synthetic data in IPython with a text interface. The eight matches share tasks and can produce correlated responses. Only authors chose between two ready-made policies. Successors inherited one library’s format, with the option to switch or use pandas. Five inherited Workbench settings and three inherited team settings. The follow-up changed the software, presentation and participants together. The results cannot establish an adoption gain, a head-to-head advantage, long-term retention, human productivity or scientific validity. The original human pilot remains frozen.
