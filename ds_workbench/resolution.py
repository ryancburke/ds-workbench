"""Adjudicate one revision against a separately retained record of source and panel decisions."""
from copy import deepcopy
from html import escape
import re

from . import __version__
from .core.protocol import _digest, is_digest
from .follow_up import MEASURED_UPDATE, _instant, _timed_roster, _utc, _validate, _values, verify_update
from .revisions import verify_investigation

REQUEST = "ds_workbench.resolution_request.v1"
SCHEMA = "ds_workbench.resolution.v1"

# The versioned policy requires the complete panel. Neither the analyst nor the owner votes.
ISSUES = {
    "no_source": "Obtain a declaration from the registered source owner.",
    "competing_sources": "Ask the owner to reconcile competing declarations and issue one current version.",
    "provenance": "Obtain the named owner, version, ticket, explanation and complete source record.",
    "wrong_owner": "Confirm the declaration with the registered source owner.",
    "stale_source": "Obtain a declaration for this exact request.",
    "unknown_export": "Supply the named export in a new request.",
    "wrong_mapping": "Reconcile the declared fingerprint with the named export by account.",
    "incomplete_export": "Recover the missing outcomes before adopting this export.",
    "coverage": "Obtain source coverage through the registered checkpoint cutoff.",
    "chronology": "Check the source cutoff, issue time, review times and closure time.",
    "panel_incomplete": "Obtain a decision from every registered reviewer.",
    "unexpected_reviewer": "Reconcile the reviewer roster. The owner and analyst cannot vote.",
    "duplicate_review": "Reconcile duplicate responses. Keep one current decision per reviewer.",
    "stale_review": "Request fresh reviews of this exact source declaration.",
    "review_record": "Obtain a complete review with a decision, time and rationale.",
    "objection": "Resolve the objection independently and obtain a fresh panel decision.",
    "abstention": "Resolve the abstention. Each reviewer must explicitly accept.",
}
ACTIONS = {
    "hold": "Keep the revision on hold. No authoritative export was established.",
    "record_delivery": "The agreed export differs from the latest delivery. Record it and reopen the case.",
    "replace_analysis": "Retire the original result. A corrected analysis requires a separate reviewed plan.",
    "keep_limitations": "The original values were confirmed. The original statistical restriction remains.",
    "resume_review": "The original values were confirmed. Return to the original review with all its limitations.",
}


def _token(value):
    return isinstance(value, str) and re.fullmatch(r"[a-z0-9][a-z0-9._-]{0,79}", value) is not None


def _note(value):
    return isinstance(value, str) and bool(value.strip()) and value.isprintable()


def _panel(analyst, owner, reviewers):
    if not isinstance(reviewers, (tuple, list)) or len(reviewers) < 2:
        raise ValueError("Register at least two independent reviewers.")
    actors = [analyst, owner, *reviewers]
    if not all(map(_token, actors)) or len(set(actors)) != len(actors):
        raise ValueError("Use distinct lowercase identifiers for the analyst, source owner and reviewers.")


def prepare_resolution(exports, *, assignments, plan, plan_sha256, checkpoint, checkpoint_sha256,
                       investigation, investigation_sha256, analyst, owner, reviewers, opened_at):
    """Freeze the candidates and independent roles for a held delivery. Save protocol_digest(request)."""
    protocol = _validate(plan, plan_sha256)
    verify_update(checkpoint, plan_sha256=plan_sha256, head_sha256=checkpoint_sha256)
    finding = verify_investigation(investigation, plan_sha256=plan_sha256,
                                   checkpoint_sha256=checkpoint_sha256, investigation_sha256=investigation_sha256)
    if (checkpoint["schema"] != MEASURED_UPDATE or "measurement" not in plan
            or checkpoint["status"] != "revision" or finding["status"] != "revision"
            or finding["outcomes_sha256"] != checkpoint["outcomes_sha256"]
            or finding["review_sha256"] != checkpoint["first_review"]["review_sha256"]
            or finding["measurement"] != plan["measurement"]):
        raise ValueError("Use a verified investigation of this held delivery.")
    _panel(analyst, owner, reviewers)
    opened = _instant(opened_at)
    if opened < _instant(checkpoint["as_of"]):
        raise ValueError("The request cannot predate its delivery.")
    if not isinstance(exports, dict) or not exports or not all(map(_token, exports)):
        raise ValueError("Supply exports with distinct lowercase identifiers.")
    _, roster, _, _, _ = _timed_roster(assignments, plan)
    candidates = {}
    for label, frame in sorted(exports.items()):
        values = _values(frame, plan, roster, "replacement")
        candidates[label] = dict(outcomes_sha256=_digest(sorted(values.items())),
                                 complete=None not in values.values())
    first = checkpoint["first_review"]
    return dict(schema=REQUEST, experiment_id=protocol["experiment_id"], opened_at=_utc(opened),
                analyst=analyst, owner=owner, reviewers=sorted(reviewers), candidates=candidates,
                measurement=dict(plan["measurement"]), window_days=plan["window_days"],
                plan_sha256=plan_sha256, checkpoint_sha256=checkpoint_sha256,
                investigation_sha256=investigation_sha256, review_sha256=first["review_sha256"],
                review_verdict=first["verdict"], review_outcomes_sha256=first["outcomes_sha256"],
                current_outcomes_sha256=checkpoint["outcomes_sha256"], complete_through=checkpoint["complete_through"])


def _time(value, issues):
    try:
        return _instant(value)
    except ValueError:
        issues.add("chronology")
        return None


def _source_issues(request, source, pin, closed, issues):
    required = {"owner", "version", "ticket", "reason", "export", "outcomes_sha256", "issued_at",
                "complete_through", "request_sha256"}
    if (set(source) != required or not _token(source.get("version")) or not _token(source.get("ticket"))
            or not _note(source.get("reason"))):
        issues.add("provenance")
    if source.get("owner") != request["owner"]:
        issues.add("wrong_owner")
    if source.get("request_sha256") != pin:
        issues.add("stale_source")
    label = source.get("export")
    if not _token(label) or label not in request["candidates"]:
        issues.add("unknown_export")
    else:
        candidate = request["candidates"][label]
        if source.get("outcomes_sha256") != candidate["outcomes_sha256"]:
            issues.add("wrong_mapping")
        if candidate["complete"] is not True:
            issues.add("incomplete_export")
    issued = _time(source.get("issued_at"), issues)
    cutoff = _time(source.get("complete_through"), issues)
    if cutoff and cutoff < _instant(request["complete_through"]):
        issues.add("coverage")
    if issued and (issued < _instant(request["opened_at"]) or issued > closed or (cutoff and cutoff > issued)):
        issues.add("chronology")
    return issued


def _review_issues(request, reviews, source_pin, issued, closed, issues):
    required = {"reviewer", "source_sha256", "decision", "reason", "reviewed_at"}
    seen = set()
    for review in reviews:
        person = review.get("reviewer")
        if person not in request["reviewers"]:
            issues.add("unexpected_reviewer")
        elif person in seen:
            issues.add("duplicate_review")
        else:
            seen.add(person)
        if review.get("source_sha256") != source_pin:
            issues.add("stale_review")
        when = _time(review.get("reviewed_at"), issues)
        if when and (when > closed or (issued and when < issued)):
            issues.add("chronology")
        if set(review) != required or not _note(review.get("reason")):
            issues.add("review_record")
        decision = review.get("decision")
        if decision == "object":
            issues.add("objection")
        elif decision == "abstain":
            issues.add("abstention")
        elif decision != "accept":
            issues.add("review_record")
    if seen != set(request["reviewers"]):
        issues.add("panel_incomplete")


def _check_request(request, checkpoint_pin):
    fields = {"schema", "experiment_id", "opened_at", "analyst", "owner", "reviewers", "candidates",
              "measurement", "window_days", "plan_sha256", "checkpoint_sha256", "investigation_sha256",
              "review_sha256", "review_verdict", "review_outcomes_sha256", "current_outcomes_sha256",
              "complete_through"}
    if set(request) != fields or request["schema"] != REQUEST or request["checkpoint_sha256"] != checkpoint_pin:
        raise ValueError("Use a resolution request for the current checkpoint.")
    _panel(request["analyst"], request["owner"], request["reviewers"])
    candidates = request["candidates"]
    if (not isinstance(candidates, dict) or not candidates or not all(map(_token, candidates))
            or not all(isinstance(v, dict) and set(v) == {"outcomes_sha256", "complete"}
                       and is_digest(v["outcomes_sha256"]) and type(v["complete"]) is bool for v in candidates.values())
            or not all(is_digest(request.get(k)) for k in ("plan_sha256", "investigation_sha256", "review_sha256",
                                                          "review_outcomes_sha256", "current_outcomes_sha256"))):
        raise ValueError("Restore the original request.")


def _action(request, selected):
    if selected != request["current_outcomes_sha256"]:
        return "record_delivery"
    if selected != request["review_outcomes_sha256"]:
        return "replace_analysis"
    return "resume_review" if request["review_verdict"] == "valid" else "keep_limitations"


def resolve_revision(request, *, request_sha256, checkpoint_sha256, evidence, evidence_sha256):
    """Resolve the source dispute at one head. Never alter history, recompute an effect or approve rollout."""
    if (not all(map(is_digest, (request_sha256, checkpoint_sha256, evidence_sha256)))
            or not isinstance(request, dict) or _digest(request) != request_sha256
            or not isinstance(evidence, dict) or _digest(evidence) != evidence_sha256
            or evidence.get("request_sha256") != request_sha256):
        raise ValueError("Restore the independently pinned request and evidence for this case.")
    _check_request(request, checkpoint_sha256)
    if (set(evidence) != {"request_sha256", "closed_at", "sources", "reviews"}
            or any(not isinstance(evidence[k], list) or not all(isinstance(r, dict) for r in evidence[k])
                   for k in ("sources", "reviews"))):
        raise ValueError("Supply the complete evidence register with source and review lists.")
    closed = _instant(evidence["closed_at"])
    if closed < _instant(request["opened_at"]):
        raise ValueError("The register closed before the request opened.")
    issues = set()
    sources, reviews = evidence["sources"], evidence["reviews"]
    if len(sources) != 1:
        issues.add("competing_sources" if sources else "no_source")
    else:
        source = sources[0]
        issued = _source_issues(request, source, request_sha256, closed, issues)
        _review_issues(request, reviews, _digest(source), issued, closed, issues)

    decision = Resolution(
        schema=SCHEMA, version=__version__, experiment_id=request["experiment_id"], closed_at=_utc(closed),
        checkpoint_sha256=checkpoint_sha256, request_sha256=request_sha256, evidence_sha256=evidence_sha256,
        review_sha256=request["review_sha256"], review_verdict=request["review_verdict"],
        status="held", action="hold", issues=sorted(issues), selected=None,
        declarations=len(sources), expected_reviews=len(request["reviewers"]), responses=len(reviews))
    if not issues:
        selected = {k: source[k] for k in ("export", "version", "ticket", "outcomes_sha256")}
        selected.update(matches_review=selected["outcomes_sha256"] == request["review_outcomes_sha256"],
                        matches_current=selected["outcomes_sha256"] == request["current_outcomes_sha256"])
        decision.update(status="agreed", selected=selected, action=_action(request, selected["outcomes_sha256"]))
    decision["resolution_sha256"] = _digest(decision)
    return decision


def verify_resolution(resolution, *, checkpoint_sha256, request_sha256, evidence_sha256, resolution_sha256):
    """Verify a saved result against the current register after expiry. This cannot authenticate the actors."""
    pins = dict(checkpoint_sha256=checkpoint_sha256, request_sha256=request_sha256,
                evidence_sha256=evidence_sha256, resolution_sha256=resolution_sha256)
    if (not isinstance(resolution, dict) or resolution.get("schema") != SCHEMA
            or any(not is_digest(pin) or resolution.get(k) != pin for k, pin in pins.items())
            or _digest({k: v for k, v in resolution.items() if k != "resolution_sha256"}) != resolution_sha256):
        raise ValueError("The resolution does not match the retained checkpoint, request, evidence and result pins.")
    return Resolution(deepcopy(dict(resolution)))


class Resolution(dict):
    """Portable result. Keep the underlying declarations and rationale in the controlled register."""

    def _lines(self):
        yield f"{self['experiment_id']} · {self['closed_at']}"
        yield ACTIONS[self["action"]]
        yield (f"Source declarations · {self['declarations']} · Responses · {self['responses']} "
               f"· Expected reviewers · {self['expected_reviews']}")
        if self["selected"]:
            s = self["selected"]
            yield f"Agreed export · {s['export']} · Version · {s['version']} · Ticket · {s['ticket']}"
            yield (f"Original mapping · {'match' if s['matches_review'] else 'different'} · "
                   f"Current mapping · {'match' if s['matches_current'] else 'different'}")
        elif self["declarations"] != 1:
            yield "Panel decisions cannot establish a source. Recheck them after reconciling the declarations."
        for code in self["issues"]:
            yield ISSUES[code]
        yield f"Original verdict · {self['review_verdict']}"
        yield "Applies only to this checkpoint and register. Verify their currency and the actors independently."
        yield "History unchanged. No new test or rollout approval."

    def __str__(self):
        return "\n".join(self._lines())

    def _repr_html_(self):
        color = "#075e55" if self["action"] == "resume_review" else "#993910"
        title, action, *lines = self._lines()
        body = "".join(f'<p style="margin:6px 0">{escape(line)}</p>' for line in lines)
        return (f'<article style="border-left:4px solid {color};background:white;color:#153047;'
                'font:14px/1.5 system-ui;padding:16px;max-width:780px;overflow-wrap:anywhere">'
                f'<h3 style="margin:4px 0">{escape(title)}</h3><strong>{escape(action)}</strong>{body}'
                f'<small>Resolution SHA-256 · <code>{escape(self["resolution_sha256"])}</code></small></article>')
