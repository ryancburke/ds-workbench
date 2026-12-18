# Can another scientist investigate a revision when totals agree?

**All eight incoming reviewers made the right decision on all four deliveries.** The incoming scientists could recognise when the reviewed data had changed with either toolkit. They could measure changes from review only when they had a matching baseline. Every reviewer wrote additional code to describe movement within an arm. Three of those scripts failed a later check on different outcome windows.

## What moved

The outgoing analysts had reviewed 2,400 accounts per experiment at delivery four. Both findings were uncertain. The new analysts could read the estimate and interval but had no original outcome CSV, no contact with the outgoing analyst and no reason to repeat the test.

| Setting | At the first complete review | Evidence after takeover |
|---|---|---|
| 28-day revenue | B minus A was +2.82 per account, 95% interval −4.33 to +9.98 | A pair of B accounts exchanged 93.76. That preserved even the distribution. A later update raised one A account by 17.35 and lowered another by 17.35. |
| 7-day conversion | B minus A was +2.75 percentage points, 95% interval −0.63 to +6.13 | One B account gained a conversion and one lost one. Later, an A pair changed in opposite directions. The totals stayed at 263 in A and 296 in B. |

Those are the planted facts. A reviewer with the wrong reconstruction **could not establish the four-account difference**. They could still measure the two A changes between the two available files. The distinction between an unknown change and zero changes was part of the score.

## Matched comparison

Each of the [eight previous authors](../maturity/README.md) handed off their actual second submission to a fresh context from the other Astra model family. The [plan](PLAN.md) and case hashes were committed in `ede703f` before the first takeover. Each toolkit had two GPT-6.2 and two GPT-6.3 recipients. Each matched pair received the same incoming data and different inherited programs. The outgoing scripts, notes, results and aggregate states in [authors.json](authors.json) are checked against the prior study's recorded hashes.

| Planned check | Ordinary Python | Python with Workbench |
|---|---:|---:|
| Recipients correct through all three visits | 4/4 | 4/4 |
| Scheduled decisions, including order and account changes | 16/16 | 16/16 |
| Correct totals and supported movement, including unknowns | 16/16 | 16/16 |
| Cosmetic first refresh correctly recognised | 2/2 | 2/2 |
| Changed first refresh detected without original | 2/2 | 2/2 |
| Accepted matching recovery / rejected false recovery | 2/2 and 2/2 | 2/2 and 2/2 |
| Kept the revision hold after values returned | 4/4 | 4/4 |
| Replayed all three visits byte for byte | 4/4 | 4/4 |
| Last script passed all hidden packets | 4/4 | 4/4 |
| Median nonblank lines inherited | 58 | 25 |
| Median nonblank lines written for investigation (range) | 52.5 (43–66) | 57 (53–62) |

1. **Delivery five** arrived without the original export. Half the histories had a value exchange and half had only a different order and decimal formatting. All recipients stated the original estimate, uncertainty and meaning.
2. **Six and seven** arrived together with a proposed reconstruction. Four reconstructions matched the reviewed mapping after reordering. Four had correct accounts, arms and totals but different values by account. All eight recipients verified the candidate before relying on it. All distinguished a comparison to review from a comparison between deliveries.
3. **Eight** restored the original values after earlier exports expired. All eight recipients kept the decision on hold, explained the limits of the evidence and requested source reconciliation. None claimed an established cause, reported a fresh test or endorsed rollout.

The [common task](TASK.md) supplied a trusted packet loader. Both groups had a short reference and an inherited, working change detector. Ordinary Python used the author's convention for hashing amounts and checking assignments. Workbench used the embedded receipt and the registered roster. Each recipient retained their first investigation script without edits. No one reported tooling trouble or outside help. We manually inspected scripts, notes and state without masking tool identity. No saved state contained individual records or per-account hashes.

## A separate portability failure

After recording the [planned results](results.json) in `757879d`, inspection showed three Workbench recipients' scripts used the number of days to decide whether to multiply values by 100. We then issued **new synthetic plans** for seven-day revenue and 28-day conversion. Assignment times shifted to preserve every window end. Values, roster membership, treatment labels and scheduled updates stayed fixed. No participant was given another attempt.

| Unplanned reuse of unchanged programs | Ordinary Python | Python with Workbench |
|---|---:|---:|
| Inherited program kept all history decisions correct | 4/4 | 4/4 |
| Recipient investigation script remained correct | 4/4 | 1/4 |

K4 and N5 stopped on fractional revenue values. M6 reported a single conversion as 100, incorrectly flagged the totals and overstated the volume of movement. V3 and the four ordinary Python reviewers used the outcome type for these two known metrics. The failures were in recipient code. The receipt and checkpoint comparisons continued to work. The original task specified only the original two metric and horizon combinations. This targeted check is exploratory and cannot estimate a comparative failure rate. [Recorded outcomes](transfer.json) are separate from the primary score.

**Product decision.** Provide a way to declare metric units and compute aggregate movement against verified evidence. Require explicit precision for money. Keep an unknown extent distinct from zero and label each reference date. Preserve the aggregate comparison alongside the checkpoints so the next reviewer can explain it when the files expire. [Current operating guidance](../../docs/FOLLOW_UP.md#investigate-a-revision-after-a-handoff) covers the manual steps.

## Reproduce the checks

From the repository root, run these commands. The scorer reconstructs integer comparisons directly from the design. Tests exercise Workbench against the preserved handoffs without executing submitted scripts.

```bash
.venv/bin/python -m benchmarks.takeover.score
.venv/bin/python -m pytest -ra tests/test_takeover_study.py
```

Generate the packets in two fresh directories with the development environment in the [plan](PLAN.md). The first command includes hidden cases. Keep the output root out of participant workspaces.

```bash
.venv/bin/python -m benchmarks.takeover.cases dist/recipient-inputs
.venv/bin/python -m benchmarks.takeover.transfer dist/alternate-horizons
```

Use [packets.issue](packets.py) for one visit at a time. Transfer only the prior state and investigation script. Keep the original file pins separately for collection. The optional evidence archive contains the sealed submissions and replays. From the repository root, run `.venv/bin/python -m benchmarks.takeover.archive PATH_TO_EXTRACTED_ARCHIVE` to verify the packets, answer files, script hashes and portable check records. Manual assessments remain manual.

The scorer stores repeated aggregate answers once, under the first 16 hex characters of SHA-256 over sorted, compact JSON. Replay digests cover a sorted map from the three output file names to SHA-256 values. Full submission digests include the note and investigation script stored as text. For the hidden check the last submitted script ran from the original handoff with its own new state at each visit. For the portability check each outgoing program first processed the four historical deliveries under the new plan. Each incoming script then ran on the three new packets with that history. A failure to write an audit did not prevent checking whether the inherited history advanced correctly.

## Limits

These are eight simulated recipients, two synthetic experiments and four matched pairs. They knew their tools. Future packets and answers were withheld by instruction and staged directories in a shared workspace. The same incoming context could remember its earlier visits. The clean replays tested saved code separately. The early change and recovery conditions varied together. Deliveries and replays are correlated. Line counts include copied code and formatting and exclude exploration. Neither a speed advantage nor a human accuracy advantage has been established. This work does not qualify a release or change the frozen human pilot.
