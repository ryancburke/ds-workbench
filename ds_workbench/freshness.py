"""Confirm an evidence register against live authorities and a retained local history.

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
ENROLLED = "ds_workbench.register.v2"
PUBLICATION = "ds_workbench.publication.v1"
LIVE = "ds_workbench.live.v1"
AUTHORITIES = ("publisher", "witness")
ENROLLED_AUTHORITIES = (*AUTHORITIES, "registrar")
MESSAGES = {
    "trust": "Restore the independently enrolled case, checkpoint and distinct authority keys.",
    "enrollment": "Get the current position digest independently from the registrar. Do not use the packet or a backup.",
    "storage": "Restore the enrolled store or recover to a new reader path under independent control.",
    "invalid": "The collection or independent receipt inventory failed verification.",
    "publication": "Obtain each required predecessor approval for this exact register.",
    "conflict": "This update does not extend the registered head. Retrieve the accepted history and reconcile.",
    "unavailable": "A live authority is unavailable. Retain the hold and retry all services.",
    "expired": "The live check timed out. Start a new check against all authorities.",
    "proof": "The response failed authentication or belongs to a different request. Obtain fresh replies.",
    "diverged": "The authorities report different registers. Reconcile them before retrying.",
    "superseded": "The supplied history differs from the live register. Recover the current signed history.",
    "rollback": "This history lost or replaced a previously verified round. Escalate to independent custody.",
}


class FreshnessError(ValueError):
    """No decision is available. The code identifies the failed check, never a fallback verdict."""

    def __init__(self, code):
        self.code = code
        super().__init__(MESSAGES[code])


def _roles(trust):
    return ENROLLED_AUTHORITIES if trust["schema"] == ENROLLED else AUTHORITIES


def _trust(trust):
    if not isinstance(trust, dict) or trust.get("schema") not in (TRUST, ENROLLED):
        raise FreshnessError("trust")
    roles = _roles(trust)
    fields = {"schema", "case_sha256", "checkpoint_sha256", *roles}
    if (set(trust) != fields
            or not all(is_digest(trust[k]) and trust[k] != "0"*64 for k in fields - {"schema"})
            or len({trust[r] for r in roles}) != len(roles)):
        raise FreshnessError("trust")


def _scope(case, trust):
    _trust(trust)
    if _digest(case) != trust["case_sha256"]:
        raise FreshnessError("trust")
    _identity(case, trust["checkpoint_sha256"])
    if any(trust[r] in case["public_keys"].values() for r in _roles(trust)):
        raise FreshnessError("trust")


def register_trust(book, *, case_sha256, checkpoint_sha256, publisher_key, witness_key, registrar_key=None):
    """Pin inputs independently. Omitting registrar_key constructs a legacy v1 scope only."""
    trust = dict(schema=TRUST, case_sha256=case_sha256, checkpoint_sha256=checkpoint_sha256,
                 publisher=publisher_key, witness=witness_key)
    if registrar_key is not None:
        trust.update(schema=ENROLLED, registrar=registrar_key)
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
    roles = _roles(trust)
    if not isinstance(replies, dict) or any(replies.get(r) is None for r in roles):
        raise FreshnessError("unavailable")
    try:
        if set(replies) != set(roles):
            raise ValueError()
        first, *others = [_authenticate(replies[r], trust, r, nonce) for r in roles]
    except (KeyError, ValueError, TypeError, OverflowError):
        raise FreshnessError("proof") from None
    if any(other != first for other in others):
        raise FreshnessError("diverged")
    if first != expected:
        raise FreshnessError("superseded")


class RegisterStore:
    """One local role in a case. Reopen with independently pinned trust and the original role."""

    def __init__(self, path, *, trust, role, allow_legacy=False):
        _trust(trust)
        if role not in (*_roles(trust), "reader"):
            raise FreshnessError("trust")
        if role == "reader" and trust["schema"] == TRUST and allow_legacy is not True:
            raise FreshnessError("enrollment")
        self._role = role
        self._trust = deepcopy(trust)
        self._path = Path(path).absolute()
        self._binding = _digest([role, trust])

    @classmethod
    def create(cls, path, *, trust, role, allow_legacy=False):
        """Create an authority store. Use enroll_reader for protected readers."""
        store = cls(path, trust=trust, role=role, allow_legacy=allow_legacy)
        if role == "reader" and trust["schema"] == ENROLLED:
            raise FreshnessError("enrollment")
        store._initialize(0, trust["case_sha256"])
        return store

    def _initialize(self, number, head):
        os.close(os.open(self._path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
        with self._transaction(initialize=True) as db:
            db.execute("CREATE TABLE enrollment (binding TEXT, number INTEGER, head TEXT)")
            db.execute("INSERT INTO enrollment VALUES (?, ?, ?)", (self._binding, number, head))
            db.execute("CREATE TABLE publications (number INTEGER PRIMARY KEY, statement TEXT NOT NULL)")

    @contextmanager
    def _transaction(self, *, initialize=False, write=True):
        try:
            uri = self._path.as_uri() + ("?mode=rw" if write else "?mode=ro")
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
        """Append one round. The witness needs publisher approval, the registrar needs both approvals."""
        role, trust = self._role, self._trust
        state, _ = _candidate(book, register, trust)
        if role == "reader" or (role == "publisher" and approval is not None):
            raise FreshnessError("trust")
        if role in ("witness", "registrar"):
            try:
                approvals = {"publisher": approval} if role == "witness" else approval
                needed = ("publisher",) if role == "witness" else AUTHORITIES
                if (not isinstance(approvals, dict) or set(approvals) != set(needed)
                        or any(_authenticate(approvals[r], trust, r) != state for r in needed)):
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
        if self._role not in _roles(self._trust) or not is_digest(nonce):
            raise FreshnessError("trust")
        with self._transaction(write=False) as db:
            _, _, last = self._tip(db)
            if last is None:
                raise FreshnessError("unavailable")
            return _signed(signing_key, self._trust, self._role, last["body"]["state"], nonce)

    def position_sha256(self):
        """Registrar only. Issue this commitment to the latest signed state via a separate channel."""
        if self._role != "registrar":
            raise FreshnessError("trust")
        with self._transaction(write=False) as db:
            _, _, last = self._tip(db)
            if last is None:
                raise FreshnessError("unavailable")
            return _digest(last["body"]["state"])

    @classmethod
    def enroll_reader(cls, path, *, trust, book, register, position_sha256, query, timeout=5.0,
                      recover=False, backup=None):
        """Return the first verified report, creating a seeded reader at a NEW path.

        Obtain position_sha256 from the independent registrar outside the delivery.
        For replacement, supply recover=True and, if available, a quiescent reader backup.
        A backup adds a prefix check. It can never authorize a read.
        """
        reader = cls(path, trust=trust, role="reader")
        if (type(recover) is not bool or (backup is not None and not recover)
                or not is_digest(position_sha256)):
            raise FreshnessError("enrollment")
        if reader._path.exists():
            raise FileExistsError("Keep the existing reader. Choose a new path.")
        mode = "recovered" if recover else "enrolled"
        return reader._verify(book, register, query, timeout, mode, position_sha256, backup)

    def verify_current(self, book, *, register, query, timeout=5.0):
        """Verify every live response and atomically advance a retained reader.

        query(nonce) returns one signed reply per authority. Supply a bounded transport.
        No cached decision is returned if any authority or the local reader state fails.
        """
        return self._verify(book, register, query, timeout, "returning")

    def _prefix(self, db, frozen):
        n, head = db.execute("SELECT number, head FROM enrollment").fetchone()
        minimum = 1 if self._trust["schema"] == ENROLLED else 0
        if type(n) is not int or not minimum <= n <= len(frozen["rounds"]):
            raise FreshnessError("rollback")
        expected = _digest(frozen["rounds"][n-1]) if n else self._trust["case_sha256"]
        if head != expected:
            raise FreshnessError("rollback")
        return n

    def _verify(self, book, register, query, timeout, mode, pin=None, backup=None):
        if self._role != "reader":
            raise FreshnessError("trust")
        if type(timeout) not in (int, float) or not 0 < timeout <= 30 or not math.isfinite(timeout):
            raise ValueError("Use a live read timeout above zero and at most 30 seconds.")
        frozen = deepcopy(book)
        state, report = _candidate(frozen, deepcopy(register), self._trust)
        if mode != "returning" and pin != _digest(state):
            raise FreshnessError("enrollment")
        previous_round = None
        if backup is not None:
            saved = RegisterStore(backup, trust=self._trust, role="reader")
            with saved._transaction(write=False) as db:
                previous_round = saved._prefix(db, frozen)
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
        if mode == "returning":
            with self._transaction() as db:
                previous_round = self._prefix(db, frozen)
                elapsed()
                db.execute("UPDATE enrollment SET number=?, head=?", (state["number"], state["head_sha256"]))
        else:
            elapsed()
            self._initialize(state["number"], state["head_sha256"])
        report["freshness"] = dict(checked_at=datetime.now(timezone.utc).isoformat(),
                                   elapsed_seconds=elapsed(), responses=replies)
        if self._trust["schema"] == ENROLLED:
            report["freshness"].update(reader=mode, prior_round=previous_round, position_sha256=_digest(state))
        return report
