"""Collect signed source and panel statements against a frozen request and an external receipt log."""
from copy import deepcopy
from html import escape
import re

from .core.protocol import _digest, canonical, is_digest
from .follow_up import _instant, _timed_roster, _utc, _validate, _values
from .resolution import ACTIONS, ISSUES, _check_request, _note, _token, resolve_revision

CASE = "ds_workbench.collection.v1"
ENTRY = "ds_workbench.submission.v1"
SEAL = "ds_workbench.closure.v1"
SOURCE_FIELDS = {"owner", "export", "version", "ticket", "reason", "outcomes_sha256",
                 "complete_through", "issued_at", "request_sha256"}
REVIEW_FIELDS = {"reviewer", "decision", "reason", "reviewed_at", "source_sha256"}
OPEN = "unanswered_objection"


def _keys():
    try:
        from cryptography.exceptions import InvalidSignature
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    except ImportError:
        raise ValueError("Install ds-workbench[evidence] to verify signed submissions.") from None
    return Ed25519PublicKey, InvalidSignature


def _check_signature(key, body, signature):
    public, invalid = _keys()
    if not isinstance(signature, str) or not re.fullmatch("[0-9a-f]{128}", signature):
        raise ValueError("Invalid evidence signature format.")
    try:
        public.from_public_bytes(bytes.fromhex(key)).verify(bytes.fromhex(signature), canonical(body).encode("ascii"))
    except (ValueError, invalid):
        raise ValueError("Evidence signature failed. Restore the original statement and check the registered key.") from None


def _sign(key, body):
    # The caller supplies a key object or external signer. Never serialize or load signing keys here.
    return key.sign(canonical(body).encode("ascii")).hex()


def _fields(obj, names):
    if not isinstance(obj, dict) or set(obj) != names:
        raise ValueError("Unexpected evidence fields. Restore the original record.")


def _identity(case, checkpoint_sha256):
    _fields(case, {"schema", "request", "custodian", "public_keys"})
    request, custodian, keys = case["request"], case["custodian"], case["public_keys"]
    if case["schema"] != CASE or not is_digest(checkpoint_sha256) or not isinstance(request, dict):
        raise ValueError("Restore the case and current checkpoint pin.")
    _check_request(request, checkpoint_sha256)
    signers = {request["owner"], *request["reviewers"]}
    if not _token(custodian) or custodian in signers or custodian == request["analyst"]:
        raise ValueError("Register a custodian distinct from the analyst, owner and reviewers.")
    if (not isinstance(keys, dict) or set(keys) != signers | {custodian}
            or not all(is_digest(k) and k != "0"*64 for k in keys.values())
            or len(set(keys.values())) != len(keys)):
        raise ValueError("Supply a distinct raw Ed25519 public key in lowercase hex for each registered signer.")


def start_collection(request, *, request_sha256, checkpoint_sha256, custodian, public_keys):
    """Freeze a case before collecting statements. Retain protocol_digest(book['case']) separately."""
    if not is_digest(request_sha256) or _digest(request) != request_sha256:
        raise ValueError("Restore the independently registered resolution request.")
    case = dict(schema=CASE, request=deepcopy(request), custodian=custodian, public_keys=deepcopy(public_keys))
    _identity(case, checkpoint_sha256)
    return dict(case=case, rounds=[])


def _inventory(items):
    if (not isinstance(items, list) or not all(map(is_digest, items))
            or len(items) != len(set(items))):
        raise ValueError("Supply the complete independent list of distinct submission receipts.")
    return sorted(items)


def _entry(book, pins, role, data, addresses, signer):
    body = dict(schema=ENTRY, case_sha256=pins["case_sha256"], previous_sha256=pins["head_sha256"],
                role=role, data=data, addresses=addresses)
    item = dict(body=body, signature=_sign(signer, body))
    _read_entry(item, book["case"], pins["case_sha256"], pins["head_sha256"])
    return item


def _read_entry(item, case, pin, previous):
    _fields(item, {"body", "signature"})
    body = item["body"]
    _fields(body, {"schema", "case_sha256", "previous_sha256", "role", "data", "addresses"})
    if body["schema"] != ENTRY or body["case_sha256"] != pin or body["previous_sha256"] != previous:
        raise ValueError("Statement belongs to another case or round. Obtain a fresh signed submission.")
    r, data, role = case["request"], body["data"], body["role"]
    answers = _inventory(body["addresses"])
    if role == "source":
        _fields(data, SOURCE_FIELDS)
        actor = data["owner"]
        if actor != r["owner"] or answers or data["request_sha256"] != _digest(r):
            raise ValueError("Wrong source owner or request.")
    elif role == "review":
        _fields(data, REVIEW_FIELDS)
        actor = data["reviewer"]
        if actor not in r["reviewers"] or data["decision"] not in ("accept", "object", "abstain"):
            raise ValueError("Unknown reviewer or decision.")
        if answers and data["decision"] != "accept":
            raise ValueError("Only explicit acceptance can answer an earlier objection.")
    else:
        raise ValueError("Unknown evidence role.")
    if not _note(data["reason"]):
        raise ValueError("Record a reason for each submission.")
    _check_signature(case["public_keys"][actor], body, item["signature"])
    return role, data


def _seal(pin, previous, closed, receipts):
    return dict(schema=SEAL, case_sha256=pin, previous_sha256=previous, closed_at=closed, receipts=receipts)


def _evaluate(case, pin, previous, earliest, submissions, closed, objections, number):
    """Check all signatures and scope before asking the existing resolver for a single-round decision."""
    request = case["request"]
    if _instant(closed) <= earliest:
        raise ValueError("Close each round after the previous closure or case opening.")
    sources, reviews, answered, raised = [], [], set(), {}
    for item in submissions:
        role, data = _read_entry(item, case, pin, previous)
        if role == "source":
            issued = _instant(data["issued_at"])
            if issued < earliest or issued > _instant(closed) or _instant(data["complete_through"]) > issued:
                raise ValueError("Source chronology conflicts with the round.")
            sources.append(data)
        else:
            actor = data["reviewer"]
            for receipt in item["body"]["addresses"]:
                if receipt not in objections or objections[receipt]["reviewer"] != actor:
                    raise ValueError("Only the original reviewer may answer their open objection.")
                answered.add(receipt)
            if data["decision"] == "object":
                raised[_digest(item)] = dict(reviewer=actor, round=number)
            reviews.append(data)
    issued_by_hash = {_digest(s): _instant(s["issued_at"]) for s in sources}
    for review in reviews:
        ref = review["source_sha256"]
        if not is_digest(ref) or ref not in issued_by_hash:
            raise ValueError("A signed review lacks its exact source declaration.")
        if not issued_by_hash[ref] <= _instant(review["reviewed_at"]) <= _instant(closed):
            raise ValueError("Review chronology conflicts with the round.")
    request_pin = _digest(request)
    evidence = dict(sources=sources, reviews=reviews, request_sha256=request_pin, closed_at=closed)
    decision = resolve_revision(request, request_sha256=request_pin, checkpoint_sha256=request["checkpoint_sha256"],
                                evidence=evidence, evidence_sha256=_digest(evidence))
    issues = list(decision["issues"])
    # A disputed round cannot discharge an old objection, even with one fresh acceptance.
    if not issues:
        for receipt in answered:
            objections.pop(receipt)
    objections.update(raised)
    if objections and not issues:
        issues.append(OPEN)
    return dict(number=number, closed_at=closed, issues=issues, objections=len(objections),
                action="hold" if issues else decision["action"],
                selected=None if issues else decision["selected"])


def _replay(book, *, case_sha256, checkpoint_sha256, head_sha256, receipts):
    _fields(book, {"case", "rounds"})
    case, rounds = book["case"], book["rounds"]
    if (not is_digest(case_sha256) or not is_digest(head_sha256) or _digest(case) != case_sha256
            or not isinstance(rounds, list)):
        raise ValueError("Restore the independently registered case and head.")
    _identity(case, checkpoint_sha256)
    last = _instant(case["request"]["opened_at"])
    previous, seen, history, objections = case_sha256, [], [], {}
    for number, row in enumerate(rounds, 1):
        _fields(row, {"submissions", "closed_at", "signature"})
        entries, closed = row["submissions"], row["closed_at"]
        if not isinstance(entries, list):
            raise ValueError("Expected the original round submissions.")
        ids = _inventory([_digest(item) for item in entries])
        seal = _seal(case_sha256, previous, closed, ids)
        _check_signature(case["public_keys"][case["custodian"]], seal, row["signature"])
        history.append(_evaluate(case, case_sha256, previous, last, entries, closed, objections, number))
        seen.extend(ids)
        previous, last = _digest(row), _instant(closed)
    if _inventory(receipts) != _inventory(seen):
        raise ValueError("Submission receipts differ from the independent register. Reconcile omissions or additions.")
    if previous != head_sha256:
        raise ValueError("This is not the registered collection head. Check for an older or competing history.")
    return history, objections, last


def sign_source(book, frame, *, assignments, plan, signing_key, export, version, ticket, reason,
                complete_through, issued_at, **pins):
    """Recompute the proposed source from the original rows before signing the declaration."""
    _, _, last = _replay(book, **pins)
    request = book["case"]["request"]
    _validate(plan, request["plan_sha256"])
    _, roster, _, _, _ = _timed_roster(assignments, plan)
    values = _values(frame, plan, roster, "replacement")
    outcomes_sha256 = _digest(sorted(values.items()))
    expected = dict(outcomes_sha256=outcomes_sha256, complete=None not in values.values())
    if not _token(export) or request["candidates"].get(export) != expected:
        raise ValueError("Source differs from the named candidate by account. Reconcile the export before signing.")
    if _instant(issued_at) < last or _instant(complete_through) > _instant(issued_at):
        raise ValueError("Check the proposed source coverage and issue time.")
    data = dict(owner=request["owner"], request_sha256=_digest(request), export=export, version=version,
                ticket=ticket, reason=reason, outcomes_sha256=outcomes_sha256,
                complete_through=_utc(_instant(complete_through)), issued_at=_utc(_instant(issued_at)))
    return _entry(book, pins, "source", data, [], signing_key)


def sign_review(book, source, *, reviewer, signing_key, decision, reason, reviewed_at, addresses=None, **pins):
    """Review one signed source. Reference earlier objection receipts explicitly when accepting a remedy."""
    _, objections, last = _replay(book, **pins)
    role, data = _read_entry(source, book["case"], pins["case_sha256"], pins["head_sha256"])
    if (role != "source" or _instant(data["issued_at"]) < last
            or _instant(reviewed_at) < _instant(data["issued_at"])):
        raise ValueError("Review the current signed source after issuance.")
    answers = _inventory([] if addresses is None else addresses)
    if any(k not in objections or objections[k]["reviewer"] != reviewer for k in answers):
        raise ValueError("Only the original reviewer may answer their open objection.")
    review = dict(reviewer=reviewer, source_sha256=_digest(data), decision=decision, reason=reason,
                  reviewed_at=_utc(_instant(reviewed_at)))
    return _entry(book, pins, "review", review, answers, signing_key)


def close_round(book, submissions, *, signing_key, submission_receipts, closed_at, **pins):
    """Return a new history. Check this round's separate inventory before the custodian signs."""
    history, objections, last = _replay(book, **pins)
    if not isinstance(submissions, list):
        raise ValueError("Supply the original signed submissions.")
    entries = sorted(deepcopy(submissions), key=_digest)
    ids = _inventory([_digest(item) for item in entries])
    if ids != _inventory(submission_receipts):
        raise ValueError("Reconcile all independently registered receipts before closing this round.")
    closed = _utc(_instant(closed_at))
    pin, head, case = pins["case_sha256"], pins["head_sha256"], book["case"]
    _evaluate(case, pin, head, last, entries, closed, objections, len(history)+1)
    seal = _seal(pin, head, closed, ids)
    signature = _sign(signing_key, seal)
    _check_signature(case["public_keys"][case["custodian"]], seal, signature)
    new = deepcopy(book)
    new["rounds"].append(dict(submissions=entries, closed_at=closed, signature=signature))
    return new


def verify_collection(book, *, case_sha256, checkpoint_sha256, head_sha256, receipts):
    """Replay a snapshot. Use a reader RegisterStore.verify_current for a live freshness check."""
    history, objections, _ = _replay(book, case_sha256=case_sha256, checkpoint_sha256=checkpoint_sha256,
                                     head_sha256=head_sha256, receipts=receipts)
    if not history:
        raise ValueError("No closed round. Retain the hold.")
    request = book["case"]["request"]
    pending = [dict(receipt=k, **obj) for k, obj in sorted(objections.items())]
    latest = history[-1]
    return CollectionReport(experiment_id=request["experiment_id"], checkpoint_sha256=checkpoint_sha256,
                            case_sha256=case_sha256, head_sha256=head_sha256, receipts_sha256=_digest(sorted(receipts)),
                            history=history, open_objections=pending, action=latest["action"],
                            issues=latest["issues"], selected=latest["selected"], review_verdict=request["review_verdict"])


class CollectionReport(dict):
    """Derived summary only. Recipients need the signed history and current independent register."""

    def _lines(self):
        yield f"{self['experiment_id']} · Round {len(self['history'])} · {self['history'][-1]['closed_at']}"
        if "freshness" in self:
            yield ACTIONS[self["action"]]
            check = self["freshness"]
            if "reader" in check:
                yield f"Publisher, witness and registrar agreed at {check['checked_at']}. Check again before reuse."
                yield f"Reader · {check['reader']} · Position SHA-256 · {check['position_sha256']}"
                if check["prior_round"] is not None:
                    yield f"Confirmed the retained history through round {check['prior_round']}."
            else:
                yield f"Publisher and witness agreed at {check['checked_at']}. Legacy check without a registrar."
                yield "First use and recovery cannot rule out a rollback of both authorities."
        else:
            yield "Snapshot only · Freshness unverified"
            yield "Decision at this snapshot · " + ACTIONS[self["action"]]
        if self["selected"]:
            yield f"Agreed export · {self['selected']['export']} · Version · {self['selected']['version']}"
        for code in self["issues"]:
            yield ("Have the original reviewer explicitly answer the outstanding objection."
                   if code == OPEN else ISSUES[code])
        yield f"Original verdict · {self['review_verdict']}"
        for row in self["history"]:
            label = "Last in this history" if row is self["history"][-1] else "Superseded"
            yield (f"{label} · Round {row['number']} · {row['action'].replace('_', ' ')} "
                   f"· Open objections {row['objections']}")
        yield "Check the latest independent register and key ownership. No new test or rollout approval."

    def __str__(self):
        return "\n".join(self._lines())

    def _repr_html_(self):
        title, action, *more = self._lines()
        color = "#075e55" if "freshness" in self and self["action"] == "resume_review" else "#993910"
        return (f'<article style="border-left:4px solid {color};background:white;color:#153047;'
                'font:14px/1.5 system-ui;padding:16px;max-width:780px;overflow-wrap:anywhere">'
                f'<h3 style="margin:4px 0">{escape(title)}</h3><strong>{escape(action)}</strong>'
                + "".join(f'<p style="margin:6px 0">{escape(line)}</p>' for line in more)
                + f'<small>Collection head · {escape(self["head_sha256"])}</small></article>')
