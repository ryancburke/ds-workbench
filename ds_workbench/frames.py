"""Small, independent checks for existing pandas notebooks. No analysis is run."""
from pathlib import Path

import pandas as pd

from ._frame_columns import discrepancies, membership, project
from ._review_io import _read_json
from .core.protocol import (AssignmentError, _digest, _log_digest, _mapping, _outcome_value, _text,
                            _value_fingerprints, canonical, is_digest)
from .notebook import _Answer, _publish
from .notebook_view import Card, delivery_table


def _roster(assignments, unit, treatment, assigned_treatment):
    frame = project(assignments, unit, treatment, ledger=True, assigned_treatment=assigned_treatment)
    roster = _mapping(frame, unit, treatment, source="assignment_log")
    if len(set(roster.values())) != 2:
        raise AssignmentError("Supply the complete two-arm assignment log.", source="assignment_log")
    return roster


class RosterAudit(_Answer):
    """Use audit.matches to branch, audit.by_arm for pandas, dict(audit) for aggregate JSON."""

    @property
    def matches(self):
        return self["matches"]

    @property
    def by_arm(self):
        return pd.DataFrame(self["by_arm"]).set_index("arm")

    def __str__(self):
        return super().__str__() + "\n" + self.by_arm.to_string()

    def _repr_html_(self):
        return super()._repr_html_() + delivery_table(self["by_arm"], timed=False)

    def _card(self):
        title = "Roster matches" if self.matches else "Stop before aggregating"
        return Card("Assignment check", title,
                    f"{self['rows']:,} rows · {self['distinct']:,} distinct IDs · "
                    f"{self['assigned']:,} assigned · {self['affected']:,} affected assignments",
                    self["summary"] + " Unexpected IDs have no assigned arm. Outcomes and timing are unchecked.",
                    "audit.by_arm  # Counts by original arm", caution=not self.matches)


def audit_roster(data, assignments, *, unit, treatment, assigned_treatment=None):
    """Check one row per assigned ID against an independent two-arm pandas log.

        audit = df.pipe(ds.audit_roster, ledger, unit="id", treatment="arm",
                        assigned_treatment="variant")  # Optional log column alias
        audit.by_arm  # DataFrame indexed by assigned arm
        audit.matches, audit["diagnostics"]

    The ID can be a column or a named single index in either table. Other columns
    are ignored. Counts of missing IDs, repeated IDs and wrong arms can overlap.
    Affected counts distinct assigned IDs, excluding unexpected IDs. Rows are
    attributed to the assigned arm even if mislabeled. Unusable labels raise
    AssignmentError. Use require_roster to stop an existing chain on any defect.
    """
    roster = _roster(assignments, unit, treatment, assigned_treatment)
    message, diagnostics, rows = discrepancies(data, unit, treatment, roster)
    for row in rows.values():
        row.update(assigned=0, rows=0)
    for arm in roster.values():
        rows[arm]["assigned"] += 1
    if diagnostics:
        for key in project(data, unit, treatment)[unit]:
            if key in roster:
                rows[roster[key]]["rows"] += 1
    else:
        for row in rows.values():
            row["rows"] = row["assigned"]
    return RosterAudit(matches=not diagnostics, summary=message, assigned=len(roster), rows=len(data),
                       distinct=len(data) - diagnostics.get("duplicate_rows", 0), diagnostics=diagnostics,
                       affected=sum(row["affected"] for row in rows.values()), by_arm=list(rows.values()))


def require_roster(data, assignments, *, unit, treatment, assigned_treatment=None):
    """Pass the original DataFrame through or raise AssignmentError before aggregation.

        (df.pipe(ds.require_roster, ledger, unit="id", treatment="arm")
           .groupby("arm")["margin"].mean())

    See audit_roster for an aggregate breakdown, ID index support and the
    optional assigned_treatment log column. No values are selected or repaired.
    """
    roster = _roster(assignments, unit, treatment, assigned_treatment)
    membership(data, unit, treatment, roster)
    return data


_SCHEMA = "ds_workbench.pandas_snapshot.v1"
_COLUMNS = ("unit", "treatment", "assigned_treatment", "outcome")
_DIGESTS = ("assignments_sha256", "outcomes_sha256", "order_sha256")


def _fingerprint(data, assignments, *, unit, treatment, assigned_treatment, outcome):
    if _text(outcome) in (unit, treatment):
        raise ValueError("Choose a separate numeric outcome column.")
    roster = _roster(assignments, unit, treatment, assigned_treatment)
    table = membership(data, unit, treatment, roster)
    if outcome not in data:
        raise ValueError("Supply the recorded outcome column in the DataFrame.")
    values = {k: _outcome_value(v, binary=False) for k, v in zip(table, data[outcome])}
    return dict(schema=_SCHEMA, unit=unit, treatment=treatment, assigned_treatment=assigned_treatment,
                outcome=outcome, assigned=len(roster), assignments_sha256=_log_digest(roster),
                **_value_fingerprints(values))


def _path(record):
    path = Path(record)
    if path.suffix.lower() != ".json" or path.is_symlink() or path.parent.is_symlink():
        raise ValueError("Choose a .json file directly in an independent records directory.")
    return path


def _read_record(path):
    if not path.is_file():
        raise FileNotFoundError("Missing protected snapshot. Recover the original record before comparing.")
    body = _read_json(path)
    checksum = body.pop("record_sha256", None)
    if (set(body) != {"schema", "assigned", *_COLUMNS, *_DIGESTS} or body["schema"] != _SCHEMA
            or type(body["assigned"]) is not int or body["assigned"] < 2
            or any(not isinstance(body[k], str) for k in _COLUMNS)
            or not all(is_digest(body[k]) for k in _DIGESTS) or _digest(body) != checksum):
        raise ValueError("Invalid snapshot. Recover the independent original before comparing.")
    return body


class SnapshotCheck(_Answer):
    @property
    def matches(self):
        return self["matches"]

    def _card(self):
        if self["outcomes_changed"]:
            action = "Hold this replacement. The number of differences and their cause are unknown."
        elif self["order_changed"]:
            action = "Check for order-dependent steps before reuse."
        else:
            action = "Check the rest of the workflow separately."
        detail = "Values changed" if self["outcomes_changed"] else "Values match"
        order = "order changed" if self["order_changed"] else "same order"
        return Card("Snapshot comparison", f"{detail} by ID · {order}",
                    f"{self['assigned']:,} assignments · {self['outcome']} only",
                    action + " No analysis was replayed. Keep the original limitations.",
                    caution=self["order_changed"] or self["outcomes_changed"])


def save_snapshot(data, assignments, *, unit, treatment, outcome, record, assigned_treatment=None):
    """Preserve one existing numeric series by assigned ID and track row order separately.

        df.pipe(ds.save_snapshot, ledger, unit="id", treatment="arm", outcome="margin",
                record="vault/margin.json")
        replacement.pipe(ds.verify_snapshot, ledger, record="vault/margin.json")

    Provide independent pandas assignments as for audit_roster. Require one
    finite numeric value per assigned ID. Keep the JSON in a separate protected
    directory. It contains column names, count and fingerprints only. Identical
    reruns are safe. Changed records cannot overwrite the original. This records
    observed inputs, without establishing provenance or a prespecified design.
    """
    path = _path(record)
    body = _fingerprint(data, assignments, unit=unit, treatment=treatment, outcome=outcome,
                        assigned_treatment=treatment if assigned_treatment is None else assigned_treatment)
    if not path.parent.is_dir():
        raise FileNotFoundError("Create the protected records directory before saving a snapshot.")
    _publish(path, (canonical(dict(body, record_sha256=_digest(body))) + "\n").encode())
    return Card("Pandas snapshot", f"{len(data):,} assignments · {outcome} recorded",
                f"Protect {path.name} separately from replacements. No rows were stored.",
                "This check cannot establish provenance, recover data or register a design.",
                'candidate.pipe(ds.verify_snapshot, ledger, record=record)')


def verify_snapshot(data, assignments, *, record):
    """Compare one replacement against a protected JSON snapshot without the original frame.

        check = df.pipe(ds.verify_snapshot, ledger, record="vault/margin.json")
        check.matches, check["order_changed"], check["outcomes_changed"]

    matches means every assigned ID has its original numeric value, even after
    reordering. Numeric spellings such as 1 and 1.0 are equivalent. Dtypes, other
    columns and unrelated indexes are ignored. Missing or invalid records, a
    changed roster or incomplete values raise. Never rebuild a missing record
    from a candidate. Replacing the record itself defeats this check.
    """
    saved = _read_record(_path(record))
    current = _fingerprint(data, assignments, **{k: saved[k] for k in _COLUMNS})
    if any(saved[k] != current[k] for k in ("assignments_sha256", "assigned")):
        raise AssignmentError("Assignment log differs from the snapshot. Retrieve the original ledger.",
                              source="assignment_log")
    changed = current["outcomes_sha256"] != saved["outcomes_sha256"]
    moved = current["order_sha256"] != saved["order_sha256"]
    return SnapshotCheck(matches=not changed, order_changed=moved, outcomes_changed=changed,
                         assigned=saved["assigned"], outcome=saved["outcome"])
