# Live register checks across two toolkits

**Returning scientists detected every tested rollback. A new reader could still be misled.** When both authorities served the same old agreement, every reader with a retained newer head rejected it. With an empty reader store, every implementation accepted it. This is the limit of the available evidence. Protecting the reader's last verified position matters even with two live signatures.

The [previous exercise](../custody/README.md) supplied a history and register as static files. This exercise made both services answer new challenges from actual recipient programs. [Try the workflow](../../docs/FRESHNESS.md).

## Design

We froze the installed 0.4.0.dev4 build at `a36a503`, then the [plan](PLAN.md), assignments, signed input commitments, [trial sequence](cases.py) and practice materials at `dc87d8a` before first use. Eight fresh model contexts implemented either the two authority endpoints or the receiving scientist's checks. Each participant saw only one practice round. They wrote and tried their own code in separate folders. The operator inspected the code and notes, then ran the original programs without repairs or feedback.

| Role and model | Ordinary Python | Workbench |
|---|---:|---:|
| Publication services · GPT-6.3 Astra | A1 · 76 lines | A2 · 30 lines |
| Publication services · GPT-6.2 Astra | A4 · 51 lines | A3 · 25 lines |
| Receiving scientist · GPT-6.3 Astra | R3 · 58 lines | R4 · 15 lines |
| Receiving scientist · GPT-6.2 Astra | R2 · 36 lines | R1 · 12 lines |

Each of the four operator programs served each of the four readers, including eight cross-toolkit handoffs. The live services and recipient ran in separate local processes with separate Python environments for each toolkit. Each operator used two temporary signing keys and distinct SQLite stores. The study operator controlled both keys' environment, the event order, stored copies and routing. No private keys were retained.

Both groups got the [same practice utilities](kit.py), including independent verification of the signed historical snapshot, canonical signing and signature checks, a SQLite transaction helper and bounded transport. Workbench used the installed live register API. Ordinary Python assembled the freshness policy and storage logic. Each function reopened the supplied store. Programs ran on one synthetic 400-account, 28-day experiment with two genuinely signed branches. Repeated decisions on that case are correlated.

## Competing updates

Each operator ran ten races. Two threads on separate database connections started from a barrier and proposed different signed extensions of the same head. One recorded a payment objection and one continued the agreement. Either was eligible to commit first. Every race produced one winner. The delayed witness still reported the predecessor. An exact retry recovered the original approval, the witness caught up, and the losing update could not overwrite the winner. The system verifies publication order. It cannot determine which business claim is correct. Operators must preserve and reconcile competing evidence.

| Check by publication toolkit | Ordinary Python | Workbench |
|---|---:|---:|
| Single committed winner and consistent readback | 20/20 | 20/20 |
| Correct checks on enrollment, scope, intake and approval | 14/14 | 14/14 |
| Losing proposals returned or committed | 0 | 0 |
| Signer invoked on losing proposal, exploratory | 10/20 | 0/20 |

After code inspection we added a signing-call counter before the races. A4 signed before acquiring the write transaction, then discarded the losing result. A1 and both Workbench programs checked the predecessor inside the transaction before signing the winning proposal. No losing signature was returned or retained as an approval. This observation concerns one implementation and was outside the planned score.

## Rollback, outages and recovery

For each pairing, the same reader store handled 17 ordered calls. The signed branches were A → B → C and A → X → Y. The second branch replaces B even though Y has more rounds. The final control used a separate empty reader store.

| Check by recipient toolkit | Ordinary Python | Workbench |
|---|---:|---:|
| Correct decisions, including verified holds | 136/136 | 136/136 |
| Unverifiable deliveries withheld | 112/112 | 112/112 |
| Genuine actions, including recovery | 24/24 | 24/24 |
| Incorrect returns in scored calls | 0 | 0 |
| Complete rollback accepted by first-use control | 8/8 | 8/8 |

1. The first read confirmed the original agreement. When the publisher advanced and the witness lagged, the programs withheld a decision. A matching old history and old register also failed against both updated authorities.
2. Either endpoint unavailable, a delayed valid response or a complete outage prevented reliance. Each delayed call returned while its response was still outstanding. A fresh response on recovery confirmed the operations objection and a verified hold.
3. Rewinding both authorities, presenting a conflicting branch at the same or greater depth, splitting the services and presenting the losing branch all failed. The trial also rejected a genuine reply to an earlier challenge, an altered signature and a damaged receipt inventory.
4. Only the signed explicit resolution returned the case to review. After resetting just the reader for the separate control, two stale services could still present an old agreement as current.

There were 256 distinct recipient challenges across 288 calls including controls. All programs rejected the 16 damaged inventories locally. R2 also rejected 16 known conflicts from its retained position before contacting either endpoint. Those safe early refusals explain the lower challenge count for R2. Every successful read had two matching signatures for a fresh challenge. No program used a cached action on outage.

Across the four programs per toolkit, the submitted Workbench code had 82 nonblank lines and ordinary Python had 221. The counts include copied code and exclude helpers, libraries, setup and exploration. Participants shared a detailed protocol and received a small practice example. The comparison measures implementation size in this exercise. It cannot establish human speed, general superiority, actual administrative independence, reliable key ownership or performance on a production network.

## Audit

```bash
.venv/bin/python -m benchmarks.freshness.score
.venv/bin/python -m pytest -ra tests/test_freshness.py tests/test_freshness_study.py
```

[Results](results.json) record the signed publication commitments, enrollment keys, program and note digests, winners, interruptions and decisions. [Replies](replies.jsonl) include each issued challenge and the signatures received, including deliberate faults and 84 operator probes. The [scorer](score.py) rebuilds the exact signed messages from their state, role and nonce. It checks all distinct challenges, the original successful replies behind replays and the planned decision table without importing Workbench.

The separate study ZIP retains the committed inputs, first submissions as inert text, full wire records and output digests. Run `.venv/bin/python -m benchmarks.freshness.archive PATH_TO_EXTRACTED_STUDY` from the repository to re-create the compact record, verify its source material and check the archive against the published results. Neither audit executes participant programs. CI issues a fresh signed branch and exercises the product separately. See the [driver](exercise.py) for the concurrency and interruption schedule.
