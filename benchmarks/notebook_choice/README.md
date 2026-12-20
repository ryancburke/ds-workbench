# What scientists chose to do in the notebook

**Nine of 12 simulated scientists offered Workbench used it.** Eight used the review, comparison or delivery check. B4 registered the design and used pandas to investigate the export. Six additional scientists worked in ordinary Python on the same business questions. No person participated. The [human pilot](../../examples/handoff_pilot/README.md) remains separate.

| Work | Optional Workbench | Python reference | Outcome |
|---|---|---|---|
| Decide whether the pass merits operational review | 3 of 4 used Workbench | 2 Python | All six used the full 2,400-account cohort and recommended review before expansion. |
| Advise Sales about switching the reminders tomorrow | 2 delivery checks, 1 registration, 1 Python | 2 Python | All six held the switch, identified roster defects and reported a conditional October 25 review. |
| Verify two independently reordered rebuilds after expiry | 3 of 4 used Workbench | 2 Python | Three verified North. Three withheld both for account-level use. Everyone could recover the financial recommendation. |

All three recipients of a receipt verified the account-to-contribution mapping of North and identified a change in South. All three recipients of custom summaries and byte digests correctly treated the mapping as unresolved. A Python program that had saved a keyed check could have solved the same problem. The original authors chose their evidence. This comparison combines the author's decision with the recipient's tools and cannot estimate a causal effect.

The [prospective plan](PLAN.md) froze the build and questions. [First author commitments](transfers.json) preceded the six transfers. [Results by role](results.json) include every participant, summarized requests, evidence commitments and exit codes. The [guide](guide.md) is the original stimulus, including its original relative links. The [current guide](../../docs/NOTEBOOK.md) has since changed. This study used a different filing policy and harder row shuffles than the [previous study](../business/README.md). These small linked samples cannot measure adoption trends or human speed.

## Interview findings

Every participant received the same [questions](after.md) after filing. We retained the first scripts and read the private notes separately from the work shared with successors.

- **Can I check the math after deletion?** A1 and A3 wrote separate files to preserve summary statistics despite issuing a Workbench receipt. A2, A5 and A6 made their own aggregate archives. A4 wanted a restartable example. The subsequent build saves eligible continuous arm summaries, explains session restart and adds an arithmetic check that cannot establish source integrity.
- **Who is still waiting?** B1 reconstructed the overlap between coverage and lag in pandas. B3 wrote a second join for arm-level errors. B2 and B6 wanted a single reconciliation report. The subsequent build breaks down timing, membership and treatment discrepancies by assigned arm. B4 also wanted one timed plan. B3 and B5 wanted a versioned archive for rejected deliveries. A descriptive JSON export covers only part of that request.
- **How many accounts changed?** C4 needed a separate pairwise comparison to count two disagreements. The subsequent build labels counts as differences between rebuilds. C2, C5 and C6 independently proposed an order-independent check. Such a receipt needs to be issued before expiry. C1 and C3 requested verification of their external custodian's file index. That remains an independent step.

## Did the changes help on a new task?

[Four fresh simulations](RETEST.md) used 0.5.0.dev2. The prompts targeted the new capabilities and the finance packet included a Workbench report. [These four results](retest.json) stay separate.

- Both finance reviewers found `recalculate()` and `compare_pair()` without being told which functions to use. They recovered the net gain of $2.14 per assigned account (95% interval $0.69 to $3.58) and identified North after expiry. F2 did this in four lines of Python. F1 also used pandas to check which arm contained the differences. Both wanted the display to explain why the two disagreements with North also establish two current discrepancies against the original in South.
- Both operations reviewers found 350 workspaces ready per arm, 50 waiting on source coverage alone, none on lag alone and 50 on both. Each arm had three distinct assignments with errors. G1 used Python alone and asked for a reconciliation feature already in the guide. G2 found it after writing a manual join and used the aggregate export. That points to a discovery problem.
- All four scripts completed from clean inputs. G1 separately filed a CSV with the two source fingerprints printed by the script. The other generated files matched. No timing data were collected.

The third build puts the dashboard check first, shows a concrete breakdown, labels CSVs by filename and explains what a single match establishes. If neither candidate matches, both counts against the original remain unknown. We checked these changes with automated tests and the worked notebook. No participant has tested that wording. A breakdown of value changes by arm, a combined timed plan and automatic checks of an external archive index are still open.

## Reproduction and limits

Seventeen of 18 scripts completed in a clean IPython session with the issued files alone. B3 stopped at the missing protected October 24 baseline after printing the diagnostics. Supplying the exact filed aggregate made its four cells run and both sets of fingerprints match. B1 and B2 had separately redirected their audit output. The reruns printed the same text without recreating those two files. No generated file differed from its submitted counterpart. The brief and independent records still matter for a usable handoff.

The experiments ran on one host with separate working directories, isolation by instruction and a facilitator who could see the toolkit. Reusing the business questions is useful for detecting friction. It cannot establish independent scientific validity. None of the 18 participants saw the later build during this study.

```bash
python -m benchmarks.notebook_choice.audit
python -m benchmarks.notebook_choice.audit PATH_TO_EXTRACTED_STUDY/evidence --follow-up PATH_TO_EXTRACTED_STUDY/check-ins
```

The second command rebuilds the original 18 desks, checks every transfer and verifies the archived submissions and rerun records in both exercises. The targeted checks use [the frozen input manifests](retest_inputs.json). To regenerate those four desks use the [second build and guide](https://github.com/ryancburke/ds-workbench/tree/5adcf8894f02ae6cba5d9ddae0f96f1596ef126c) in the original environment with `python -m benchmarks.notebook_choice.retest NEW_FOLDER`. It never imports participant code. It cannot establish what a participant was thinking or validate a qualitative judgment.
