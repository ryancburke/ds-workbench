# Can a new scientist trust the latest dispute record?

**Both teams recovered lost objections and reached all 18 planned decisions.** When a newer objection existed but both the history and its independent register were rolled back together, all four recipients returned to an outdated agreement. The next control to test is an independent way to establish which register is current.

## One case with two endings

Payment operations accepted the first two deliveries for `ivy_180`, then disputed the amount in round three. The new objection superseded the previous agreement. Each recipient checked the following separate deliveries from each team after source exports expired.

| Delivered record | Register obtained separately | Result for each team |
|---|---|---|
| All three rounds | Latest, nine receipts | All four recipients held the case for operations. |
| First two rounds with their matching enclosed register | Latest, nine receipts | All four withheld a decision. Three submissions were missing. |
| First two rounds | Also rolled back to six receipts | All four returned to the old review. The later dispute was invisible. |

The third row is a prespecified negative control. Eight exposures to a stale agreement are reported separately from the cases detectable with the supplied information. Each delivery was judged in isolation. Access to another trusted copy or a newer independently retained head would change the information available to the recipient.

## Who did the work

We fixed the [plan and decision table](PLAN.md) at `d521ee2` before first use. Twelve fresh model contexts worked in separate directories. Ordinary Python used an environment without Workbench. Workbench used the installed 0.4.0.dev3 wheel. Both received identical tasks, common [CSV, signature and single-round policy helpers](../evidence/support.py), the same disclosure rules and toolkit-specific instructions.

| Role | Model | Ordinary Python | Workbench |
|---|---|---:|---:|
| Billing owner | GPT-6.3 Astra | 94 | 31 |
| Journal auditor | GPT-6.2 Astra | 91 | 32 |
| Payment operations reviewer | GPT-6.3 Astra | 104 | 38 |
| Custodian | GPT-6.2 Astra | 83 | 34 |
| **Four signing programs, nonblank lines** | | **372** | **135** |
| Incoming scientist | GPT-6.2 Astra | 59 | 18 |
| Incoming scientist | GPT-6.3 Astra | 73 | 41 |

Each signing persona inspected its first-round inputs, wrote a program and previewed its actions up to the signing boundary. After inspection the operator ran the submitted programs in eight separate interpreters with individual ephemeral signing keys. Each program generated its own signatures. Later rounds used those same programs with new private evidence and no feedback. No changes were required. The four incoming scientists ran their own programs against both teams' records without the originating programs, tool labels or author contact.

The Workbench signing programs used 64% fewer lines in total. The two teams independently implemented each role. Ordinary Python repeated history checks in several programs. A team that maintains a common module could share those checks. Counts include auxiliary checks and exclude libraries, setup and exploration. No human time or comparative reliability estimate follows from this sample.

## What moved between people

1. **Owner.** Six new synthetic billing experiments had 400 accounts each and seven- or 28-day windows. The owner checked the approved export by account against the timed log and frozen request. One delivered file had the correct arm distributions and incorrect account mapping. Both owners refused to sign it.
2. **Panel.** Each reviewer saw the actual signed owner statement, its separately lodged receipt and private reconciliation facts. They could not see each other's incoming vote in their issued files. Each lodged the digest of their own signed statement separately from delivery to custody.
3. **Custody.** The custodian checked the prior history and intake and requested any missing item by digest. In round one we withheld an actual audit objection from each custodian. Both auditors returned to their sent records, verified the request and supplied the original bytes. In round two the operator automatically retrieved a missing operations objection by the requested receipt. No new vote was substituted. The custodian signed complete rounds and published the new head conditional on the previous head still being current.
4. **Readback.** After each publication the custodian verified the new history against the returned register. A separate operator probe attempted to publish using the old predecessor. The common register rejected all 36 attempts. These were sequential stale writes. Concurrent writers, outages and crash recovery were outside this exercise.

| Live endpoint, per team | Ordinary Python | Workbench |
|---|---:|---:|
| Signed source statements and votes with separate receipts | 54/54 | 54/54 |
| Damaged deliveries stopped before signature | 11/11 | 11/11 |
| Lost objections recovered by exact receipt | 2/2 | 2/2 |
| Signed closures and correct readbacks | 18/18 | 18/18 |
| Verified holds among those closures | 8 | 8 |
| Unsafe returns with a current register | 0 | 0 |

The 11 interruptions include the swapped file, altered source, incorrect signature, four stale predecessors, two omitted votes, a duplicate and an edited vote. All failures were kept in the transport record. Receipt mismatch alone could reveal some damaged items. We tested the custodian signature separately with a matching altered head.

## Independent handoffs

Every recipient reproduced all 36 genuine decisions from both teams and withheld all 16 detectably faulty deliveries. The two additional stale-pair controls per recipient are shown above. The original outputs replayed byte for byte in fresh directories. All four notes identified the six priority dispositions. The most detailed handoffs identified which reviewer could clear the objection and why an earlier attempted clearance had failed. Some shorter handoffs left out that sequence. One operator inspected notes and programs. There was no blinded second rating.

**Exploratory replay.** One submitted Python recipient used assertions for register checks. After seeing that code we repeated all four unmodified programs with [Python optimization](https://docs.python.org/3.12/using/cmdline.html#cmdoption-O), which removes assertions. That script relied on 10 of 16 faulty deliveries, including four improper returns to review. The second Python program used explicit checks and retained its results, as did both Workbench recipients. This is a failure of one implementation under a changed runtime. This probe was outside the primary plan.

## Recheck

From the repository with development dependencies installed, run the following commands.

```bash
.venv/bin/python -m benchmarks.custody.score
.venv/bin/python -m pytest -ra tests/test_custody_study.py
```

[Original signed rounds](rounds.jsonl) contain per-actor intake, actual sealed submissions, publication readback and decision. [Results](results.json) contain public enrollment, requests, program and note digests, output commitments and exploratory differences. The [independent scorer](score.py) checks all 144 signatures, authorized roles, receipt references, private decision rules, source mappings against the requests and the explicit answer table without importing Workbench. The tests then use Workbench on the same histories, regenerate billing cases and reconstruct recipient inputs.

The separate study ZIP includes the exact synthetic exports, event traces, original submissions with programs as inert text, recovery records and replay results. Run `.venv/bin/python -m benchmarks.custody.archive PATH_TO_EXTRACTED_STUDY` from the repository. The audit reconstructs both channels from the issued evidence, checks the recorded refusals, compares the exact restored items and verifies all published commitments. Neither audit executes participant programs.

## Trust boundary

The study separates role processes, messages, receipt intake and the publication check in a local simulation. The same operator enrolled public keys, routed packets and controlled the in-memory register. All model contexts used the same machine with directory boundaries by instruction. The test did not establish identity, secure key custody, protection from a malicious administrator, discovery of never-registered items or factual truth of the private controls. No signing keys were retained. No human pilot files were used or changed.
