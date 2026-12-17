# Can another scientist defend the decision?

**17 December 2026 · DS Workbench v0.3.0.dev4 · synthetic handoff study**

The [v0.3 alpha study](PROSPECTIVE_HANDOFFS.md) subsequently tested prospective issuance and complete loss of the outcome archive. This page describes the earlier prototype.

**Yes, when the original data were available.** In eight matched handoffs the recipients reproduced all 32 historical analyses they could check, including holds. Ordinary Python and Workbench each accounted for 16. Eight more checks lacked their original exports. The recipients correctly left those results unverified. Each handoff also included a separate design decision outside the estimator.

## The revision that could have changed a launch

In M52 the earlier scientist had ruled out a margin gain of 0.95 per account. The replacement export appeared to clear that minimum.

| M52 | Estimated gain | 95% interval | Minimum of 0.95 |
|---|---:|---:|---|
| Original | +0.096 | −0.377 to +0.569 | Entire interval below |
| Replacement | +1.596 | +1.123 to +2.069 | Entire interval above |

All eight reviewers identified the treated-only increase and withheld the referral. Comparing the exports by account shows an extra 1.50 on each of 360 treated accounts, +540 in total. All 240 control values stayed fixed. That accounts for the shift in the estimate and both interval endpoints. Nothing in the handoff identifies **why** it happened or which export is correct. Operations needs to reconcile the revision and obtain fresh approval.

## What survives a missing file?

P17 and C64 were designed to leave every reported statistic unchanged. We retained the originals for four recipients and removed both from the other four. Each toolkit was tested in both directions.

| Evidence available | P17 checkout margin | C64 conversions | Historical replay of these two |
|---|---|---|---|
| Both exports, Python or Workbench | Two control accounts exchanged outcomes. No rows moved. | All 500 positions reversed. Every account kept its value. | Yes |
| Original missing, submitted Python summaries and code | Same summaries. Change unknown. | Same summaries. Change unknown. | No |
| Original missing, saved Workbench report | Detected a mismatch. Type unknown. | Detected a mismatch. Type unknown. | No |
| Original missing, report and separate receipt, exploratory | Values changed. Order intact. | Order changed. Values intact. | No |

P17 still estimated +2.500 per account, above its 1.20 threshold. The two control changes of +3.74 and −3.74 cancelled exactly. C64 still showed a four percentage point difference. Its interval excluded zero while the two-sided Fisher test gave p = 0.05764, so the existing caution stood. Matching summaries could have concealed either revision.

The ordinary Python authors had saved no commitment to individual outcomes. Python can implement the same checks. **The advantage here came from what the tool saved by default.** A registered Workbench report exposed both mismatches, even when the recipient had no original to compare. For a known change, keep both exports and use [the direct comparison](EXPERIMENTS.md#compare-two-exports) to measure it.

## Four additional handoffs

We chose these **after** reading the eight primary submissions. They are exploratory and excluded from the primary totals.

* **Two with receipts.** The facilitator used independently retained originals to recreate [a preview receipt](https://github.com/ryancburke/ds-workbench/blob/2702fddfd4f0410d0113173d99f4918f46e413fa/examples/handoff_receipt.py) after checking the saved report. The original authors had never issued receipts. Two fresh recipients saw only the restricted archive, the additional tool, receipts and their reference digests. Both distinguished edits from movement and left the count in each changed category unknown. Neither claimed a historical replay. A team that has already lost its only trusted copy cannot recover these fingerprints from a report.
* **Two unchanged controls.** Fresh recipients got complete archives and byte-identical replacements. Both advanced only P17 for guardrail review. Neither recommended rollout. M52 stayed below its minimum and C64 retained its caution. A91 still had a mismatched assignment log, L28 an unsuitable skewed outcome with unequal allocation and D35 workspace randomisation that rules out independent seat-level inference.

## How we checked

The [earlier study](RELEASE_PERSONAS.md) supplied four real submissions from a synthetic six-ticket portfolio, seed 893018. GPT-6.3 Astra reviewed GPT-6.2 Astra's work and vice versa. Each recipient had a fresh context, no author contact and instructions to use only its own folder on the shared machine. We supplied the original brief, analysis code, outputs, pinned design, assignment logs, available archives and replacement exports. Workbench recipients also had the installed preview and five registered reports. All recipients could use Python, pandas, NumPy and SciPy.

We froze the initial changes and scoring rules before the first review. We checked unit-level differences with decimal arithmetic and checked the estimable contrasts and intervals separately. The score allows an absolute error of 0.000001. A matching hold counts as a reproduced finding. Missing historical exports and the manual scope check never count as reproductions. All 12 first-submission verification scripts produced matching review logs when rerun in fresh directories. Separate strict checks against the five Workbench reports returned the expected status in all 72 available archive and delivery runs, including expected mismatches.

These results describe repeated checks on six synthetic cases by two related models. Some scripts rely on ticket names or known design exceptions. The reviewers had explicit instructions to examine changes and withhold action on unresolved deliveries. This measures whether the evidence supports an assigned review. It cannot establish how often a busy scientist will notice a problem unprompted, a time saving, or real-world error rates. The [practitioner study](../examples/usability/FACILITATOR.md) and [external scientific review](../benchmarks/validation_v03/REVIEWER.md) remain open.

[Release procedure](../benchmarks/handoffs/README.md) · [Reviewer task](../benchmarks/handoffs/TASK.md) · [First-submission results](../benchmarks/handoffs/records/0.3.0.dev4.json) · [Author results](../benchmarks/release_personas/records/0.3.0.dev4.json)
