"""Read-only, aggregate investigation of a recorded post-review delivery."""
from copy import deepcopy
from html import escape

from . import __version__
from .core.protocol import _digest, is_digest
from .follow_up import (MEASURED_UPDATE, _amount, _timed_roster, _validate, _values,
                        verify_update)

SCHEMA = "ds_workbench.investigation.v1"


def _movement(before, after, roster, treated, places):
    rows = {arm: dict(increased=0, decreased=0, gain_minor=0, loss_minor=0, net_minor=0)
            for arm in ("control", "treated")}
    for key, value in after.items():
        delta = _amount(value, places) - _amount(before[key], places)
        row = rows["treated" if roster[key] == treated else "control"]
        if delta > 0:
            row["increased"] += 1
            row["gain_minor"] += delta
        elif delta < 0:
            row["decreased"] += 1
            row["loss_minor"] -= delta
        row["net_minor"] += delta
    return rows


def _compare(reference, supplied, verified, current, roster, protocol, places):
    digest = reference["outcomes_sha256"]
    candidate = "absent" if supplied is None else "match" if supplied == digest else "mismatch"
    before = verified.get(digest)
    movements = None
    if None in current.values() or (before is not None and None in before.values()):
        extent = "incomplete"
    elif before is None:
        extent = "unknown"
    else:
        extent = "unchanged" if before is current else "measured"
        movements = _movement(before, current, roster, protocol["treated_value"], places)
    return dict(as_of=reference["as_of"], outcomes_sha256=digest, candidate=candidate,
                candidate_outcomes_sha256=supplied, extent=extent, by_arm=movements)


def investigate_revision(frame, *, assignments, plan, plan_sha256, checkpoint, checkpoint_sha256,
                         review_export=None, previous_export=None):
    """Measure changes without consuming a delivery or running a treatment test.

    Supply the recorded current export, the original timed log and independent pins.
    Optional comparison exports are authenticated by account, independent of order.
    Counts and positive gain/loss magnitudes are aggregate. Amounts are integers in
    the smallest declared unit. Unknown movement has by_arm=None, never all zeros.
    """
    protocol = _validate(plan, plan_sha256)
    verify_update(checkpoint, plan_sha256=plan_sha256, head_sha256=checkpoint_sha256)
    if "measurement" not in plan or checkpoint["schema"] != MEASURED_UPDATE:
        raise ValueError("No registered measurement. Keep this history and use the original receipt checks.")
    if checkpoint.get("status") not in ("unchanged", "revision") or not checkpoint.get("previous_delivery"):
        raise ValueError("Investigate a delivery after the first complete review.")
    if checkpoint.get("measurement") != plan["measurement"]:
        raise ValueError("Measurement differs from the registered plan.")
    _, roster, _, _, _ = _timed_roster(assignments, plan)
    current = _values(frame, plan, roster, "replacement")
    current_hash = _digest(sorted(current.items()))
    if current_hash != checkpoint["outcomes_sha256"] or _digest(list(current)) != checkpoint["order_sha256"]:
        raise ValueError("Current export differs from the recorded delivery. Check its values and row order.")
    verified = {current_hash: current}

    def candidate(frame, reference, source):
        if frame is None:
            return None
        values = _values(frame, plan, roster, source)
        digest = _digest(sorted(values.items()))
        if digest == reference["outcomes_sha256"]:
            verified.setdefault(digest, values)
        return digest

    first, prior = checkpoint["first_review"], checkpoint["previous_delivery"]
    # A verified recovery can serve both references if the mappings coincide.
    # A rejected recovery never supplies values for either comparison.
    original = candidate(review_export, first, "review_export")
    preceding = candidate(previous_export, prior, "previous_export")
    shared = (verified, current, roster, protocol, plan["measurement"]["decimal_places"])
    result = Investigation(
        schema=SCHEMA, version=__version__, experiment_id=protocol["experiment_id"],
        outcome=protocol["outcome"], outcome_type=protocol["outcome_type"], window_days=plan["window_days"],
        measurement=dict(plan["measurement"]), plan_sha256=plan_sha256,
        checkpoint_sha256=checkpoint_sha256, previous_sha256=checkpoint["previous_sha256"],
        review_sha256=first["review_sha256"], review_verdict=first["verdict"],
        as_of=checkpoint["as_of"], outcomes_sha256=current_hash, status=checkpoint["status"],
        matches_review=checkpoint["matches_review"], totals_match=checkpoint["totals_match"],
        vs_review=_compare(first, original, *shared), vs_previous=_compare(prior, preceding, *shared))
    result["investigation_sha256"] = _digest(result)
    return result


def verify_investigation(investigation, *, plan_sha256, checkpoint_sha256, investigation_sha256):
    """Check a saved aggregate against independent pins without any CSV. No replay or decision."""
    if (not all(is_digest(x) for x in (plan_sha256, checkpoint_sha256, investigation_sha256))
            or not isinstance(investigation, dict) or investigation.get("schema") != SCHEMA
            or investigation.get("plan_sha256") != plan_sha256
            or investigation.get("checkpoint_sha256") != checkpoint_sha256
            or investigation.get("investigation_sha256") != investigation_sha256
            or _digest({k: v for k, v in investigation.items() if k != "investigation_sha256"})
            != investigation_sha256):
        raise ValueError("Investigation does not match the retained plan, checkpoint and evidence pins.")
    return Investigation(deepcopy(dict(investigation)))


def _format(amount, places):
    if not places:
        return f"{amount:,}"
    whole, fraction = divmod(abs(amount), 10**places)
    return f"{'-' if amount < 0 else ''}{whole:,}.{fraction:0{places}d}"


class Investigation(dict):
    """A portable record with a notebook summary. No individual identifiers."""

    @property
    def attention(self):
        return (self["status"] != "unchanged" or self["review_verdict"] != "valid"
                or any(self[k]["candidate"] == "mismatch" for k in ("vs_review", "vs_previous")))

    def _lines(self):
        m = self["measurement"]
        yield f"{self['experiment_id']} · {self['as_of']} · {self['window_days']} days"
        yield f"{self['outcome']} in {m['unit']} · {m['decimal_places']} decimal places"
        if self["status"] == "revision":
            yield "Revision on hold. Suspend reliance and reconcile with the source owner."
            if self["matches_review"]:
                yield "The reviewed values returned. Earlier revisions still require independent clearance."
        else:
            yield "Outcomes unchanged. Keep all limitations of the original review."
        yield f"Original verdict · {self['review_verdict']}"
        if self["totals_match"] is None:
            yield "Arm totals unavailable due to missing outcomes."
        elif self["totals_match"]:
            yield "Both arm totals match the review."
        else:
            yield "Arm totals differ from the review."
        for key, label in (("vs_review", "First review"), ("vs_previous", "Previous delivery")):
            item = self[key]
            yield f"{label} · {item['as_of']}"
            if item["candidate"] == "mismatch":
                yield "Rejected proposed export. Values differ from this reference. Request the correct version."
            elif item["candidate"] == "match":
                yield "Proposed export matches this reference by account."
            if item["by_arm"] is None:
                cause = ("Resolve missing outcomes." if item["extent"] == "incomplete"
                         else "Retrieve and verify the reference export.")
                yield "Extent unknown. " + cause
                continue
            for arm in ("control", "treated"):
                row = item["by_arm"][arm]
                gain, loss, net = (_format(row[k + "_minor"], m["decimal_places"]) for k in ("gain", "loss", "net"))
                yield (f"{arm.title()} · {row['increased']:,} up by {gain} · "
                       f"{row['decreased']:,} down by {loss} · net {net} {m['unit']}")
        yield "No new test. These comparisons cannot establish cause, provenance or approval."

    def __str__(self):
        return "\n".join(self._lines())

    def _repr_html_(self):
        color = "#993910" if self.attention else "#075e55"
        body = []
        for i, line in enumerate(self._lines()):
            tag = "h3" if i == 0 or line.startswith(("First review ·", "Previous delivery ·")) else "p"
            body.append(f'<{tag} style="margin:6px 0">{escape(line)}</{tag}>')
        digest = escape(self["investigation_sha256"])
        return (f'<article style="border-left:4px solid {color};background:white;color:#153047;'
                'font:14px/1.5 system-ui;padding:16px;max-width:780px;overflow-wrap:anywhere">'
                + "".join(body) + f'<small>Investigation SHA-256 · <code>{digest}</code></small></article>')
