"""Repeated delivery checks on a closed roster with one fixed-horizon review.

Every input is supplied explicitly. Keep the current checkpoint hash outside the
data store. A local chain alone cannot detect a restart from an obsolete head.
"""
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from html import escape
import re

import pandas as pd

from . import __version__
from .core.protocol import (AssignmentError, _assignment_error, _digest, _log_digest, _mapping, _outcome_value,
                            _receipt_decimal, _verified_log, check_protocol, is_digest, protocol_digest,
                            register_experiment)
from .experiment import review_registered_experiment
from .report import experiment_html, experiment_text

PLAN = "ds_workbench.follow_up.v1"
UPDATE = "ds_workbench.checkpoint.v1"
_BUCKETS = ("open", "lagging", "missing", "ready")


def _instant(value):
    """Require an explicit offset and reject truncation beyond microsecond precision."""
    if isinstance(value, str) and re.fullmatch(
            r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,6})?"
            r"(?:Z|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9])", value):
        try:
            return datetime.fromisoformat(value).astimezone(timezone.utc)
        except (ValueError, OverflowError):
            pass
    raise ValueError("Use ISO timestamps with seconds and a UTC offset, for example 2026-03-01T12:00:00Z.")


def _utc(value):
    return value.isoformat().replace("+00:00", "Z")


def _days(window_days, lag_days):
    if (type(window_days) is not int or window_days < 1
            or type(lag_days) is not int or lag_days < 0):
        raise ValueError("Supply a positive whole number of window days and nonnegative whole lag days.")
    return f"{window_days} day" + ("s" if window_days != 1 else "")


def _split(assignments, unit, arm):
    if (not isinstance(assignments, pd.DataFrame) or not assignments.columns.is_unique
            or len(assignments.columns) != 3 or set(assignments) != {unit, arm, "assigned_at"}):
        raise AssignmentError("Supply exactly the unit, treatment and assigned_at columns.",
                              source="assignment_log")
    return assignments[[unit, arm]]


def _schedule(assignments, roster, window, lag):
    try:
        starts = {u: _instant(t) for u, t in zip(roster, assignments["assigned_at"])}
        ends = {u: t + timedelta(days=window) for u, t in starts.items()}
        earliest = max(ends.values()) + timedelta(days=lag)
    except (ValueError, OverflowError):
        raise AssignmentError("Check assignment timestamps, offsets and follow-up duration.",
                              source="assignment_log") from None
    return _digest(sorted((u, _utc(t)) for u, t in starts.items())), starts, ends, earliest


def register_follow_up(assignments, *, unit, treatment, window_days, lag_days=0, **design):
    """Freeze assigned_at timestamps and one elapsed-time window before observing outcomes.

    Pass the remaining register_experiment design keywords except outcome_window.
    Independently retain protocol_digest(plan) as both plan pin and initial head.
    """
    window = _days(window_days, lag_days)
    if design.get("outcome") == "assigned_at":
        raise ValueError("Reserve assigned_at for the independent assignment time.")
    log = _split(assignments, unit, treatment)
    protocol = register_experiment(log, unit=unit, treatment=treatment, outcome_window=window, **design)
    roster = _verified_log(log, protocol, protocol_digest(protocol))
    times, _, _, _ = _schedule(assignments, roster, window_days, lag_days)
    return dict(schema=PLAN, protocol=protocol, window_days=window_days, lag_days=lag_days,
                starts_sha256=times)


def _validate(plan, pin):
    if (not is_digest(pin) or not isinstance(plan, dict) or protocol_digest(plan) != pin
            or set(plan) != {"schema", "protocol", "window_days", "lag_days", "starts_sha256"}
            or plan["schema"] != PLAN or not is_digest(plan["starts_sha256"])):
        raise ValueError("Restore the independently pinned follow-up plan.")
    protocol = plan["protocol"]
    check_protocol(protocol, protocol_digest(protocol))
    if (protocol["outcome_window"] != _days(plan["window_days"], plan["lag_days"])
            or "assigned_at" in (protocol["unit"], protocol["treatment"], protocol["outcome"])):
        raise ValueError("Inconsistent follow-up plan.")
    return protocol


def verify_update(checkpoint, *, plan_sha256, head_sha256):
    """Validate the saved record against independently retained plan and checkpoint pins."""
    if (not is_digest(plan_sha256) or not is_digest(head_sha256) or not isinstance(checkpoint, dict)
            or checkpoint.get("schema") != UPDATE or checkpoint.get("plan_sha256") != plan_sha256
            or checkpoint.get("checkpoint_sha256") != head_sha256
            or _digest({k: v for k, v in checkpoint.items() if k != "checkpoint_sha256"}) != head_sha256):
        raise ValueError("The previous checkpoint does not match the retained head and plan. Stop and reconcile.")


def _value(value, binary):
    if isinstance(value, str) and value in ("", "NA", "NaN", "null"):
        return None
    if pd.api.types.is_scalar(value) and pd.isna(value):
        return None
    return _receipt_decimal(_outcome_value(value, binary))


def _digest_through(values, ends, cutoff):
    return _digest(sorted((u, v) for u, v in values.items() if ends[u] <= cutoff))


def _counts(ends, roster, treated, values, now, through):
    by_arm = {arm: dict.fromkeys(_BUCKETS, 0) for arm in ("control", "treated")}
    for u, end in ends.items():
        bucket = ("open" if end > now else "lagging" if end > through else
                  "missing" if values[u] is None else "ready")
        by_arm["treated" if roster[u] == treated else "control"][bucket] += 1
    counts = {k: sum(row[k] for row in by_arm.values()) for k in _BUCKETS}
    return counts, by_arm


def _summary(status, counts, first, changed, matches):
    if status == "pending":
        parts = ["No effect estimated."]
        if counts["open"]:
            parts.append("Wait for the remaining follow-up windows to close.")
        if counts["lagging"]:
            parts.append("Check the source cutoff and allow the registered reporting lag.")
        if counts["missing"]:
            parts.append("Recover missing mature outcomes. Do not substitute zeros.")
        if changed:
            parts.append("Previously mature data changed. Check the source history.")
        return " ".join(parts)
    if status == "reviewed":
        return f"All windows complete. Fixed-horizon review recorded ({first['verdict']}). Keep its limitations."
    if status == "revision":
        why = "Values match again after a revision." if matches else "Outcomes differ from the recorded review."
        return f"{why} Suspend reliance on the result. Reconcile the correction and seek review. No new test."
    return f"Outcomes still match the recorded review ({first['verdict']}). Keep any holds. No new test."


def review_update(frame, *, assignments, plan, plan_sha256, head_sha256, as_of, complete_through,
                  previous=None):
    """Check one full delivery and return an aggregate, JSON-compatible checkpoint.

    Use ISO timestamps with UTC offsets. complete_through is the source's event-time
    completeness guarantee. Supply the previous checkpoint and independently held
    head for every subsequent delivery. Reject invalid inputs without advancing it.
    """
    protocol = _validate(plan, plan_sha256)
    if previous is None:
        if head_sha256 != plan_sha256:
            raise ValueError("Supply the previous checkpoint. Only the initial head equals the plan pin.")
    else:
        verify_update(previous, plan_sha256=plan_sha256, head_sha256=head_sha256)
    now, watermark = _instant(as_of), _instant(complete_through)
    if watermark > now:
        raise ValueError("The source cannot be complete beyond the extract time.")
    if previous and (now < _instant(previous["as_of"]) or watermark < _instant(previous["complete_through"])):
        raise ValueError("Stale delivery or regressed source cutoff. Keep the last verified checkpoint.")

    unit, arm, metric = (protocol[k] for k in ("unit", "treatment", "outcome"))
    log = _split(assignments, unit, arm)
    pin = protocol_digest(protocol)
    roster = _verified_log(log, protocol, pin)
    times, starts, ends, earliest = _schedule(assignments, roster, plan["window_days"], plan["lag_days"])
    if times != plan["starts_sha256"]:
        raise AssignmentError("Assignment times differ from the registered log. Restore the original log.",
                              source="assignment_log")
    if max(starts.values()) > now:
        raise ValueError("A closed roster cannot contain assignments after the extract time.")
    table = _mapping(frame, unit, arm, source="replacement", roster=roster)
    if _log_digest(table) != protocol["assignments_sha256"]:
        raise _assignment_error("replacement", log=roster, table=table)
    if metric not in frame:
        raise ValueError("Missing registered outcome column.")
    values = {u: _value(v, protocol["outcome_type"] == "binary") for u, v in zip(table, frame[metric])}
    order, outcomes = _digest(list(values)), _digest(sorted(values.items()))
    if previous and now == _instant(previous["as_of"]):
        if (watermark == _instant(previous["complete_through"]) and order == previous["order_sha256"]
                and outcomes == previous["outcomes_sha256"]):
            return Checkpoint(deepcopy(dict(previous)))
        raise ValueError("Different delivery at the same time. Resolve the conflict before advancing.")

    try:
        through = min(watermark, now - timedelta(days=plan["lag_days"]))
    except OverflowError:
        raise ValueError("Reporting lag exceeds the supported date range.") from None
    counts, by_arm = _counts(ends, roster, protocol["treated_value"], values, now, through)
    mature = counts["ready"] + counts["missing"]
    before = previous["mature"] if previous else 0
    changed = None
    if before:
        prior = _digest_through(values, ends, _instant(previous["mature_through"]))
        changed = prior != previous["mature_sha256"]
    first = deepcopy(previous["first_review"]) if previous else None
    report = None
    if first:
        matches = outcomes == first["outcomes_sha256"]
        status = "revision" if previous["status"] == "revision" or not matches else "unchanged"
    elif counts["ready"] < len(roster):
        status, matches = "pending", None
    else:
        report = review_registered_experiment(frame[[unit, arm, metric]].reset_index(drop=True),
                                              assignments=log, protocol=protocol,
                                              protocol_sha256=pin, snapshot=_utc(now))
        if "error" in report:
            raise ValueError(report["error"])
        if report["handoff"].get("outcomes_sha256") != outcomes:
            raise ValueError("Cannot reconcile the registered review with this delivery.")
        first = dict(as_of=_utc(now), verdict=report["verdict"], review_sha256=report["review_sha256"],
                     outcomes_sha256=outcomes)
        status, matches = "reviewed", True

    result = Checkpoint(schema=UPDATE, version=__version__, experiment_id=protocol["experiment_id"],
                        plan_sha256=plan_sha256, previous_sha256=head_sha256,
                        as_of=_utc(now), complete_through=_utc(watermark), mature_through=_utc(through),
                        last_window_end=_utc(max(ends.values())), earliest_review_at=_utc(earliest),
                        status=status, counts=counts, by_arm=by_arm, mature=mature, newly_mature=mature - before,
                        prior_mature_changed=changed, order_changed=order != previous["order_sha256"] if previous else None,
                        order_sha256=order, outcomes_sha256=outcomes,
                        mature_sha256=_digest_through(values, ends, through),
                        first_review=first, matches_review=matches,
                        summary=_summary(status, counts, first, changed, matches))
    if report is not None:
        result["review"] = dict(report)
    result["checkpoint_sha256"] = _digest(result)
    return result


class Checkpoint(dict):
    """JSON record with a summary for notebooks and terminals."""

    def _changes(self):
        parts = [f"{self['newly_mature']:,} newly mature"]
        if self["order_changed"] is not None:
            parts.append("Order changed" if self["order_changed"] else "Same order")
        if self["prior_mature_changed"] is not None:
            parts.append("Earlier mature values or missingness changed" if self["prior_mature_changed"]
                         else "Earlier mature values unchanged")
        return " · ".join(parts)

    def __str__(self):
        counts = " · ".join(f"{n:,} {key}" for key, n in self["counts"].items())
        lines = [f"{self['experiment_id']} · {self['as_of']} · {self['status']}", self["summary"],
                 counts, self._changes(), f"Source complete through {self['complete_through']}",
                 f"Earliest review {self['earliest_review_at']} if the source is complete"]
        if "review" in self:
            lines.append(experiment_text(self["review"]))
        return "\n".join(lines)

    def _repr_html_(self):
        c = self["counts"]
        n = sum(c.values())
        title = {"pending": "Waiting for data", "reviewed": "Fixed-horizon review",
                 "unchanged": "Outcomes unchanged", "revision": "Revision on hold"}[self["status"]]
        colors = {"ready": "#087767", "missing": "#b23b32", "lagging": "#bd7200", "open": "#bac9d8"}
        bars = "".join(f'<div style="width:{c[k] / n:.5%};background:{color}"></div>'
                       for k, color in colors.items())
        rows = ""
        for name, row in [*self["by_arm"].items(), ("total", c)]:
            cells = "".join(f'<td style="padding:6px">{row[k]:,}</td>' for k in colors)
            rows += f'<tr><th scope="row" style="text-align:left">{name.title()}</th>{cells}</tr>'
        report = experiment_html(self["review"]) if "review" in self else ""
        return f"""
        <article style="font:14px/1.5 system-ui;color:#153047;background:white;border:1px solid #d5dee6;
          max-width:860px;margin:12px auto;padding:18px;border-radius:12px;overflow-wrap:anywhere">
          <div>{escape(self['experiment_id'])} · {escape(self['as_of'])}</div>
          <h2 style="margin:5px 0">{title}</h2><p>{escape(self['summary'])}</p>
          <strong>{c['ready']:,} of {n:,} ready</strong>
          <div aria-hidden="true" style="display:flex;height:10px;border-radius:5px;overflow:hidden">{bars}</div>
          <div style="overflow:auto"><table style="width:100%;text-align:right;font:inherit;
            font-variant-numeric:tabular-nums;margin:10px 0">
          <thead><tr><th style="text-align:left">Arm</th>
          {''.join(f'<th style="padding:6px">{k.title()}</th>' for k in colors)}</tr></thead>
          <tbody>{rows}</tbody></table></div>
          <div>{self._changes()}</div>
          <p>Source complete through {escape(self['complete_through'])}<br>
          Earliest review {escape(self['earliest_review_at'])} if the source is complete</p>
          <small>Checkpoint SHA-256 · <code>{escape(self['checkpoint_sha256'])}</code></small>
          {report}</article>"""
