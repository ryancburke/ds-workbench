# Reviewing an inherited report after the outcome rows expire

**The assignment conflict was the strongest reason to open Workbench.** All eight simulated scientists facing it preferred Workbench afterward. Six started with the team's well-engineered Python reader. Its warning said “Different ledger”. Workbench showed the independent plan and receipt matched, named the conflicting assignment CSV and prompted a check of IDs and arms.

For routine work, reviewers liked the short Python report. It was the first reader opened in 26 of 32 sessions. Nine tried both and all nine preferred Workbench in the interview. All nine opened it second. The other 23 had firsthand experience of just one option. Choice of a second tool was voluntary and could reflect dissatisfaction with the first.

## What was measured

Two separate groups of 16 fresh model contexts, split evenly between GPT-6.3 Astra and GPT-6.2 Astra. Each got [one Finance job](task.md) with one of four synthetic packets and both readers in one of two listing orders. We recorded actions, froze the brief by digest, then asked [the same interview questions](interview.md). All 32 completed both steps. No human participants or changes to the existing practitioner pilot.

[Initial protocol](PLAN.md) · [Initial records](results.json) · [Repeat protocol](REPEAT.md) · [Repeat records](repeat_results.json)

| Group | First opened Workbench | Relied on Workbench alone | Python alone | Both | Preferred Workbench afterward |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0.5.0.dev13 | 3/16 | 3 | 9 | 4 | 7/16 |
| 0.5.0.dev14 | 3/16 | 3 | 8 | 5 | 8/16 |

| Task | Initial reliance W / P / both | Repeat reliance W / P / both | Preferred Workbench, combined |
| --- | --- | --- | ---: |
| Complete, new fee | 0 / 4 / 0 | 2 / 2 / 0 | 2/8 |
| Swapped assignments | 1 / 0 / 3 | 1 / 0 / 3 | 8/8 |
| Post-result override | 1 / 3 / 0 | 0 / 3 / 1 | 2/8 |
| Missing receipt | 1 / 2 / 1 | 0 / 3 / 1 | 3/8 |

By generation, initial and repeat Workbench preferences were 5/8 then 4/8 for 6.3 and 2/8 then 4/8 for 6.2. With Workbench listed first, 3/8 then 2/8 preferred it. With Python first, 4/8 then 6/8 preferred Workbench. All six Workbench-only users saw it second. Small groups, repeated model families and changed labels make differences hard to interpret.

## Decisions and limitations

All 32 filed the expected decision and reason. Each reported the saved effect, interval and gross target to at least cent precision, stated the missing-outcome limitation and gave a next step. The eight with complete evidence explained both net intervals and the lower-bound rule. The other 24 withheld the comparison. No one claimed to have replayed outcomes. In the first group H02 and H10 described the arithmetic as checked. The displayed intermediate terms allowed a manual calculation, but Python had stopped at the ledger mismatch and the first browser version showed only the implied multiplier. Their actions cannot establish that they independently checked the quantile.

All cases required holding expansion. We cannot measure erroneous withholding. The tasks also gave the fee rule explicitly. Participants chose between [captured text](capture.py) from a local Chrome session and output from [the team Python command](team.py) through identical controls. The fee action handled record loading and entry in one step. The actual reader requires file selection and typing. These sessions measure interpretation of specific outputs. They provide no human timing, point-and-click usability, installation or deployment evidence. The two builds and their menu descriptions differ. We cannot attribute changes in preference to the revision.

## What changed

- All four clean-case reviewers in the first group wanted the highest acceptable fee. The revised reader displays **$1.18** at cent increments. At $1.23 the estimate is $1.5637, but the lower limit is $0.9051 against a required $0.95.
- Several reviewers wanted a stronger hold, a precise request for the custodian and an owner for reviewing an override. The revised reader names the relevant record, explains what a fingerprint cannot reveal and separates arithmetic from permission to rely on the result. It independently recalculates both Welch limits from the summaries. The p-value remains a saved value.
- Both repeat reviewers who used Workbench for the clean case, H05 and H13, worried that someone might mistake the gross verdict for the fee decision. **0.5.0.dev15** puts both together and clears the net headline when evidence changes. This last display change has browser tests only.

## Check the records

Run `python -m benchmarks.report_reader.audit` from the repository. The study archive contains the separate captures, frozen briefs, activity logs, interviews and synthetic cases. Run `python -m benchmarks.report_reader.audit .` from its extracted root to reconstruct each desk, verify all packet hashes and compare the filed work with the records. The audit checks structure and integrity. Scoring the explanations required reading the submissions.

The [tests](../../tests/test_report_reader_study.py) generate matched reports independently, compare the saved estimates and verify all four outcomes. The generator removes the original outcome files. The [reader guide](../../docs/READER.md) explains how to check a real handoff.
