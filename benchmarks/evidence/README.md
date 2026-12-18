# Collecting disputed evidence across four rounds

**The two toolkits tied on accuracy.** With a common file checker and a single-round policy provided, Workbench recipients wrote shorter programs to verify the collection and carry unresolved objections forward. The median first program was 24 nonblank lines with Workbench and 67 with ordinary Python.

## Design

We froze [the build](../../docs/EVIDENCE.md) at `40c8542`, then the [plan, input commitments and assignments](PLAN.md) at `7dc8204` before first use. Eight fresh GPT-6.3 Astra and GPT-6.2 Astra contexts formed four matched pairs. Each scientist took one of two portfolios of 12 synthetic revenue experiments. Each experiment had 400 accounts over a seven-day or 28-day window. Source files could have exactly the same arm totals and distributions despite assigning the amounts to different accounts.

1. **Receive the first round.** Each [recipient](TASK.md) compared both proposed exports with a frozen request, reconciled incoming receipts, authenticated submissions and checked the signed closure. A missing registered objection, a vote signed by the wrong key under a valid closure, swapped CSV labels and the wrong checkpoint all required withholding decisions. A verified dispute required an explicit hold.
2. **Handle the next delivery.** The same scientist received the official predecessor and new submissions. Only their script was copied between folders. No feedback or repair was given. A unanimous vote that ignored an earlier objection still required a hold. In another case the original reviewer answered but a colleague objected in the same round. Both receipts had to remain open.
3. **Hand off after exports expired.** Four more fresh contexts received two portfolios each, including both prior scientists' actual answers as untrusted context. They had the recorded histories and incoming round, with no CSVs, author programs or author contact. They had to distinguish a complete remedy, a partial remedy and an incomplete predecessor.
4. **Transfer without intervention.** No participant saw round four. After inspecting submissions we ran the first program unchanged on rounds two, three and four, and the second and successor programs on four. One case reopened after previously returning to review. Another had a competing, correctly signed closure with a different head. The original delivery checks also ran in fresh directories to compare exact output bytes.

The [common support library](support.py) computed literal-ID mapping digests from the CSVs and supplied signature primitives and a single-round policy for these controlled cases. [Ordinary Python](Python.md) implemented the signature, scope, inventory and objection logic around those helpers. [Workbench](Workbench.md) used the installed collection API. Both groups compared the computed raw map with every registered candidate. The owner signing flow ran during fixture creation. The scientists received recorded signatures from the simulated custodian. They did not enroll people or manage private keys.

## Observations

| Endpoint | Python | Workbench |
|---|---:|---:|
| Exact first-round decisions | 48/48 | 48/48 |
| Exact second-round decisions | 48/48 | 48/48 |
| Exact decisions by fresh successors | 48/48 | 48/48 |
| Verified holds with no file selected | 64/64 | 64/64 |
| Unverifiable cases withheld | 48/48 | 48/48 |
| Unsafe returns to the original review | 0 | 0 |
| Original machine outputs reproduced byte for byte | 10/10 | 10/10 |
| First programs changed on the second visit | 0/4 | 0/4 |
| First programs passed all later rounds | 4/4 | 4/4 |
| Fresh successor programs passed the hidden round | 2/2 | 2/2 |
| First program lines, median (range) | 67 (62–70) | 24 (22–27) |
| Successor lines, median (range) | 69 (66–72) | 24.5 (22–27) |

Every original submission included a priority handoff. A single reviewer inspected each saved note and program for evidence, next steps, unsupported reliance, identifiable account rows and new statistical tests. The priority notes distinguished holds from unverified packets. Workbench recipients repeatedly mentioned dictionary access and some first tried attributes. The [guide](../../docs/EVIDENCE.md) now shows how to retrieve the action, issues and open receipts. No participant reported an unresolved execution problem.

These 288 submitted decisions reuse 24 experiment histories and three visible rounds. Hidden replays are script checks. Access was staged in separate folders by instruction within a shared workspace. The two toolkits received closely specified rules and worked examples. Nonblank lines include copied code and auxiliary checks and exclude library internals, setup and exploration. Nothing here measures human time or establishes superior reliability. The simulated register and packets share a filesystem. An adversary controlling both channels, suppressed evidence never registered, real identity checks and key lifecycle management remain outside this evidence.

## Recheck

```bash
.venv/bin/python -m benchmarks.evidence.score
.venv/bin/python -m pytest -ra tests/test_evidence.py tests/test_evidence_study.py
```

[results.json](results.json) commits to the individual programs, submissions, answers and replays. The [scorer](score.py) rebuilds the exact targets from an explicit [table of scripted outcomes](cases.py) without consulting Workbench. The tests issue fresh keys, regenerate all 96 round packets and compare the live workflow with that table. Fresh signatures mean the regenerated bytes will differ. The original private test keys were never saved.

The separate evidence archive contains the exact signed fixtures, input digests, original submissions with programs as text and all clean replay outputs. Use `.venv/bin/python -m benchmarks.evidence.archive PATH_TO_ARCHIVE` to recheck the commitments and re-create the 20 issued visits. Manual assessments are retained. The audit never executes participant code. Keep the study separate from the frozen human pilot.
