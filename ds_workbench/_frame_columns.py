"""Select assignment fields positionally. Never let a pandas index silently realign rows."""
from datetime import datetime

import pandas as pd

from .core.protocol import AssignmentError, _assignment_error, _label, _mapping


def project(frame, unit, treatment, *, ledger=False, assigned_treatment=None, timed=False):
    """Copy only the ID, assignment and optional timestamp. Additional columns stay out of checks."""
    source = "assignment_log" if ledger else "delivery"
    arm = assigned_treatment if ledger and assigned_treatment is not None else treatment
    names = [unit, arm] + (["assigned_at"] if timed else [])
    if not isinstance(frame, pd.DataFrame):
        raise TypeError("Pass pandas DataFrames for the data and the independent assignment log.")
    if (any(not isinstance(k, str) or not k.strip() or k.strip() != k or not k.isprintable() for k in [*names, treatment])
            or len(set(names)) != len(names) or unit == treatment or (timed and treatment == "assigned_at")):
        raise ValueError("Choose distinct, nonempty ID, treatment and time column names.")
    if not frame.columns.is_unique or frame.columns.nlevels != 1:
        raise AssignmentError("Use unique, single-level columns. Check the join suffixes.", source=source)
    keys = [unit, treatment] + (["assigned_at"] if timed else [])
    named = any(isinstance(n, str) and n == unit for n in frame.index.names)
    indexed = frame.index.nlevels == 1 and named
    if named and unit in frame:
        raise AssignmentError("ID appears as both index and column. Choose one explicitly.", source=source)
    if not set(names[1:]) <= set(frame) or (not indexed and unit not in frame):
        raise AssignmentError("Supply the ID column or a named ID index, the assignment column"
                              + (" and assigned_at" if timed else "") + ". Check the join suffixes.",
                              source=source)
    arrays = [frame.index.array if indexed else frame[unit].array, frame[arm].array]
    if timed:
        arrays.append([timestamp(x) for x in frame["assigned_at"].array])
    return pd.DataFrame(dict(zip(keys, arrays)))


def timestamp(value):
    """Map aware timestamps to the existing ISO representation without discarding nanoseconds."""
    if isinstance(value, datetime):
        if pd.isna(value) or value.utcoffset() is None or getattr(value, "nanosecond", 0):
            raise ValueError("Supply timezone-aware timestamps at microsecond precision or coarser.")
        return value.isoformat()
    return value


def membership(data, unit, treatment, roster):
    """Validate labels once, retaining diagnostics only where discrepancies are measurable."""
    return _check(project(data, unit, treatment), unit, treatment, roster)


def _check(frame, unit, treatment, roster):
    table = _mapping(frame, unit, treatment, source="delivery", roster=roster)
    if table != roster or any(type(table[k]) is not type(v) for k, v in roster.items()):
        raise _assignment_error("delivery", log=roster, table=table)
    return table


def discrepancies(data, unit, treatment, roster, *, totals=False):
    """Count even a conflicting duplicate against its original assignment, once."""
    delivered = project(data, unit, treatment)
    try:
        _check(delivered, unit, treatment, roster)
    except AssignmentError as exc:
        if "missing_units" not in exc.diagnostics:
            raise
        message, diagnostics = str(exc), exc.diagnostics
    else:
        message, diagnostics = "Membership and treatment labels match the supplied ledger.", {}
    rows = {arm: dict(arm=arm, missing=0, repeated=0, wrong_arm=0, affected=0)
            for arm in sorted(set(roster.values()))}
    if totals:
        for row in rows.values():
            row.update(assigned=0, rows=0, conflicting_arms=0)
        for arm in roster.values():
            rows[arm]["assigned"] += 1
        if not diagnostics:
            for row in rows.values():
                row["rows"] = row["assigned"]
    if diagnostics:
        seen, repeated, wrong, conflicts = {}, set(), set(), set()
        for key, label in delivered.itertuples(index=False, name=None):
            key, label = _label(key, unit=True), _label(label)
            if totals and key in roster:
                rows[roster[key]]["rows"] += 1
            if key in seen:
                repeated.add(key)
                if totals and seen[key] != label:
                    conflicts.add(key)
            else:
                seen[key] = label
            if key in roster and (roster[key] != label or type(roster[key]) is not type(label)):
                wrong.add(key)
        for key, arm in roster.items():
            row = rows[arm]
            if totals:
                row["conflicting_arms"] += key in conflicts
            row["missing"] += key not in seen
            row["repeated"] += key in repeated
            row["wrong_arm"] += key in wrong
            row["affected"] += key not in seen or key in repeated or key in wrong
    return message, diagnostics, rows
