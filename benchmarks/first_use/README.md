# What did the scientists reach for without a guide?

**The team’s Python module won the first comparison.** Six of twelve simulated scientists used it, four wrote their own Python, and two used Workbench. After we changed discovery and the comparisons, four of twelve new scientists used Workbench. Both groups answered all twelve business questions correctly. Tool choice is the open product problem.

| Task | First Workbench | First team module | First custom | Repeat Workbench | Repeat team module | Repeat custom |
|---|---:|---:|---:|---:|---:|---:|
| Plan a closed experiment and save the result | 0 | 2 | 2 | 2 | 0 | 2 |
| Audit two dashboards | 2 | 0 | 2 | 1 | 0 | 3 |
| Verify two rebuilds | 0 | 4 | 0 | 1 | 3 | 0 |
| **Total** | **2** | **6** | **4** | **4** | **3** | **5** |

Four sessions per task in each wave. A toolkit counted only when used for the work. Analysts also used pandas and SciPy for cross-checks. The [first plan](PLAN.md) and [repeat](REPEAT.md) used the same files, listed the options in both orders and assigned each combination to a fresh GPT-6.3 Astra or GPT-6.2 Astra context. The [initial records](results.json) and [repeat records](repeat.json) preserve first filings before the separate [interview](interview.md). The discovery field records reported use, exploration or skipping of Workbench.

Both options were installed in the same environment. There were no manuals, worked notebooks or named function hints in the task. Public help and completion were available. The [team module](team_analysis.py) includes independent registration, Welch arithmetic, pinned evidence, checks by shop that survive reordered files, and timed roster checks. Migration reviewers could choose either independently protected report. Neither option had an exclusive evidence advantage. The task sheet named the capabilities of both options.

## What changed after listening

- Q01, Q03, Q04, Q10 and Q12 described the importance of a short list or a clear route to verification. The first build showed 35 names through `dir(ds)`. The repeat showed seven, with lower-level functions under `ds.advanced`. Existing imports still work. R01 and R10 used `ds.start("ledger.csv")` and the resulting plan template. Both used the archived arithmetic check.
- Q02 had to inspect the return type to find both roster and timing counts in the same DataFrame. Q11 counted IDs independently to explain a misleading row count. The new display and inline help show rows, distinct IDs, assigned population and the table to reuse. R02 used that table. Three other repeat analysts wrote their own checks without exploring either toolkit.
- Q03 and Q12 did another join to explain offsetting changes. R12 used `summarize_deltas=True` directly. Five shops differed, with $15.20 and $43.64 in absolute changes across the two arms. Both signed totals were zero and both distributions were identical. The correct rebuild switched names across the assignments. All eight reviewers selected the right one and preserved the operational limits.
- **Eight of the twelve repeat participants reported skipping Workbench entirely.** All four who chose it used GPT-6.3 Astra. Both cohorts were small and the tasks informed the revision. We cannot isolate the effect of the interface, compare human effort or infer adoption.
- R01 and R10 still calculated the fee adjustment by hand. R02 encountered a timestamp error at minute precision. R12 noticed misleading reconciliation advice for a pure reorder. The final development build addresses these requests. Its latest changes have automated checks only.

## Reruns and replacement checks

The direct IPython rerun completed for 11 of 12 first submissions and all 12 repeat submissions. Q04 needed the original protected fingerprint file. Restoring it made all four cells run. Q07 filed a separate design. R04 and R07 separately filed their printed reference checks and R07 also filed a design. The reruns reproduced the printed fingerprints. Across both waves every machine file that was regenerated matched its submission.

We then removed the close and tested each author’s filed program in fresh directories with the same two reordered candidates. In the [first check](expiry.json), Q01 and Q10 accepted the correct file and rejected the other using the team module. Q04 and Q07 compared sorted rows and stopped on the changed file. When the original records were also withheld, Q07 generated a new baseline from the changed file and ran successfully. The author had explicitly warned against trusting a new reference. Q04 stopped. Q01 and Q10 wrote new plan files before stopping at the missing report pin.

In the [repeat](expiry_repeat.json), R01 and R10 verified the unchanged file and detected the altered one using Workbench. Both scripts created a plan when records were absent and then stopped at the missing receipt. R04 and R07 printed fingerprints that correctly distinguished the two files when compared with their separate references. Without those references their scripts still printed fingerprints, leaving the decision to a human. These are exploratory checks of the submitted scripts. A program that runs is not necessarily a complete handoff.

## Audit

Run `python -m benchmarks.first_use.audit` from the checkout or `python -m benchmarks.first_use.audit .` inside the extracted study archive. The second form checks all issued tasks including the original dual archives, every first filing, interview and replay record. It never imports participant code. Qualitative coding and the business interpretation remain reviewer judgments. The simulations ran on one host under instructions to keep desks separate. They are separate from the [frozen human pilot](../../examples/handoff_pilot/README.md).
