"""Confirm an evidence register against two live authorities and a retained local history.

Each role owns one local SQLite file per enrolled case. Private keys and transport
belong to the caller. A signed read is only evidence about that particular read.
"""
from concurrent.futures import Future
from contextlib import contextmanager, closing
from copy import deepcopy
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import secrets
import sqlite3
from threading import Thread
import time

from .core.protocol import _digest, canonical, is_digest
from .evidence import _check_signature, _identity, _inventory, _sign, verify_collection

TRUST = "ds_workbench.register.v1"
PUBLICATION = "ds_workbench.publication.v1"
LIVE = "ds_workbench.live.v1"
AUTHORITIES = ("publisher", "witness")
MESSAGES = {
    "trust": "Restore the independently enrolled case, checkpoint and two separate authority keys.",
    "storage": "Restore the enrolled register store. Do not initialize a replacement from the packet.",
    "invalid": "The collection or independent receipt inventory failed verification.",
    "publication": "Verify the publisher's approval for this exact register before witnessing it.",
    "conflict": "This update does not extend the registered head. Retrieve the accepted history and reconcile.",
    "unavailable": "A live authority is unavailable. Retain the hold and retry both services.",
    "expired": "The live check timed out. Start a new check against both authorities.",
    "proof": "The response failed authentication or belongs to a different request. Obtain fresh replies.",
    "diverged": "The publisher and witness report different registers. Reconcile them before retrying.",
    "superseded": "The supplied history differs from the live register. Recover the current signed history.",
    "rollback": "This history lost or replaced a previously verified round. Escalate to independent custody.",
}


class FreshnessError(ValueError):
    """No decision is available. The code identifies the failed check, never a fallback verdict."""

    def __init__(self, code):
        self.code = code
        super().__init__(MESSAGES[code])


def _trust(trust):
    fields = {"schema", "case_sha256", "checkpoint_sha256", *AUTHORITIES}
    if (not isinstance(trust, dict) or set(trust) != fields or trust["schema"] != TRUST
            or not all(is_digest(trust[k]) and trust[k] != "0"*64 for k in fields - {"schema"})
            or trust["publisher"] == trust["witness"]):
        raise FreshnessError("trust")


def _scope(case, trust):
    _trust(trust)
    if _digest(case) != trust["case_sha256"]:
        raise FreshnessError("trust")
    _identity(case, trust["checkpoint_sha256"])
    if any(trust[r] in case["public_keys"].values() for r in AUTHORITIES):
        raise FreshnessError("trust")


def register_trust(book, *, case_sha256, checkpoint_sha256, publisher_key, witness_key):
    """Pin these inputs independently at enrollment. Never enroll keys from a delivered history."""
    trust = dict(schema=TRUST, case_sha256=case_sha256, checkpoint_sha256=checkpoint_sha256,
                 publisher=publisher_key, witness=witness_key)
    _scope(book["case"], trust)
    return trust


def _candidate(book, register, trust):
    try:
        _scope(book["case"], trust)
        if not isinstance(register, dict) or set(register) != {
                "case_sha256", "checkpoint_sha256", "head_sha256", "receipts"}:
            raise FreshnessError("invalid")
        report = verify_collection(book, **register)
        rows = book["rounds"]
        previous = _digest(rows[-2]) if len(rows) > 1 else trust["case_sha256"]
        normalized = dict(register, receipts=_inventory(register["receipts"]))
        state = dict(scope_sha256=_digest(trust), number=len(rows), previous_sha256=previous,
                     head_sha256=report["head_sha256"], register_sha256=_digest(normalized))
        return state, report
    except FreshnessError:
        raise
    except (KeyError, ValueError, TypeError, OverflowError, AttributeError):
        raise FreshnessError("invalid") from None


def _statement(role, state, nonce=None):
    if nonce is None:
        return dict(schema=PUBLICATION, role=role, state=state)
    return dict(schema=LIVE, role=role, state=state, nonce=nonce)


def _authenticate(item, trust, role, nonce=None):
    if not isinstance(item, dict) or set(item) != {"body", "signature"}:
        raise ValueError("Invalid signed statement.")
    body = item["body"]
    state = body["state"]
    if (not isinstance(state, dict) or set(state) != {"scope_sha256", "number", "previous_sha256",
                                                     "head_sha256", "register_sha256"}
            or state["scope_sha256"] != _digest(trust)
            or type(state["number"]) is not int or state["number"] < 1
            or not all(is_digest(v) for k, v in state.items() if k != "number")
            or body != _statement(role, state, nonce)):
        raise ValueError("Invalid register binding.")
    _check_signature(trust[role], body, item["signature"])
    return state


def _signed(key, trust, role, state, nonce=None):
    body = _statement(role, state, nonce)
    signature = _sign(key, body)
    _check_signature(trust[role], body, signature)
    return dict(body=body, signature=signature)


def _ask(query, nonce, timeout):
    # Transport callbacks should also have their own deadline. Never consume a late result.
    reply = Future()

    def invoke():
        try:
            reply.set_result(deepcopy(query(nonce)))
        except Exception:
            reply.set_exception(FreshnessError("unavailable"))

    Thread(target=invoke, daemon=True).start()
    try:
        return reply.result(timeout)
    except TimeoutError:
        raise FreshnessError("expired") from None


def _live(replies, trust, nonce, expected):
    if not isinstance(replies, dict) or any(replies.get(r) is None for r in AUTHORITIES):
        raise FreshnessError("unavailable")
    try:
        if set(replies) != set(AUTHORITIES):
            raise ValueError()
        first, second = (_authenticate(replies[r], trust, r, nonce) for r in AUTHORITIES)
    except (KeyError, ValueError, TypeError, OverflowError):
        raise FreshnessError("proof") from None
    if first != second:
        raise FreshnessError("diverged")
    if first != expected:
        raise FreshnessError("superseded")


class RegisterStore:
    """One local role in a case. Reopen with independently pinned trust and the original role."""

    def __init__(self, path, *, trust, role):
        _trust(trust)
        if role not in (*AUTHORITIES, "reader"):
            raise FreshnessError("trust")
        self._role = role
        self._trust = deepcopy(trust)
        self._path = Path(path).absolute()
        self._binding = _digest([role, trust])

    @classmethod
    def create(cls, path, *, trust, role):
        """One-time enrollment. Never overwrite an existing store or silently recreate lost state."""
        store = cls(path, trust=trust, role=role)
        os.close(os.open(store._path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
        with store._transaction(initialize=True) as db:
            db.execute("CREATE TABLE enrollment (binding TEXT, number INTEGER, head TEXT)")
            db.execute("INSERT INTO enrollment VALUES (?, 0, ?)", (store._binding, trust["case_sha256"]))
            db.execute("CREATE TABLE publications (number INTEGER PRIMARY KEY, statement TEXT NOT NULL)")
        return store

    @contextmanager
    def _transaction(self, *, initialize=False, write=True):
        try:
            uri = self._path.as_uri() + "?mode=rw"
            with closing(sqlite3.connect(uri, uri=True, timeout=1, isolation_level=None)) as db:
                db.execute("PRAGMA synchronous=FULL")
                db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
                if not initialize:
                    rows = db.execute("SELECT binding FROM enrollment").fetchall()
                    if rows != [(self._binding,)]:
                        raise FreshnessError("storage")
                yield db
                db.commit()
        except sqlite3.Error:
            raise FreshnessError("storage") from None

    def _tip(self, db):
        """Recheck the signed local chain. Never sign a state supplied by a reader."""
        previous = self._trust["case_sha256"]
        last = None
        count = 0
        try:
            for n, raw in db.execute("SELECT number, statement FROM publications ORDER BY number"):
                item = json.loads(raw)
                state = _authenticate(item, self._trust, self._role)
                if (state["previous_sha256"] != previous or state["number"] != n or n != count + 1
                        or canonical(item) != raw):
                    raise FreshnessError("storage")
                count, previous, last = n, state["head_sha256"], item
            if (count, previous) != db.execute("SELECT number, head FROM enrollment").fetchone():
                raise FreshnessError("storage")
        except (ValueError, KeyError, TypeError):
            raise FreshnessError("storage") from None
        return count, previous, last

    def publish(self, book, *, register, signing_key, approval=None):
        """Append one verified round. Witnesses require the corresponding signed publisher approval."""
        role, trust = self._role, self._trust
        state, _ = _candidate(book, register, trust)
        if role == "reader" or (role == "publisher" and approval is not None):
            raise FreshnessError("trust")
        if role == "witness":
            try:
                if _authenticate(approval, trust, "publisher") != state:
                    raise ValueError()
            except (ValueError, TypeError, KeyError):
                raise FreshnessError("publication") from None
        with self._transaction() as db:
            count, previous, last = self._tip(db)
            if last and last["body"]["state"] == state:
                return last  # Exact retry after an acknowledgment was lost.
            n = state["number"]
            if n != count + 1 or state["previous_sha256"] != previous:
                raise FreshnessError("conflict")
            item = _signed(signing_key, trust, role, state)
            db.execute("INSERT INTO publications VALUES (?, ?)", (n, canonical(item)))
            db.execute("UPDATE enrollment SET number=?, head=?", (n, state["head_sha256"]))
        return item

    def respond(self, nonce, *, signing_key):
        """Read only the latest committed position and sign it for a fresh recipient challenge."""
        if self._role not in AUTHORITIES or not is_digest(nonce):
            raise FreshnessError("trust")
        with self._transaction(write=False) as db:
            _, _, last = self._tip(db)
            if last is None:
                raise FreshnessError("unavailable")
            return _signed(signing_key, self._trust, self._role, last["body"]["state"], nonce)

    def verify_current(self, book, *, register, query, timeout=5.0):
        """Verify both live responses and atomically advance a reader's retained position.

        query(nonce) returns {'publisher': ..., 'witness': ...}. Supply a bounded transport.
        No cached decision is returned if either authority or the local reader state fails.
        """
        if self._role != "reader":
            raise FreshnessError("trust")
        if type(timeout) not in (int, float) or not 0 < timeout <= 30 or not math.isfinite(timeout):
            raise ValueError("Use a live read timeout above zero and at most 30 seconds.")
        frozen = deepcopy(book)
        state, report = _candidate(frozen, register, self._trust)
        nonce = secrets.token_hex(32)
        start, wall = time.monotonic(), time.time()

        def elapsed():
            delta = time.time() - wall
            duration = max(time.monotonic() - start, delta)
            if delta < 0 or duration > timeout:
                raise FreshnessError("expired")
            return duration

        replies = _ask(query, nonce, timeout)
        elapsed()
        _live(replies, self._trust, nonce, state)
        with self._transaction() as db:
            n, head = db.execute("SELECT number, head FROM enrollment").fetchone()
            if type(n) is not int or not 0 <= n <= state["number"]:
                raise FreshnessError("rollback")
            expected = _digest(frozen["rounds"][n-1]) if n else self._trust["case_sha256"]
            if head != expected:
                raise FreshnessError("rollback")
            elapsed()
            db.execute("UPDATE enrollment SET number=?, head=?", (state["number"], state["head_sha256"]))
        report["freshness"] = dict(checked_at=datetime.now(timezone.utc).isoformat(),
                                   elapsed_seconds=elapsed(), responses=replies)
        return report
