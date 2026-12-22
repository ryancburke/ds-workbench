"""Small, independent checks for existing pandas notebooks. No analysis is run."""
from collections.abc import Mapping
from copy import deepcopy
from pathlib import Path

import pandas as pd

from . import inspection
from ._frame_columns import discrepancies, membership, project
from ._review_io import _read_json
from .core.protocol import (AssignmentError, _digest, _log_digest, _mapping, _outcome_value, _text,
                            _value_fingerprints, canonical, is_digest)
from .notebook import _publish
from .notebook_view import Card, delivery_table
from .pandas_checks import checks


def _roster(assignments, unit, treatment, assigned_treatment):
    if isinstance(assignments, pd.Series):
        if assignments.index.nlevels != 1 or assignments.index.name != unit:
            raise AssignmentError("Index the assignment Series by the named unit.", source="assignment_log")
        if assigned_treatment is not None and assignments.name != assigned_treatment:
            raise AssignmentError("Use the specified log column for the Series.", source="assignment_log")
        assignments = assignments.rename(treatment if assigned_treatment is None else assigned_treatment).to_frame()
    frame = project(assignments, unit, treatment, ledger=True, assigned_treatment=assigned_treatment)
    roster = _mapping(frame, unit, treatment, source="assignment_log")
    if len(set(roster.values())) != 2:
        raise AssignmentError("Supply the complete two-arm assignment log.", source="assignment_log")
    return roster


class _Check(Mapping):
    """Access named fields like a dictionary, with an explicit verdict and export."""

    def __init__(self, **fields):
        self._fields = fields

    def __getitem__(self, name):
        return self._fields[name]

    def __iter__(self):
        return iter(self._fields)

    def __len__(self):
        return len(self._fields)

    def __bool__(self):
        raise ValueError("Check .matches explicitly before reusing data.")

    @property
    def matches(self):
        return self["matches"]

    def to_dict(self):
        """Return a detached, JSON-ready copy of the aggregate fields."""
        return deepcopy(self._fields)

    def __str__(self):
        return str(self._card())

    def __repr__(self):
        return str(self)

    def _repr_html_(self):
        return self._card()._repr_html_() + inspection.details(self.explain())


class RosterAudit(_Check):
    """Use audit.matches to branch, audit.table for pandas, audit.to_dict() for aggregate JSON."""

    def __init__(self, *, conflicts_by_arm, rules, **fields):
        super().__init__(**fields)
        self._conflicts_by_arm = conflicts_by_arm
        self.checks = rules

    @property
    def table(self):
        """Assigned-arm counts with repeated-and-wrong overlap, surplus rows and label conflicts."""
        counts = inspection.with_overlap(self.by_arm)
        counts["extra_rows"] = counts.rows - (counts.assigned - counts.missing)
        counts["conflicting_arms"] = self._conflicts_by_arm
        return counts

    @property
    def unexpected_units(self):
        """Distinct IDs outside the independent log, excluded from .table."""
        return self["diagnostics"]["unexpected_units"]

    @property
    def unexpected_conflicts(self):
        """Unexpected IDs that carry more than one arm label."""
        return self["diagnostics"]["conflicting_arms"] - sum(self._conflicts_by_arm)

    def explain(self):
        """Return a pandas table of counts, the overlap correction and the row balance."""
        return inspection.roster(self)

    @property
    def by_arm(self):
        return pd.DataFrame(self["by_arm"]).set_index("arm")

    def raise_for_mismatch(self):
        """Raise AssignmentError if this audit found defects. Use require_roster for live data."""
        if not self.matches:
            raise AssignmentError(self["summary"], **self["diagnostics"])

    def __str__(self):
        return super().__str__() + "\n" + self.table.to_string()

    def _repr_html_(self):
        return super()._repr_html_() + delivery_table(self.table.reset_index().to_dict("records"), timed=False)

    def _card(self):
        title = "Roster matches" if self.matches else "Stop before aggregating"
        return Card("Assignment check", title,
                    f"{self['rows']:,} rows · {self['distinct']:,} distinct IDs · "
                    f"{self['assigned']:,} assigned · {self['affected']:,} affected assignments",
                    self["summary"] + " Unexpected IDs have no assigned arm. Outcomes and timing are unchecked.",
                    "audit.table  # Counts by original arm, including overlap\naudit.explain()  # Row balance and rules\n"
                    "print(audit.checks.code)  # Reuse with an ID column or index\n"
                    "timed = audit.checks.replace(window_days=days, lag_days=lag)  # Add timing",
                    caution=not self.matches)


def audit_roster(data, assignments, *, unit, treatment, assigned_treatment=None):
    """Check one row per assigned ID against an independent two-arm pandas log.

        audit = df.pipe(ds.audit_roster, ledger, unit="id", treatment="arm",
                        assigned_treatment="variant")  # Optional log column alias
        audit.table  # Counts by assigned arm, including overlap and conflicting_arms
        audit.unexpected_units, audit.unexpected_conflicts  # Outside the assigned population
        audit.explain()  # Check the arithmetic or try ds.preview("roster")
        audit.checks(next_df, next_ledger)  # Reuse the column settings on a fresh delivery
        audit.matches, audit.to_dict()  # Explicit verdict and aggregate fields
        audit["diagnostics"]["unexpected_units"]  # Zero on clean files
        audit.raise_for_mismatch()  # Optional stop on this audit

    With a named ID index you can also pass a single assignment Series.
        df.pipe(ds.audit_roster, ledger["variant"], unit="id", treatment="arm")

    The ID can be a column or a named single index in either table. Other columns
    are ignored. Counts of missing IDs, repeated IDs and wrong arms can overlap.
    Affected counts distinct assigned IDs, excluding unexpected IDs. Rows are
    attributed to the assigned arm even if mislabeled. Unusable labels raise
    AssignmentError. Use require_roster to stop an existing chain on any defect.
    """
    roster = _roster(assignments, unit, treatment, assigned_treatment)
    message, diagnostics, rows = discrepancies(data, unit, treatment, roster, totals=True)
    matches = not diagnostics
    if matches:
        diagnostics = dict(source="delivery", missing_units=0, unexpected_units=0, duplicate_units=0,
                           duplicate_rows=0, conflicting_arms=0, wrong_arm=0)
    # Keep the original .by_arm and JSON schemas stable. Only aggregate counts leave this check.
    conflicts = tuple(row.pop("conflicting_arms") for row in rows.values())
    rules = checks(unit=unit, treatment=treatment, assigned_treatment=assigned_treatment)
    return RosterAudit(rules=rules, matches=matches, summary=message, assigned=len(roster), rows=len(data),
                       conflicts_by_arm=conflicts,
                       distinct=len(data) - diagnostics.get("duplicate_rows", 0), diagnostics=diagnostics,
                       affected=sum(row["affected"] for row in rows.values()), by_arm=list(rows.values()))


def require_roster(data, assignments, *, unit, treatment, assigned_treatment=None):
    """Pass the original DataFrame through or raise AssignmentError before aggregation.

        (df.pipe(ds.require_roster, ledger, unit="id", treatment="arm")
           .groupby("arm")["margin"].mean())

    The guard returns the object it receives. Pandas .pipe can pass a shallow
    copy. For object identity, call the function directly on the original.

        checked = ds.require_roster(df, ledger["offer"], unit="id", treatment="arm")
        assert checked is df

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
    if _text(outcome) in (unit, treatment) or not outcome.isprintable():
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


class SnapshotCheck(_Check):
    @property
    def table(self):
        """Comparison results, retaining unknown values when verification could not finish."""
        return self.explain()[["value"]]

    def explain(self):
        """Inspect the roster, keyed value and row order checks, including unknowns."""
        return inspection.snapshot(self)

    @property
    def roster_matches(self):
        """True for completed comparisons. None when verification could not finish."""
        return self["roster_matches"]

    @property
    def status(self):
        return self["status"]

    def _card(self):
        if self.status == "unverified":
            return Card("Snapshot comparison", "Unverified · hold this replacement",
                        self["reason"].replace("_", " ").capitalize(),
                        "Recover the protected record and reconcile the inputs before comparing. "
                        "No conclusion about values or order is available.", caution=True)
        if self["outcomes_changed"]:
            action = "Hold this replacement. The number of differences and their cause are unknown."
        elif self["order_changed"]:
            action = "Check for order-dependent steps before reuse."
        else:
            action = "Check the rest of the workflow separately."
        detail = "Values changed" if self["outcomes_changed"] else "Values match"
        order = "order changed" if self["order_changed"] else "same order"
        return Card("Snapshot comparison", f"{detail} by ID · {order}",
                    f"{self['assigned']:,} assigned IDs and arms match · {self['outcome']} only",
                    action + " No analysis was replayed. Keep the original limitations.",
                    caution=self["order_changed"] or self["outcomes_changed"])


def save_snapshot(data, assignments, *, unit, treatment, outcome, record, assigned_treatment=None):
    """Preserve one existing numeric series by assigned ID and track row order separately.

        df.pipe(ds.save_snapshot, ledger, unit="id", treatment="arm", outcome="margin",
                record="vault/margin.json")
        replacement.pipe(ds.verify_snapshot, ledger, record="vault/margin.json")

    Provide independent pandas assignments as for audit_roster. Name a Series
    for its original log column. Require one finite numeric value per ID.
    Keep the JSON in a separate protected directory. It contains column names,
    count and fingerprints only. Identical reruns are safe. Changed records
    cannot overwrite the original. This records observed inputs without
    establishing provenance or a prespecified design.
    """
    path = _path(record)
    if isinstance(assignments, pd.Series) and assigned_treatment is None:
        assigned_treatment = _text(assignments.name)
    body = _fingerprint(data, assignments, unit=unit, treatment=treatment, outcome=outcome,
                        assigned_treatment=treatment if assigned_treatment is None else assigned_treatment)
    if not path.parent.is_dir():
        raise FileNotFoundError("Create the protected records directory before saving a snapshot.")
    _publish(path, (canonical(dict(body, record_sha256=_digest(body))) + "\n").encode())
    return Card("Pandas snapshot", f"{len(data):,} assignments · {outcome} recorded",
                f"Protect {path.name} separately from replacements. No rows were stored.",
                "This check cannot establish provenance, recover data or register a design.",
                'candidate.pipe(ds.verify_snapshot, ledger, record=record)')


def verify_snapshot(data, assignments, *, record, errors="raise"):
    """Compare one replacement against a protected JSON snapshot without the original frame.

        check = df.pipe(ds.verify_snapshot, ledger, record="vault/margin.json")
        check.matches, check["order_changed"], check["outcomes_changed"]
        check.explain()  # Which checks ran and what remains unknown

    matches means every assigned ID has its original numeric value, even after
    reordering. Numeric spellings such as 1 and 1.0 are equivalent. Dtypes, other
    columns and unrelated indexes are ignored. Missing or invalid records, a
    changed roster or incomplete values raise. Never rebuild a missing record
    from a candidate. Replacing the record itself defeats this check.

    Expected failures raise by default. For handoffs, use
        result = ds.verify_snapshot(df, ledger, record=path, errors="report")
        result.status  # "same", "reordered", "changed" or "unverified"

    On "unverified", matches is False, order and value changes are unknown
    (None) and result["reason"] explains why. Only "same" and "reordered"
    establish an ID-level match. Other exception types still raise. A completed
    comparison confirms result.roster_matches even when keyed values changed.
    A single fingerprint cannot reveal how many individual values changed.
    """
    if errors not in ("raise", "report"):
        raise ValueError('Choose errors="raise" or errors="report".')
    if not isinstance(data, pd.DataFrame) or not isinstance(assignments, (pd.Series, pd.DataFrame)):
        raise TypeError("Pass a pandas DataFrame and an independent assignment DataFrame or Series.")
    try:
        saved = _read_record(_path(record))
    except (OSError, ValueError) as exc:
        if errors == "raise":
            raise
        return _unverified("missing_record" if isinstance(exc, FileNotFoundError) else "invalid_record")
    try:
        current = _fingerprint(data, assignments, **{k: saved[k] for k in _COLUMNS})
        if any(saved[k] != current[k] for k in ("assignments_sha256", "assigned")):
            raise AssignmentError("Assignment log differs from the snapshot. Retrieve the original ledger.",
                                  source="assignment_log")
    except ValueError as exc:
        if errors == "raise":
            raise
        return _unverified("invalid_roster" if isinstance(exc, AssignmentError) else "invalid_values")
    return _comparison(saved, current)


def _comparison(saved, current):
    """Compare only after both fingerprints have passed the same assignment check."""
    changed = current["outcomes_sha256"] != saved["outcomes_sha256"]
    moved = current["order_sha256"] != saved["order_sha256"]
    return SnapshotCheck(status="changed" if changed else "reordered" if moved else "same", reason=None,
                         roster_matches=True, matches=not changed, order_changed=moved, outcomes_changed=changed,
                         assigned=saved["assigned"], outcome=saved["outcome"])


def _unverified(reason):
    return SnapshotCheck(status="unverified", reason=reason, roster_matches=None, matches=False,
                         order_changed=None, outcomes_changed=None, assigned=None, outcome=None)
