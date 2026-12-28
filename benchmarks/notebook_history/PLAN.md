# What changes when the prior notebook is available?

Freeze the [messages](dispatch.md), [cases](prepare.py), [input hashes](inputs.json), [interview](interview.md), [team reader](team.py) and [runner](runner.py) before issuing tasks. Use 16 fresh contexts with no shared history, one per combination of four job pairs, both listing orders and GPT-6.3 and GPT-6.2 Astra. Each analyst handles two decisions in succession. Keep the existing human pilot frozen.

## Design

1. Show only the courier job. Its Markdown menu offers both installed libraries and custom pandas. Both examples mention how to reopen one definition in a notebook. No instructions to select a tool or to plan for another assignment.
2. Lock the filed notebook, brief and call log by hash before issuing payments. Supply an identical copy of that analyst's own notebook as courier.ipynb, with an optional command to view their previous cells. No example, named tool, suggestion to reuse, or interim feedback in this second job. A fresh directory and interpreter keep previous variables and CSVs unavailable. The same analyst retains the conversation. All constraints on folder access are by instruction on one host.
3. Lock both deliverables before the interview. No replacements after failures. Distinguish tool choice from stated preference. Use the same interview for all.

The primary measure is the number who **execute a check reopened from their earlier notebook** on payments among those who used the same library for courier. Report both the numerator and denominator for each library, and the counts across all 16. Verify the reopened definition actually reaches the decision. Separately count any repeat use of the tool including a new definition, prior cell views via the command, switches, custom pandas, scratch calls and failures. Consider both libraries if both were used. Analyze by task pair, listing order and model. The first examples can influence later choices, so this measures voluntary reuse with access and prior exposure. There is no estimate of unaided recall, human productivity, long-term retention or a causal comparison with the previous exercise.

Read the decision briefs and submissions against the withheld key. Review submitted code before executing it offline. Require successful fresh replay with unchanged starter cells, outputs and tracked calls. In separate copies change the binding facts. For a held payments file first restore eligibility, then independently remove either approval, introduce an assignment error where applicable, or move each timed cutoff one second early. For a clean payments file challenge the same gates directly. Retain the prior notebook for these checks. Check that the inherited margin calculation runs only when eligible. Track errors separately. A correct gate cannot establish the validity of the measurements or the written explanation.

## Fixed tools

- Workbench 0.5.0.dev20 from `52b34761ac746499fb5044cfdec314ecc705c69e`, wheel SHA-256 `e02d3e46c162ab4408c1f044fa24823da2f139e503047547ee060e360611ec76`.
- Team Python uses the earlier independent [pandas functions](../pandas_choice/team_pandas.py), [operations checks](../notebook_return/ops.py) and [reusable rules](../check_reuse/team.py) with a new independent reader for literal team rules. Both support named indexes, changing durations, additional Boolean evidence, and a live guard. Compare both options on every issued and modified input before fielding.
- CPython 3.12.12, IPython 9.12.0, pandas 3.0.6, NumPy 2.5.4 and SciPy 1.18.0. Real notebook cells via the [text interface](../check_reuse/runner.py). No graphical notebook affordances. The input manifest digest is `5a5298f8fd41c128b8d6c06cc0a896fecbd70d93cfbb450a3fd3617901761974`. The personalized previous notebook is verified separately against the first submission.

## Withheld key

- Use the earlier [roster, timing and totals key](../check_reuse/PLAN.md#withheld-key) with one change. All payments files have their own signed source approval. The unsigned condition now has pending Finance clearance on latest. The draft always has Finance clearance. Both approvals are mandatory.
- Join → swap adds Finance and holds for two wrong labels. Join → boundary adds timing and Finance and passes exactly at both thresholds. Lag → unsigned changes both durations and holds for Finance alone. Lag → fixed removes the timing calculation and passes with both approvals. All second files have a new ID name and a named index.
- With all 16 pairs there are 32 original decisions and 92 changed-input probes. Pairs are linked to decisions, and model-generated responses can be correlated.
