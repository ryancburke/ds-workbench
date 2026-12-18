# Is this register current?

An owner can send an old history with its matching register after a later dispute has reopened a case. In the [custody simulation](../benchmarks/custody/README.md) every recipient accepted that pair. The new reader asks two independent authorities what they hold **during this read** and checks that the proposed history still contains the reader's last verified round.

`verify_collection` and `ds-follow-up verify-collection` continue to replay a snapshot offline. Their exit codes and JSON contract are unchanged. Use `reader.verify_current` or `ds-follow-up verify-current` for a decision that needs evidence of currency. A verified hold is a real decision to wait. Any failed live check withholds the decision altogether.

## Try a reopened case

```bash
.venv/bin/python -m pip install '.[evidence]'
.venv/bin/python examples/fresh_register.py --out dist/live-example
```

The [example](../examples/fresh_register.py) creates new test keys and three stores in a new directory. It uses the same machine and synthetic inputs for all roles. Review the saved reports for rounds three and four. The timestamps identify past checks. Once the program exits the temporary keys are gone.

## Set up separate control

1. Establish the case and checkpoint from the [independently registered request](EVIDENCE.md). Verify identities and enroll two distinct Ed25519 public keys. Neither may be a case signing key. Obtain this configuration through a channel outside the handoff. Treat it as sensitive to changes.
2. The publisher and witness each control their own signing service, independently recorded receipt inventory and durable local store. The reader retains a third store. Use a separate path per case and role on each operator's own machine. Protect these files, their directories and backups. Never share private keys, put them in the database or accept an enrollment bundled with an untrusted export.
3. Create each store exactly once. Reopen it with the original trust configuration on restart. If a reader file disappears, stop and restore it from an independently checked backup. Re-enrollment discards rollback protection. When a case, checkpoint, panel or key changes, reconcile unresolved disputes externally before opening a new enrollment.

```python
from ds_workbench import FreshnessError, RegisterStore, register_trust

trust = register_trust(book, case_sha256=case_pin, checkpoint_sha256=checkpoint_pin,
                       publisher_key=publisher_public_hex, witness_key=witness_public_hex)
# Each operator runs only its own enrollment step.
publisher = RegisterStore.create("publisher.db", trust=trust, role="publisher")
witness = RegisterStore.create("witness.db", trust=trust, role="witness")
reader = RegisterStore.create("reader.db", trust=trust, role="reader")
# On subsequent runs
reader = RegisterStore("reader.db", trust=trust, role="reader")
```

## Publish in order

After each signed closure, each authority checks its own register with the case, checkpoint, head and cumulative independently lodged receipts. Never derive that inventory from the submissions being checked. Each operator must also confirm that the checkpoint is still authorized. Stop serving the case if it is withdrawn, superseded or under recovery.

```python
approval = publisher.publish(book, register=publisher_intake, signing_key=publisher_key)
witness.publish(book, register=witness_intake, approval=approval, signing_key=witness_key)
```

Only the next round extending the local head can advance the store. A [SQLite immediate transaction](https://www.sqlite.org/lang_transaction.html) serializes writes to that store. An identical retry at the current head returns the recorded approval. A competing branch or skipped round fails. If an acknowledgment is lost, retry the same round. If the witness falls behind, recover and verify each missing signed round and its original approval in order. Never pick a branch based on a later timestamp, delete a conflicting head or infer resolution from one successful write.

## Read at decision time

At each endpoint, pass only the reader's nonce to `store.respond(nonce, signing_key=local_key)`. It authenticates its own stored chain and signs the latest local position. The service must select the enrolled case and key independently. Use authenticated, access-controlled transport with its own deadlines. Workbench supplies the protocol and local persistence. Your organization operates the endpoints and handles access control, durable key custody, intake, backups and recovery.

```python
def query(nonce):
    return {"publisher": ask_publisher(nonce), "witness": ask_witness(nonce)}

try:
    report = reader.verify_current(book, register=register, query=query, timeout=5)
except FreshnessError as exc:
    print("Withhold decision", exc.code, str(exc))
else:
    print(report["action"], report["freshness"]["checked_at"])
```

The callback runs on a worker thread. Use a new connection per call or a thread-safe client. A timeout ends the check and discards late results. The callback may continue until its transport deadline. An unsuccessful read has no fallback. Protect the reader database against rollback even when a check fails during persistence.

| Code | Response |
|---|---|
| `invalid`, `trust`, `proof` | Restore the independently enrolled scope, keys and exact authenticated evidence. Obtain fresh replies. |
| `conflict`, `publication`, `diverged` | Stop. Check the winning commit, approvals and independent receipt logs. Recover missing rounds before retrying. |
| `superseded`, `rollback` | Recover the authoritative history. Investigate replaced branches and any loss of a previously seen position. |
| `storage`, `unavailable`, `expired` | Keep the hold. Restore access and make a new challenge. No cached reply or single-source override. |

### Command line

```bash
ds-follow-up verify-current history.json --register register.json --trust enrolled.json \
  --reader reader.db --exchange request-42 --timeout 10 --json check.json --html check.html
```

Use `--enroll` only to create a reader on its first run. Prepare a local transport adapter before starting. The command creates a new exchange directory and writes `request.json` containing the enrolled scope digest and nonce. The adapter routes it to the two enrolled services, verifies the scope and atomically renames their complete replies into `publisher.json` and `witness.json` in that directory. Use new paths each time. Exit 0 means return to the original review with its limits, 1 means a verified result requiring attention, and 2 means no usable decision or an output error. An interrupted or failed command never licenses reuse of old reports.

## What is established

The reader generates a fresh 32-byte challenge with [Python secrets](https://docs.python.org/3/library/secrets.html#secrets.token_hex). Each [Ed25519](https://cryptography.io/en/latest/hazmat/primitives/asymmetric/ed25519/) response binds the challenge, role, enrollment, round number, previous head, head and digest of the register with sorted receipts. Publication approvals and live replies have different signed schemas. The two responses must match the verified snapshot within a bounded local deadline of up to 30 seconds. The reader checks the previously retained position at its original round, including on longer histories, and commits the new position before returning. Full signed responses are retained in the report for inspection. Its timestamp is from the reader's local clock.

This verifies agreement at the time of the read. An update can arrive immediately afterward. A challenge establishes that a response was produced for this request. A stale service can still sign stale state. If both authorities revert together, a reader that previously saw a newer or conflicting head can detect the loss. **A first-time reader or a reader with an equally old local state cannot discover an update missing from all available sources.** Unsubmitted evidence, collusion, real key ownership, current business authorization and the truth of the original claims remain external. No new treatment test or rollout decision is made.
