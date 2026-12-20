# Which checks did scientists add to their pandas notebooks?

**Most first sessions skipped both tools.** Seven of twelve simulated analysts wrote their own code. Several described a roster check they wanted without discovering the existing call. In a separate group with both toolkits’ examples visible, six chose Workbench. All 24 submissions kept the inherited cells intact. Every brief reached the expected decision and all 24 scripts ran in fresh IPython sessions.

These are simulations with synthetic data. They cannot establish human preference, speed or a causal improvement. Workbench and the examples changed between groups. All six GPT-6.2 Astra sessions in the first group used custom Python. In the follow-up five of the six GPT-6.3 Astra sessions chose Workbench and only one of the six GPT-6.2 Astra sessions chose it. Model behavior matters here.

| Job | First group · Workbench / team / custom | Examples · Workbench / team / custom |
|---|---:|---:|
| [Join before KPI aggregation](join.md) | 1 / 0 / 3 | 2 / 0 / 2 |
| [Two dashboard refreshes](refresh.md) | 0 / 2 / 2 | 1 / 1 / 2 |
| [Replacement after expiry](retention.md) | 2 / 0 / 2 | 3 / 0 / 1 |
| **Total** | **3 / 2 / 7** | **6 / 1 / 5** |

## How we tested

[First plan](PLAN.md) · [Examples plan](FOLLOWUP.md) · [Initial records](results.json) · [Follow-up records](repeat.json) · [Interview](interview.md)

Each new model context inherited the same two cells for its job. A named store index, unrelated repeated batch labels, categorical assignments and nullable amounts were already in use. The analyst could use either toolkit, both or neither. Both listing orders crossed both model generations for each task. The [team module](team_pandas.py) independently implemented a pandas guard, overlapping counts, elapsed-time checks and a numeric fingerprint with separate order tracking. Its scope was tailored to the supplied text labels and integer cents. Neither tool’s construction or installation cost was measured.

In the first group, four inspected both options, one inspected only team Python and seven reported exploring neither. We classified choices from substantive calls. Interviews followed the first submission, after hashing the files. Both groups had inline help. No one reported using external documentation or accessing helper implementations. Isolation depended on instructions and separate directories on a shared host. Timing was not measured.

## What held up under handoff

- **Eight guards** preserved the clean shuffled frame and blocked the combined defects, a missing store, an extra store, a duplicate and complete label reversal. A clean total alone could not detect the failed join.
- **Eight dashboard analysts** correctly withheld both deliveries and gave the two required deadlines. One Workbench user tried reading the deadlines as attributes, then reproduced the calculation manually. Two team users needed to expand wide tables.
- **Eight successor cells** ran in fresh namespaces with no original export in their working directories. All distinguished a matching order, a reorder, a keyed edit with zero net change, incomplete membership and missing evidence. The deposits stayed intact. The same-order fixture was prepared separately using the known matching rebuild and original order. These tests require a trusted schedule and independently protected record.
- **One reproducibility gap** remains in the first submissions. P09 defined a standalone classifier but the filed script never called it on the two rebuilds. Its brief was correct. In an additional check after the study, we ran each successor cell on the two issued rebuilds with the retained record. All eight reproduced the stated choice. Passing a clean rerun alone does not demonstrate that a notebook shows its reasoning.

## Where the interviews changed the product

| What happened | Response |
|---|---|
| P01, P04, P05, P07 and P08 asked for roster checks or examples without trying either toolkit. | The follow-up placed [both calls](followup.py) beside the inherited code. The [pandas guide](../../docs/PANDAS.md) shows a real result and the check in a chain. |
| P10 supplied zero counts by hand. P11 separated timing from delivery counts. | Clean roster audits include the same count keys. The delivery now exposes separate timing and assignment tables. |
| P03 and P12 caught every exception to hold unverifiable inputs. | S03, S09 and S12 used `errors="report"` and a single status expression. The four statuses directly match the task’s requested labels. This tailoring favors Workbench in the follow-up. |
| S01, S04 and S10 ran into object identity checks after `pipe`. S02 tried deadline attributes. | The later build shows a direct call, adds native deadline properties and exposes an explicit roster verdict on completed comparisons. |
| S09 and S12 asked how many stores changed. | A single retained fingerprint cannot count changes. The product keeps that limit explicit. The original or additional authorized evidence would be required. |

The most promising use is a small verification step a colleague can run alone. Roster and timing tasks still invite direct pandas because analysts can inspect every rule. A useful next test would hold both tool versions fixed and vary only whether users see a returned table, with a timed close and a realistic late correction. Keep that separate from the human pilot.

## Reproduce the checks

From the repository root, run `python -m benchmarks.pandas_choice.audit` to regenerate issued manifests and check the recorded choices. Run `python -m pytest tests/test_pandas_choice.py` for independent-tool parity on the supplied data. With the local evidence archive, pass the extracted root to the audit command to check each script, interview, output and replay by digest. The audit never executes participant programs.

The initial plan used 0.5.0.dev8. The follow-up used 0.5.0.dev9. All 24 submitted scripts ran again on 0.5.0.dev10 and reproduced their generated files. The latest changes have engineering checks only. The [frozen human pilot](../../examples/handoff_pilot/README.md) remains separate.
