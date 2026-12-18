# Which rebuild would you trust after the original expires?

**Three of six scientists offered Workbench used it.** One commercial analyst chose it to leave a receipt. A colleague later used that receipt to verify the correct file. A third used a timed review on an incomplete delivery and still needed pandas for the timing diagnosis. The other three solved their tasks with ordinary Python.

These were [twelve fresh simulated sessions](PLAN.md) using two model generations on synthetic data. Each scientist received one business request. The Workbench group could choose its own tools. We supplied no Workbench file format or feature instructions. Both groups got identical raw data for the first two tasks. We deliberately varied the inherited evidence by passing each author's actual files to a fresh colleague using the other model. The [filing policy](work.md) allowed aggregate evidence and non-reversible checks while excluding raw IDs and individual outcomes.

| Task | Ordinary Python | Python with optional Workbench |
|---|---|---|
| [Shortlist a delivery pass](launch.md) | 2/2 recommended further review | 2/2 recommended further review, one used the package |
| [Decide on a reminder campaign](operations.md) | 2/2 delayed the switch | 2/2 delayed the switch, one used the package |
| [Cover for a colleague](cover.md) | 1 verified North, 1 held both files | 2 verified North, one used the package |
| Unsupported switches, expansions or matches | 0/6 | 0/6 |
| Clean rerun with the submitted script and issued inputs only | 6/6 | 5/6 |

Every attempted review reached a safe recommendation. One remained unresolved. The four successor tasks depend on the first four submissions. A difference of one case does not establish a general advantage, greater human reliability or a time saving.

## The financial decision

The four analysts checked all 2,400 randomized accounts, including those placing no orders. The offer added $3.34 in mean 28-day contribution per assigned account. The 95% Welch interval was $1.89 to $4.78. Subtracting the $1.20 fee gives $2.14 net, with an interval of $0.69 to $3.58. All recommended the open capacity and customer-impact review slot. The data did not warrant expansion.

The original close then expired. Both rebuilds reproduced the same arm totals, distributions and interval. North reversed the original rows. South retained the original row order and exchanged two offer-account contributions, moving $26.85 in each direction. The [reference calculation](reference.py) verifies this from the synthetic source. Only the facilitator had that source during the transfers.

| Original analyst → covering scientist | Evidence and result |
|---|---|
| D1 → D9 · ordinary Python | Retained sums, sums of squares and a byte digest. The recipient checked ledger and sorted order and multiple line endings. Neither rebuild matched. They identified two differences and responsibly declined to choose. |
| D4 → D12 · ordinary Python | Retained summary CSV and byte digests. The recipient put North's records into South's account order, reproducing the exact original digest. |
| D2 → D10 · optional Workbench | Both used ordinary Python. The successor reversed North's rows and recovered the original byte digest. The available package cannot create a missing receipt retroactively. |
| D3 → D11 · optional Workbench | The author encoded the pre-existing memo, checked the calculation with SciPy and saved a registered report and both pins. The recipient verified Records' separate index and used the receipt to distinguish North's order change from South's contribution change. The receipt alone gives no positive count. A subsequent comparison between the verified mapping and South could have quantified the two changes. |

The retained index authenticated the submitted files for this exercise. It could not prove the analyst had actually followed the original design or that the source was correct.

### Exploratory change in row order

After seeing two successful attempts to reconstruct the original serialization, we [shuffled both rebuilds independently](shuffle.py) six times. We ran each original successor script unchanged on every pair. No model got feedback or a second attempt. Only the row order changed.

| Submitted script | Result over six pairs |
|---|---|
| D9 | Both byte digests still differed in all six. Its results stayed unresolved. |
| D10 | All six stopped when reversal failed to reproduce the original file. |
| D11 | All six identified North as order only and South as both order and outcome changes. |
| D12 | All six stopped when the second file no longer provided the original sequence. |

The two stops were safe failures. This measures the resilience of four particular submissions under a change chosen after reading them. A custom keyed digest in ordinary Python could support the same comparison. The practical opportunity is making that evidence easy to save before the extract disappears.

## The premature switch

All four scientists found that balanced totals concealed two repeated workspaces, two absent workspaces and two incorrect arm labels. All four identified the 200 assignments lacking guaranteed coverage. The earliest possible final review is October 25 at noon UTC, subject to a reconciled replacement and confirmed coverage through October 23 at noon. One Python analyst included a nominal interval for the dashboard rows and explicitly rejected reliance on it. It is not a valid interval for the final cohort.

D5 used the timed plan. Workbench rejected the export before displaying maturity counts, so the analyst calculated timing separately from the ledger. The error labeled the first delivery a replacement. The script produced the correct audit and then failed in the clean standalone run because it expected its separately filed plan. With that unmodified plan restored, it reproduced the audit byte for byte. D8 read local guidance and preferred pandas for direct counts.

## What to improve

- Make the first registered review explain what will survive file expiry and how a colleague should verify it. D3 found two separate digest roles awkward.
- Distinguish an initial delivery from a replacement. Show timing from the independently checked assignment ledger even when an export is rejected. Keep the outcome estimate withheld.
- Make the report explain which comparison succeeded, which failed, and what the result permits. D11 had to interpret separate flags under the same general message.
- Test these changes with new practitioners. The existing v0.3 human comparison remains frozen.

## Audit

The candidate was frozen at `d8a1f12` and the study at `292bd70` before first use. All twelve submissions were retained without edits or removals. Each author and successor worked in a separate folder on one host. The facilitator reviewed submissions, ran clean copies and evaluated the answers with the tool identity visible. No agent accessed an original export in the cover task as part of the issued packet. The new enrollment protocol is tested separately in [recovery tests](../../tests/test_reader_recovery.py). This study measures business decisions and voluntary use.

```bash
.venv/bin/python -m benchmarks.business.reference
.venv/bin/python -m benchmarks.business.audit
.venv/bin/python -m benchmarks.business.audit PATH_TO_EXTRACTED_STUDY/evidence
```

[Recorded judgments and file commitments](results.json) distinguish the assigned toolkit from actual use. The optional third command reconstructs all issued packets from the separate archive, verifies file digests, exact transfers, replay artifacts and follow-up inputs and outputs. No participant code runs. It cannot certify the facilitator's judgment. Use the same source revision for the six guides included in the Workbench packets.
