# Is this agreement still current?

A colleague sends a valid agreement. Since then a refund dispute may have reopened the case. A matching export, history and register can all be stale. In the [two-service exercise](../benchmarks/freshness/README.md), every new reader accepted an old agreement when both services had rolled back.

Use the live check **only when relying on the current state of a signed dispute**. An ordinary local experiment or [follow-up](FOLLOW_UP.md) needs no online infrastructure. `verify_collection` and `ds-follow-up verify-collection` replay a historical snapshot. Their JSON format and exit codes are unchanged.

## Try a replacement laptop

```bash
.venv/bin/python -m pip install '.[evidence]'
.venv/bin/python examples/fresh_register.py --out dist/live-example
```

Open `live-3.html` and `live-4.html`. The earlier agreement permits returning to the original review. The later chargeback puts that review on hold. The [example](../examples/fresh_register.py) simulates all roles on one host with temporary keys. The saved files document past checks. They cannot answer new challenges.

## What each operator keeps

| Who | Independent responsibility |
|---|---|
| Publisher | Validate the signed history and separately lodged receipts. Approve only the next extension. |
| Witness | Verify its own intake and the exact signed publisher approval before accepting that extension. |
| Registrar | Check both approvals and its own intake. Retain the accepted sequence outside the other two systems. Provide the current position through an authenticated channel separate from the handoff. |
| Reader | Establish the case, checkpoint, public keys and first position independently. Keep the last verified round on the device. Confirm that every later history contains it. |

Each operator needs a separately controlled store, backup process, key and authenticated transport. A second file on the same laptop does not provide operational independence. Protect the registrar against restoration alongside the publisher and witness. Check that the [case](EVIDENCE.md) and checkpoint remain authorized. Take affected services offline during maintenance, recovery or uncertainty. Resolve conflicting claims outside the protocol.

## Publish and record the position

Obtain the original case and checkpoint commitments independently. Enroll three distinct raw Ed25519 public keys in lowercase hex. They must differ from every case signing key. Keep private keys outside Workbench. Each operator runs its own portion of this example.

```python
from ds_workbench import FreshnessError, RegisterStore, register_trust

trust = register_trust(book, case_sha256=case_pin, checkpoint_sha256=checkpoint_pin,
                       publisher_key=publisher_public_hex, witness_key=witness_public_hex,
                       registrar_key=registrar_public_hex)

# Once per operator and case. On restart use RegisterStore(...) without .create.
publisher = RegisterStore.create("publisher.db", trust=trust, role="publisher")
witness = RegisterStore.create("witness.db", trust=trust, role="witness")
registrar = RegisterStore.create("registrar.db", trust=trust, role="registrar")

# For each signed round, with each operator's own cumulative receipt inventory
p = publisher.publish(book, register=publisher_intake, signing_key=publisher_key)
w = witness.publish(book, register=witness_intake, signing_key=witness_key, approval=p)
registrar.publish(book, register=registrar_intake, signing_key=registrar_key,
                  approval={"publisher": p, "witness": w})
current_pin = registrar.position_sha256()
```

Obtain intake from independently lodged receipts. Reconstructing it from the packet defeats omission checks. Each store accepts one successor at a time in a [SQLite immediate transaction](https://www.sqlite.org/lang_transaction.html). Retry an interrupted acknowledgment with the identical round. A competing successor cannot overwrite the winner. Preserve losing evidence and reconcile the claims before further reliance. The registrar checks its signed chain before issuing the position digest. The digest commits to the full trust configuration, round number, previous and current heads and register including sorted receipts.

## First use and recovery

Request the **current position digest** directly from the registrar after confirming its identity, the case and authorization. A digest sent with the delivery, derived from an old report or recovered from the laptop cannot establish the latest position. Verify all public keys outside the delivery. Keep a separate protected record of the latest position for disaster recovery.

At each service call `store.respond(nonce, signing_key=local_key)` on its own store for the enrolled case. Supply an authenticated transport adapter with its own deadlines. Workbench supplies the protocol and local stores. It does not host services.

```python
def query(nonce):
    return {"publisher": ask_publisher(nonce), "witness": ask_witness(nonce),
            "registrar": ask_registrar(nonce)}

# Choose one path. Both return a report after persisting the verified position.
first = RegisterStore.enroll_reader("reader.db", trust=trust, book=book, register=register,
                                    position_sha256=current_pin, query=query)

# On a replacement device use a new path and a newly obtained current digest.
restored = RegisterStore.enroll_reader("replacement.db", trust=trust, book=latest_book,
                                       register=latest_register, query=query, recover=True,
                                       position_sha256=new_pin, backup="reader-backup.db")
```

If a backup exists, use a consistent, closed copy from this reader. Workbench reads it without changing it and checks the recorded round even on longer branches. Investigate any mismatch. If no copy survives, omit `backup` after the registrar independently confirms recovery. The report records whether a prior round was checked. The initial and replacement paths never overwrite existing files. A failed operation may leave a file after a storage interruption. Quarantine it, get a fresh digest and use a new path. A read failure provides no decision.

## Every subsequent read

```python
reader = RegisterStore("reader.db", trust=trust, role="reader")
try:
    report = reader.verify_current(book, register=register, query=query, timeout=5)
except FreshnessError as exc:
    print("Withhold decision", exc.code, str(exc))
else:
    print(report["action"], report["freshness"]["checked_at"])
```

Every read needs all three [Ed25519 signatures](https://cryptography.io/en/latest/hazmat/primitives/asymmetric/ed25519/) for the same position and fresh [32-byte challenge](https://docs.python.org/3/library/secrets.html#secrets.token_hex). Each signature binds the service role. A publication approval cannot serve as a live response. The callback runs on a worker thread. Use thread-safe clients. Late replies are discarded even if the transport continues. The reader retains the new head before returning. Agreement holds at read time only. A verified hold is a decision to wait. Never substitute a cached decision after failure.

| Code | Response |
|---|---|
| `enrollment` | Reconfirm the current registrar digest through the separate channel. An intervening update requires the new history and digest. |
| `invalid`, `trust`, `proof` | Restore the independently enrolled scope, keys and authenticated evidence. Obtain fresh replies. |
| `conflict`, `publication`, `diverged` | Stop. Check the winning commit, approvals and independent receipt logs. |
| `superseded`, `rollback` | Recover the authoritative history. Investigate replacement of a previously verified round. |
| `storage`, `unavailable`, `expired` | Restore access and make a new challenge. No fallback to fewer services. |

### Command line

```bash
ds-follow-up verify-current history.json --register register.json --trust enrolled.json \
  --reader reader.db --exchange request-42 --timeout 10 --json check.json --html check.html \
  --enroll --position-sha256 "$CURRENT_REGISTRAR_DIGEST"
```

For a replacement use `--recover` in place of `--enroll`, a new reader path, a fresh position digest and optionally `--backup reader-backup.db`. For later reads keep the reader path and omit these enrollment options. Choose fresh output and exchange paths each time. The adapter routes `request.json` (scope digest and nonce) to the enrolled services and atomically renames their complete replies into `publisher.json`, `witness.json` and `registrar.json`. The timeout must be positive and at most 30 seconds. Exit 0 means return to review under the original limits, 1 means verified hold and 2 means no usable decision or output failure.

## Migrating from the two-service development build

Keep the old files. Reconcile all current claims, outstanding objections and retained heads under separate control before establishing the three-key configuration. Replay each original signed closure in order against independently retained inventories in new authority stores. Approvals under the former configuration cannot be reused. Obtain the current digest and enroll a new reader. Apply the same reconciliation when keys, panel, checkpoint or case change. CLI reads require the new configuration. Python exposes `allow_legacy=True` on v1 reader creation and reopening only for historical comparisons. It leaves the original first-use exposure in place.

## Boundary of the guarantee

A first reader can reject two stale services while the registrar remains current. A surviving reader or backup can detect a lost or replaced round it previously verified. **If all three services, the independent digest and every surviving copy revert together, there is no evidence left of the later round.** The [negative control](../tests/test_reader_recovery.py) deliberately reproduces that limitation. Identity checks, administrative independence, unrevealed objections and the truth of source claims remain external. No new treatment test or rollout decision is made.
