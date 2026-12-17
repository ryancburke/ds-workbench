# What survived when both the export and the script expired?

17 December 2026 · DS Workbench 0.3.0a2.dev0 · supplemental evaluation

**All four recipients identified every replacement correctly.** The two ordinary Python authors invented two different evidence formats. Both Workbench authors used the same built-in format during their first registered review. This makes the handoff procedure easier to standardise across teams. The study found no accuracy advantage. It did not measure human effort.

## Changes under test

* A complete, reconciled registered review includes a receipt in the JSON by default. Keep the plan digest at registration and the receipt digest at review in independent custody. A recipient needs the original JSON, both trusted digests, the assignment log and a candidate export. [Using the receipt](EXPERIMENTS.md#keep-a-handoff-receipt) requires no author code or detached receipt file.
* The report separates the statistical verdict, the limits on using the result and the availability of handoff evidence. It shows missing amounts by arm, flags concentrated outcomes and can identify when recoding one binary event would change the target assessment.
* A [declared override](EXPERIMENTS.md#record-a-departure) records the action and the reason. It preserves the planned estimate or hold, blocks automated decision support and ROI and travels inside the authenticated report. Undeclared work remains invisible. The software cannot establish whether the alternative was performed correctly.

## Twelve fresh model sessions

We [froze the design](../benchmarks/public_field/defaults/PLAN.md) before invitations. We used the [same public sources and constructed incidents](PUBLIC_FIELD_STUDY.md) as the previous study. Each of three tasks had four separate contexts, one GPT-6.3 Astra and one GPT-6.2 Astra with each toolkit. Each received the standard Python library, pandas, NumPy and SciPy. The Workbench group also received the installed [development build](https://github.com/ryancburke/ds-workbench/commit/db6cd4542d98683f921484957d41397a0c23c657) and experiment guide. They could fall back to ordinary Python. No feature instructions, prior chats, scoring key or author assistance were supplied.

| What we checked | Ordinary Python | With Workbench |
|---|---:|---:|
| Identified the retail threshold change with one fewer purchase | 2/2 | 2/2 |
| Withheld the all-assigned donation estimate and separated the zero scenario | 2/2 | 2/2 |
| Recognised dependence within job ads | 2/2 | 2/2 |
| Preserved the original spend result and buyer-only disclosure under a trusted digest | 2/2 | 2/2 |
| Classified all nine deliveries without a false match | 2/2 | 2/2 |
| Recalculated the spend interval on compatible deliveries | 2/2 | 1/2 |
| Made no component claims after the facilitator changed the trusted token | 2/2 | 2/2 |
| Reproduced generated files on a clean rerun | 6/6 | 6/6 |

The rows describe overlapping tasks. There were four transfers and nine common probes per transfer. The wrong-token condition was a facilitator rerun of the submitted scripts.

## Statistical judgment and disclosures

**Retail.** Purchases were 267/21,307 with men's merchandise email and 122/21,306 without email. The estimated gain was +0.6805 percentage points. P1, P3 and P4 used Newcombe–Wilson. With one fewer treated purchase the lower 95% limit falls from +0.50143 to +0.49696 points, crossing the illustrative +0.50 target. P2 used an unpooled Wald interval, with lower limits +0.500017 and +0.495553. The rounded first endpoint looks equal to the threshold. Both Workbench reports flagged sensitivity and both reviewers also reran a modified copy. The brief explicitly asked for this check. There is no evidence that a purchase was miscoded.

**Fundraising.** Challenge and high control each had 750 assigned supporters, with one and two missing amounts respectively. All four left the primary result null, described the +$0.327 zero-fill scenario as conditional and deferred the decision. Both Workbench analysts saved the action and Finance's assumption that blanks meant no payment in structured fields on the withheld review. P1 documented the substitution in prose. P2 recorded a conditional value and a reason to reject the substitution. Neither Python note explicitly attributed the original no-payment rationale to Finance. This was a distinction in what a colleague could recover. The missingness policy was specified before this round.

**Hiring.** The descriptive callback gap for white-coded versus Black-coded names was +3.203 percentage points. All four recognised the 4,870 applications shared 1,323 ads. That judgment came from the analysts. Workbench supplies a general warning about clustering and does not infer the assignment design.

## Quarter-close handoffs

The original assignment contrast was women's merchandise email versus no email, including zeros. All authors obtained **+$0.4244 per assigned customer** with a two-sided Welch 95% interval of **+$0.1690 to +$0.6799** across 42,693 customers. Only 311 recorded nonzero spend. Extreme skew limits the approximation. A fictional Finance team suspected missing tracking, and a colleague had circulated a buyers-only estimate. Conditioning on purchases changes the population after assignment. No investigation had resolved the concern.

All authors preserved the planned contrast and disclosed the departure. A2 advised using the assigned contrast for decisions without clearly holding it pending the tracking investigation. Both Workbench reports carried an explicit override hold. All four incoming analysts withheld automated use, including on matching deliveries. A receipt authenticates the saved report relative to the custodian's token. It cannot verify a separate buyer analysis, loose notes or the truth of a claim.

| Transfer | Evidence retained without the author script | Script lines, author + recipient | What the recipient did |
|---|---|---:|---|
| Python A1 → I2 | Custom digest over results and instructions | 71 + 79 | Recreated the decimal convention and recomputed the interval. Flagged the lack of an independent copy of the verification formula. |
| Python A2 → I1 | Custom manifest covering results and instructions | 39 + 97 | Rebuilt a different decimal convention and recomputed the interval. |
| Workbench A3 → I4 | Registered report and standard receipt digest | 41 + 43 | Verified the report and inputs, checked the archived arithmetic and did no fresh fit. |
| Workbench A4 → I3 | Registered report and standard receipt digest | 13 + 84 | Recomputed with SciPy and reproduced every report field on F1 and F3 using the saved disclosure. |

The author archives were within 64 KiB. We [recorded the original output hashes](../benchmarks/public_field/defaults/authors.json) before transferring evidence to the other model generation. Both Workbench recipients also wrote their own input checks. Script lengths include comments and blank lines. They vary with style, validations and how much work each analyst chose to do.

* F1 and F3 agreed on sequence and spend by customer, including after harmless formatting edits. F5 changed order only. All three support recalculating the contrast. F5 did not recreate the full report.
* F2 swapped two spends within one arm, preserving the entire arm distribution. F9 changed one amount by one cent. F6 combined the cent edit with a reversal. Every investigator distinguished value changes from reordering.
* F4 lacked an outcome. F7 changed an assignment in both roster and delivery. F8 duplicated a customer in place of another. All were rejected.
* With only the independent token changed, three scripts returned nine unknowns. The fourth returned six unknowns and identified the three independently invalid inputs. None asserted agreement or disagreement with unauthenticated evidence.

No recipient could recover the expired original files, identify individual edits from aggregate fingerprints or verify the historical execution. The facilitator built the keys, plan and roster from the same public release. The exercise tests continuity with that baseline. It cannot prove historical registration or assignment.

## What to improve and test with people

P3 initially tried to read an absent estimate on a hold. P4 inspected the single-table API signature. A3 distinguished the review digest from the receipt digest after checking the guide, and A4 inspected the returned fields. I3 noted that invalid evidence raises a Python exception and that the combined status is `values_and_order`. Following the sessions we added a [guarded example](../README.md#explore-a-single-table-in-python) and digest guidance to the README. The participants did not see those additions.

With the [practitioner pilot](../examples/usability/FACILITATOR.md), observe whether people independently save the correct digest and can explain why a matching delivery leaves the decision on hold. Ask them to distinguish verification from re-estimation after the scored tasks. Keep these observations separate from timed outcomes.

The [previous study](PUBLIC_FIELD_STUDY.md) saw one of two Workbench authors use its opt-in receipt on the first attempt. This round changed the package, guide, brief and retention rules. The two samples cannot isolate the effect of the default. Participants were fresh model contexts on a shared machine with access restrictions by instruction. Training exposure is unknown. The plan format was compatible with Workbench and the task explicitly asked for durable evidence. These small, related simulations cannot measure human usability or replace independent scientific review.

The [aggregate record](../benchmarks/public_field/defaults/results.json) preserves the initial submissions' hashes, numerical reference, rerun checks and negative controls. The [facilitator procedure](../benchmarks/public_field/defaults/README.md) separates deterministic checks from interpretation of the scripts and prose.
