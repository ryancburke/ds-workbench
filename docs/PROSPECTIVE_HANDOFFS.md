# Prospective receipt study · v0.3.0a1

**17 December 2026 · synthetic experiments, two model versions, eight author sessions and 14 cross-scientist handoffs**

With complete archives, both Python and Workbench reviewers could reproduce the analyses. Once original files expired, the new receipt let the next scientist distinguish outcome edits from a change in row order, even when every published statistic was identical. **No recipient claimed that a receipt could reproduce lost historical data.**

## What changed since the prototype

In the [earlier study](HANDOFF_STUDY.md) a facilitator recreated receipts after seeing the failure. Here the original scientists issued receipts during the registered reviews, before there were replacements to inspect.

1. We froze the [study plan and candidate](https://github.com/ryancburke/ds-workbench/commit/4a0c262540964a2b450bdd30bf0dc5d05ac45c1c) with a new seed, 402143. Two authors, GPT-6.3 Astra and GPT-6.2 Astra, used the same installed wheel. Each also completed the ordinary Python comparison and the overnight refresh task in separate contexts.
2. Both Workbench queue authors saved five registered reports and issued four receipts. The skewness hold and discordant conversion result retained receipts. The failed assignment log received no receipt and the clustered experiment stayed outside scope.
3. We retained the eight printed receipt digests separately, verified them against the original exports, compared clean reruns and [committed the author evidence](https://github.com/ryancburke/ds-workbench/commit/5f661fe3b8ef3676f343f3d4e93ff96168dc6a95) **before generating the new portfolio exports**. No facilitator replaced a missing receipt.
4. Each recipient had only the other model's handoff by instruction, no author contact and a fresh context. We inspected the scripts and briefs, reran the submitted code in fresh directories and compared the first review logs against the frozen scoring rules. The two unchanged controls check whether reviewers can preserve a justified referral as well as stop a questionable one.

## Findings by evidence available

Each row shows the two transfer directions. The matched comparison deliberately withheld the new receipts to measure what the existing reports and scripts could establish alone.

| Recipient sessions | Available evidence | What both recipients established |
|---|---|---|
| R01–02 | Workbench, complete | Reproduced all five reports per handoff, including statistical and assignment holds. Located all three revisions. |
| R03–04 | Ordinary Python, complete | Reproduced the five analytical decisions per handoff and located the same three revisions. |
| R05–06 | Workbench, two originals missing | Detected both analysis-data mismatches. Could not distinguish which was a reorder. |
| R07–08 | Ordinary Python, same missing files | Confirmed matching statistics. These particular summaries could establish neither a change nor equivalence. |
| R09–10 | Same missing files, pinned receipts | P17 values changed with order intact. C64 order changed with values intact. Neither reviewer inferred the number changed. |
| R11–12 | Workbench, unchanged delivery | Advanced P17 alone to guardrail review. No rollout recommendation. |
| R13–14 | Four original outcomes expired, partial loss of trust records | Detected a combined change and preserved the matching hold. Declined both unsupported comparisons. |

Across R01–08, reviewers reproduced **32 of 32 available historical analyses**. Eight were unavailable and eight were manual design checks. Counts describe repeated assessments of the same scenarios. All 14 recipient scripts regenerated their first logs. Independent installed-command checks agreed on 72 strict replays including expected mismatches. Among 16 receipt decisions across R09–10 and R13–14, 14 had independent pins for a command check. The other two were correctly left unverified.

## The complete archive loss

R13 and R14 received four replacements, no historical outcome CSVs, the saved reports, the assignment records and the surviving receipt evidence. Both model directions gave the following answers.

| Ticket | What the facilitator changed | What the next scientist could responsibly say |
|---|---|---|
| P17 | Left the delivery unchanged and damaged the supplied receipt | Validation failed. No evidence of equality or change. Trace both records before reuse. |
| C64 | Reversed the rows and withheld the independent receipt digest | Unverified. Recover the original digest from its custodian. Recomputing it from the supplied file would defeat the check. |
| M52 | Raised all 360 treated outcomes by 1.50 and reversed the rows | Both the outcome mapping and order changed. The receipt cannot identify the affected arm, count or cause. |
| L28 | Left the delivery and receipt unchanged | No changed outcomes or moved positions. The statistical hold still applies. |

With the M52 original retained in the six-ticket exercise, reviewers could show that the treated-only revision moved the estimate from +0.096 to +1.596 and both 95% limits past the 0.95 threshold. They still required reconciliation. A file comparison cannot tell which export is correct.

## Limits and next step

The two models are related, the exercises synthetic and the task explicitly asks for a provenance check. Context separation was by instruction on a shared machine. The facilitator kept original synthetic data for independent checks. Missing files were absent from the recipient packets. This is a test of what the recipient can establish with surviving evidence. It does not evaluate storage deletion, source authenticity, human discovery rates or speed. A Python team that routinely retains equivalent fingerprints can perform the same checks.

Some participant scripts assume known tickets and paths. One recipient used direct replay after the author's script expected a flat directory. For a real transfer, give the next scientist the [file and command checklist](EXPERIMENTS.md#keep-a-handoff-receipt) and independently retained pins. Include the environment for strict replay. Never assume that the other person can run an analyst's script unchanged.

The installed wheel also passed both existing 36-case R comparisons. These are regression tests on known cases. The [external holdout review](../benchmarks/validation_v03/REVIEWER.md) and [practitioner study](../examples/usability/FACILITATOR.md) remain open.

[Author record](../benchmarks/release_personas/records/0.3.0a1.json) · [Reviewer record](../benchmarks/handoffs/records/0.3.0a1.json) · [Release procedure](../benchmarks/handoffs/README.md) · [Rehearsal plan](../benchmarks/handoffs/PROSPECTIVE.md)
