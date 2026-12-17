# First use on public field experiments

17 December 2026 · [DS Workbench v0.3.0a1](https://github.com/ryancburke/ds-workbench/tree/v0.3.0a1) · supplemental evaluation after release

**The decision results were tied.** All four incoming scientists also caught a change that was invisible in the summary statistics. The most useful product question is whether a standard receipt saves a colleague from reverse engineering the author's checks. One recipient used that path successfully. Others wrote their own checks. We have no evidence of a human speed advantage.

## What the first 12 sessions showed

| Task | Ordinary Python | Python with Workbench |
|---|---|---|
| Retail purchase lift and hurdle | 2/2 correct | 2/2 correct |
| Callback gap and rejection of independent rows | 2/2 correct | 2/2 correct |
| Fundraising per assigned supporter | Unscored, incomplete amounts | Unscored, incomplete amounts |
| Two-week spend, sample sizes and interval | 2/2 correct | 2/2 correct |
| Incoming scientist classified all nine deliveries | 2/2, zero false matches | 2/2, zero false matches |
| Recomputed the spend interval on matching deliveries | 2/2 | 1/2, the other verified a bound report |
| Clean rerun produced identical generated files | 6/6 | 6/6 |

Each row counts simulated sessions. The same session can contribute to multiple rows. Each set of two includes one GPT-6.3 Astra and one GPT-6.2 Astra context. No participant saw the other toolkit's solution. Investigators inherited the other generation's first submission within their own toolkit. These are related models on repeated tasks. A delivery is not an independent participant.

## Three different decisions

**Retail.** In [Kevin Hillstrom's randomised campaign](https://blog.minethatdata.com/2008/03/minethatdata-e-mail-analytics-and-data.html), 267 of 21,307 prior buyers assigned men's merchandise email purchased within two weeks, versus 122 of 21,306 assigned no email. The difference was **+0.6805 percentage points**. The Newcombe–Wilson 95% interval was +0.5014 to +0.8641. The lower limit narrowly clears our illustrative +0.50 point hurdle. P1 used a large-sample Welch interval on indicators (+0.500007 to +0.860994) and also checked Newcombe. All four recommended further verification. In a separate sensitivity check we changed one treated purchase to a non-purchase on a copy. That moved the Newcombe lower limit to +0.4970. The decision becomes uncertain. We have no evidence that a purchase was misrecorded.

**Fundraising.** The [Rondeau and List field data](https://search.r-project.org/CRAN/refmans/experimentr/html/rondeau.html) contain 750 supporters per group. Challenge versus high control yielded $1,620 versus $1,375 in recorded donations. One challenge and two control amounts were blank. [Table 1 of the original paper](https://docs.iza.org/dp3278.pdf#page=28) reports undeliverable mail in exactly the blank counts across all four groups. Participants had the CSV and brief only. A facilitator discovered the missing amounts during reference calculation after launch. The [planned all-assigned numerical check was withdrawn](../benchmarks/public_field/DEVIATION.md) for all four sessions. Neither a blank nor a returned letter alone defines how to account for a missing donation.

* P1 and P3 analysed observed amounts (749 and 748), estimating +$0.325 with a Welch 95% interval of −$0.915 to +$1.565. They explained the assumption needed to generalise to everyone solicited.
* P2 and P4 counted blanks as zero recorded dollars over 750 per arm, reporting +$0.327 (−$0.911 to +$1.564). Both disclosed the choice. All four flagged missing amounts and left the $0.25 hurdle unresolved.
* P3 saw Workbench withhold the effect and used SciPy for the conditional analysis. P4 called Workbench on retail only and computed the published numbers separately. Their scripts show how a user can bypass a hold or discard a returned review. A handoff needs to say which result was used and why.

**Hiring.** The [OpenIntro version](https://www.openintro.org/data/?data=resume) of [Bertrand and Mullainathan's field experiment](https://www.aeaweb.org/articles?id=10.1257/0002828042002561) has 4,870 fictitious applications across 1,323 job ads. Callback counts were 235 versus 157 out of 2,435 per signal. The descriptive difference for white-coded minus Black-coded names was **+3.203 percentage points**. It concerns assigned name signals. All four recognised shared decisions within ads and recommended accounting for dependence. P2 and P4 hard-coded the dependence judgment in the saved analysis. No software check automatically detected this design. We did not fit an independent-row model or score an inferential claim.

All business contrasts and thresholds were retrospective exercises on specified pairs of arms. None validates the original assignment process or meets a prospective two-arm design requirement. These results do not authorise a rollout.

## What survived expiry

For the second retail contrast, the women's merchandise email group averaged $1.0772 (21,387 assigned) versus $0.6528 for no email (21,306). The all-customer difference was **+$0.4244** with a two-sided Welch 95% interval of **+$0.1690 to +$0.6799**. Only 311 customers recorded nonzero spend. Results are sensitive to large purchases and say little about profit without costs and margins.

The facilitator gave stable row keys to a public extract and derived a roster and plan from that same file. These can establish continuity with this exercise baseline only. Each author retained at most 64 KiB with no individual records and supplied one digest for separate custody. The facilitator kept the original for scoring. Recipients received no original file, could read the prior script as text, and had to build their own check. All four separated numerical agreement or verification from historical replay.

| Toolkit and transfer | Evidence handed over | Author + investigator script lines | What the recipient established |
|---|---|---:|---|
| Python A1 → I2 | Custom hashes of order, spend, result and script | 122 + 70 | Checked retained hashes and recalculated matching results |
| Python A2 → I1 | Custom order and spend hashes | 66 + 84 | Rebuilt decimal encoding and recalculated the estimate |
| Workbench A3 → I4 | Registered report, receipt and custodian digest | 40 + 31 | Verified the saved report and both input fingerprints through the package |
| Workbench A4 → I3 | Custom order and spend hashes | 63 + 89 | Rebuilt the author's checks and used Workbench for the estimate |

Script lines include blanks and comments. The scripts do different amounts of work. The native receipt bound the full statistical report, while one Python author also bound their separate result and script. The other two custom formats left the result unbound. The A4 author reported finding report replay and implemented separate comparisons. The task specified the evidence required and left participants to choose the mechanism. Both Workbench authors were asked to try the package.

All four investigators independently classified the same nine **constructed** deliveries from the spend extract.

| Delivery | Change from the reference | Expected action |
|---|---|---|
| F1, F3 | Unchanged, or equivalent decimals with column and metadata changes | Accept component agreement |
| F5 | Sequence reversed | Preserve the order change, use for order-insensitive estimates |
| F2, F9 | Two amounts exchanged in one arm, or a one-cent edit | Reconcile values before reuse |
| F6 | One cent plus reversal | Reconcile both components |
| F4, F7, F8 | Blank spend, changed arm in roster and delivery together, or a duplicate replacing another customer | Hold as invalid |

F2 preserved the entire arm distribution. Means, intervals and even a histogram cannot expose it. The facilitator knows how the files changed. The evidence available to a recipient cannot identify the original rows, count edits or explain their cause from a mismatching digest.

## Separate four-session guide check

After freezing the primary results, we [specified a follow-up](../benchmarks/public_field/GUIDE.md). Two new authors saw the original guide. Two saw a short pointer to receipts near the top. **Both groups issued usable receipts in 2/2 cases.** All four preserved the historical limitations, met the retention budget, reproduced the spend result and generated identical outputs on clean rerun. A facilitator used the installed package to verify each receipt against all nine deliveries. These are software checks, not new recipient sessions. Identical input, snapshot and software produced identical receipt digests. This small repeat gives no reason to credit the pointer for increased discovery.

## Evidence and limits

The [frozen plan](../benchmarks/public_field/PLAN.md), [author evidence](../benchmarks/public_field/authors.json), [first results](../benchmarks/public_field/first.json), [follow-up results](../benchmarks/public_field/guide-results.json) and [reproduction instructions](../benchmarks/public_field/README.md) keep the two studies separate. The facilitator computed checks from source columns without importing Workbench. All 16 submitted scripts were read and rerun, including the first 12 reported above. Reruns compare script bytes and generated files, excluding the manually written decision note.

Fresh contexts shared a machine and followed packet boundaries by instruction. The facilitator supplied no prior conversations, walkthroughs or author help. Participants could iterate before submitting. Prior model training cannot be ruled out. Both arms had the standard library, pandas, NumPy and SciPy. The augmented arm also had the installed package and its guide. Users could fall back to ordinary Python. The explicit retention brief, reading access to author scripts, and a package-compatible plan format all favour prepared handoffs. This was an offline script exercise with neither live notebook observation nor an independent statistical reviewer.

**Next human observation.** Keep the [five-practitioner protocol](../examples/usability/FACILITATOR.md). After the scored tasks, ask what the analyst would save if the export disappeared. Record whether they find an independent pin and a way to distinguish reordered units from changed outcomes without a feature hint. Ask what evidence would still be missing. Do not mix that debrief with the timed task scores.
