# Collect evidence across review rounds

A source owner supplies a corrected export. An auditor objects. On the next pass everyone accepts, but nobody says how the disputed refund was handled. Workbench keeps the objection open. Only that auditor can reference it in a fresh signed acceptance. A later dispute can reopen a previously agreed case.

## Try it locally

```bash
.venv/bin/python -m pip install '.[evidence]'
.venv/bin/python examples/collect_evidence.py --out dist/rounds
cd dist/rounds
../../.venv/bin/ds-follow-up verify-collection round-3/history.json --register round-3/register.json \
  --json checked.json --html checked.html
```

[The example](../examples/collect_evidence.py) simulates all roles on one machine with temporary test keys. It creates a new set of keys each run. Its colocated registers are teaching aids. Open each round's report.html.

| Round | New evidence | Disposition at that time |
|---|---|---|
| 1 | Audit objects to a duplicate refund. | Hold. Retain the auditor's signed receipt. |
| 2 | The owner restores the original mapping. Everyone accepts without referencing the objection. | Hold. The prior objection is still open. |
| 3 | Audit cites its original receipt and explains the reversal. The full panel agrees. | Return to the original valid review with its limits. |
| 4 | Audit raises a new chargeback dispute. | Hold again. The round-three decision has been superseded. |

Try the third history with the fourth register and new output paths. Verification stops before producing a report. A successfully verified history exits 0 only for return to the original review. Exit 1 requires attention, including a confirmed correction, continued restrictions or a hold. Exit 2 means invalid evidence or an output error. Never reuse an earlier report as a fallback.

## Who keeps what

1. **Analyst and custodian.** Begin with a [prepared resolution request](RESOLUTION.md) for a measured, held checkpoint. Confirm the current checkpoint, request and investigation using independent records. Fix the panel, owner, candidates and distinct custodian before signing. Check key ownership, authorization and independence outside Workbench.
2. **Individual submitters.** Each owner and reviewer uses a separate signing key. Keep private keys outside workbooks, files shared with colleagues, command lines and source control. At submission, register `protocol_digest(signed_item)` through a separate controlled channel and retain a copy. Send the original signed item to the custodian.
3. **Custodian.** Reconcile each round against independently received receipts. Keep failed attempts, disagreements and prior versions. Publish the new head and cumulative inventory to independent custody before returning a result. Serialize changes to the head and stop if two writers used the same predecessor. Never build the expected inventory from the packet under review.
4. **Recipient.** Obtain the latest register independently. Verify the complete history and inspect the reasons in the original statements under appropriate access controls. Verify the original review separately before returning to it. Never use a summary as authority.

### Recover a missing objection

If intake lists a receipt missing from the delivery, stop before closing the round. Ask the original submitter for the exact signed item from their sent records. Compare its full `protocol_digest(item)` with the registered receipt and verify it as part of the complete round. Keep the original receipt. A replacement vote cannot stand in for the missing statement. Escalate to the register operator if the item cannot be recovered.

### Establish which register is current

Use the [live register check](FRESHNESS.md) before relying on an agreement. The snapshot commands on this page check only the supplied history and inventory.

A history and its enclosed register can agree after a later dispute has reopened the case. In the [custody exercise](../benchmarks/custody/README.md), all four recipients accepted that stale pair. They caught the missing round when they received a current register separately. Confirm the latest publication with the independent register operator at decision time. Check any separately retained previous head against the history. An old head alone cannot rule out a newer round. If the register is unavailable, its currency is uncertain or the histories diverge, keep the case on hold even if a cached pair verifies.

## Python workflow

The signing interface takes a key object with a `sign(bytes)` method that returns an Ed25519 signature as bytes. The optional dependency uses [cryptography's Ed25519 implementation](https://cryptography.io/en/latest/hazmat/primitives/asymmetric/ed25519/) and the [Ed25519 standard](https://www.rfc-editor.org/rfc/rfc8032.html). The public key map contains one distinct lowercase, hex-encoded raw public key for the owner, each named reviewer and the custodian. Use keys generated and enrolled through your organization's trusted process. A role label alone proves nothing.

```python
from ds_workbench import (
    start_collection, protocol_digest, sign_source, sign_review,
    close_round, verify_collection,
)

book = start_collection(request, request_sha256=request_pin, checkpoint_sha256=head,
                        custodian="custody", public_keys=public_keys)
case_pin = protocol_digest(book["case"])
pins = dict(case_sha256=case_pin, checkpoint_sha256=head, head_sha256=case_pin, receipts=[])
```

Record the case digest independently at opening. Before each subsequent round retrieve the prior registered pins. Each signer checks the existing history and the current checkpoint. The owner recomputes the named mapping from the actual source, registered plan and timed log. Preserve IDs and exact decimals as strings. Reordering is harmless. A mismatch to the named candidate stops signing.

```python
source = sign_source(
    book, export_frame, plan=plan, assignments=log, signing_key=owner_key, export="ledger",
    version="v3", ticket="ops-102", reason="Matched the corrected settlement journal.",
    complete_through="2026-03-23T08:00:00Z", issued_at="2026-03-23T09:00:00Z", **pins,
)
vote = sign_review(
    book, source, reviewer="audit", signing_key=audit_key, decision="accept",
    reason="Matched both entries and confirmed a single refund.", reviewed_at="2026-03-23T10:00:00Z",
    addresses=[prior_objection_receipt], **pins,
)
```

Use `object`, `abstain` or `accept`. Omit addresses unless explicitly answering your own open objection. Use receipts listed in the verified prior report's `open_objections`. The current panel must be complete and unanimous on one eligible declaration before any answer discharges an objection. A signature is evidence of a statement. Read the rationale and assess its substance independently.

```python
next_book = close_round(book, submissions, signing_key=custodian_key,
                        submission_receipts=independent_round_receipts,
                        closed_at="2026-03-23T12:00:00Z", **pins)
new_head = protocol_digest(next_book["rounds"][-1])
# After independent registration, retrieve the latest register through the trusted channel.
report = verify_collection(next_book, **current_register)
print(report)  # Human-readable summary
print(report["action"], report["issues"])  # Use dictionary keys for structured results
for item in report["open_objections"]:
    print(item["reviewer"], item["round"], item["receipt"])
```

The returned report is a dictionary. Use `report["selected"]` for the agreed source or None, `report["history"]` for the ordered decisions and `str(report)` for the text. A held report is a verified decision to wait. If verification raises ValueError, withhold any decision and recover the authoritative evidence before trying again.

The register has exactly case_sha256, checkpoint_sha256, head_sha256 and receipts. The last is the cumulative list of distinct signed submission digests. The starting head is the case digest. Later heads are the digest of the complete latest round. A source must cover the checkpoint cutoff and precede its reviews. A new closure must postdate the previous closure. Use ISO timestamps with offsets.

## What verification establishes

The case commits to the prepared request and public keys. Each signed submission binds its role, data, prior head, case and any answered objections. The custodian signs a separate closure covering the same case, predecessor, closure time and sorted receipt list. Digests use the project's canonical JSON and SHA-256. Replay checks every signature, the scope and order of each round, the complete receipt inventory and the current head. The existing [resolution rules](RESOLUTION.md) still govern export choice. Only the latest round can inform a decision. A new checkpoint, candidate set or signer roster requires a new case and explicit external reconciliation of all open disputes.

This is a local collection and verification tool. It cannot verify people's identities, detect collusion, tell whether a key was compromised, guarantee a trusted timestamp, detect a submission never registered anywhere or discover that a caller supplied a stale history **and** a matching stale register. If ownership, currency, key status, receipt completeness or source truth is uncertain, maintain the hold. There is no automated key rotation, revocation service or shared durable log. Treat the signed history and its free-text reasons as sensitive. The workflow never computes another treatment test or approves rollout.
