"""Common helpers for the controlled trial. No Workbench imports or register state."""
from concurrent.futures import Future
from contextlib import closing, contextmanager
import os
from pathlib import Path
import sqlite3
from threading import Thread

if __package__:
    from benchmarks.evidence.support import canonical, check_signature, digest, policy, seal_body
else:
    from support import canonical, check_signature, digest, policy, seal_body


def need(ok):
    if not ok:
        raise ValueError("Check failed")


def validate(book, register, trust):
    """Check the pre-existing signed snapshot on these controlled data. No freshness logic."""
    case = book["case"]
    req = case["request"]
    first = head = digest(case)
    need(first == trust["case_sha256"] == register["case_sha256"])
    need(req["checkpoint_sha256"] == trust["checkpoint_sha256"] == register["checkpoint_sha256"])
    need(set(register) == {"case_sha256", "checkpoint_sha256", "head_sha256", "receipts"})
    receipts, pending = [], {}
    for row in book["rounds"]:
        old = head
        seal = seal_body(first, old, row)
        check_signature(case["public_keys"][case["custodian"]], seal, row["signature"])
        items = row["submissions"]
        need([digest(item) for item in items] == seal["receipts"])
        receipts += seal["receipts"]
        source, = [v["body"]["data"] for v in items if v["body"]["role"] == "source"]
        need(source["owner"] == req["owner"] and source["request_sha256"] == digest(req))
        clear, new = [], {}
        for item in items:
            b = item["body"]
            need(b["schema"] == "ds_workbench.submission.v1" and b["previous_sha256"] == old
                 and b["case_sha256"] == first)
            d = b["data"]
            if b["role"] == "source":
                actor = d["owner"]
                need(not b["addresses"])
            else:
                actor = d["reviewer"]
                need(b["role"] == "review" and actor in req["reviewers"] and d["source_sha256"] == digest(source))
                for ref in b["addresses"]:
                    need(d["decision"] == "accept" and pending[ref] == actor)
                    clear.append(ref)
                if d["decision"] == "object":
                    new[digest(item)] = actor
            check_signature(case["public_keys"][actor], b, item["signature"])
        issues, action, _ = policy(req, row)
        if not issues:
            for ref in clear:
                del pending[ref]
        pending.update(new)
        head = digest(row)
    need(book["rounds"] and head == register["head_sha256"] and len(set(receipts)) == len(receipts))
    need(sorted(receipts) == sorted(register["receipts"]))
    state = dict(scope_sha256=digest(trust), number=len(book["rounds"]), previous_sha256=old, head_sha256=head,
                 register_sha256=digest(dict(register, receipts=sorted(receipts))))
    return state, "hold" if pending else action


def body(role, state, nonce=None):
    if nonce is None:
        return dict(schema="ds_workbench.publication.v1", role=role, state=state)
    return dict(schema="ds_workbench.live.v1", role=role, state=state, nonce=nonce)


def sign(key, role, state, nonce=None):
    msg = body(role, state, nonce)
    return dict(body=msg, signature=key.sign(canonical(msg)).hex())


def authenticated(item, trust, role, nonce=None):
    """Verify one specific authority and envelope, returning its signed position."""
    need(set(item) == {"body", "signature"})
    b = item["body"]
    need(b == body(role, b["state"], nonce))
    need(b["state"]["scope_sha256"] == digest(trust))
    check_signature(trust[role], b, item["signature"])
    return b["state"]


@contextmanager
def db(path, new=False):
    """One local SQLite transaction. The caller defines storage, state and all comparisons."""
    path = Path(path)
    if new:
        os.close(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
    with closing(sqlite3.connect(path.absolute().as_uri()+"?mode=rw", uri=True, isolation_level=None)) as con:
        con.execute("BEGIN IMMEDIATE")
        yield con
        con.commit()


def ask(query, nonce, timeout):
    """Run a bounded read. Caller chooses the nonce and enforces the full elapsed deadline."""
    result = Future()

    def call():
        try:
            result.set_result(query(nonce))
        except Exception as exc:
            result.set_exception(exc)

    Thread(target=call, daemon=True).start()
    return result.result(timeout)
