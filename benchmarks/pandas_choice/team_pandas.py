"""Independent pandas helpers for two text-labeled arms and string IDs.

    df.pipe(team.audit, log, key="id", arm="arm", assigned="variant")
    df.pipe(team.guard, log, key="id", arm="arm", assigned="variant").groupby("arm")
    team.delivery(df, log, key="id", arm="arm", days=7, delay=1, now=now, through=cutoff)
    team.save(df, log, "vault/input.json", key="id", arm="arm", value="cents")
    team.compare(replacement, log, "vault/input.json")

Pass a named key index or column. Extra fields are ignored. No automatic repairs.
"""
from decimal import Decimal
from hashlib import sha256
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

import pandas as pd

__all__ = ["audit", "guard", "delivery", "save", "compare"]


def _fields(frame, key, arm):
    if not frame.columns.is_unique or key == arm:
        raise ValueError("Check column names.")
    if frame.index.name == key:
        if key in frame:
            raise ValueError("Ambiguous ID.")
        frame = frame.reset_index()
    labels = frame[[key, arm]].copy()
    for col in labels:
        if not all(isinstance(v, str) and v and v == v.strip() for v in labels[col]):
            raise ValueError("Expected complete text labels.")
    return labels.set_index(key)[arm].astype("string")


def _counts(df, log, key, arm, assigned):
    original = _fields(log, key, assigned or arm).rename("assigned")
    if original.index.has_duplicates or original.nunique() != 2:
        raise ValueError("Invalid two-arm ledger.")
    got = _fields(df, key, arm).rename("delivered")
    merged = got.to_frame().join(original, validate="m:1")
    wrong = merged.delivered.ne(merged.assigned).groupby(level=0).any()
    n = got.groupby(level=0).size()
    counts = n.reindex(original.index, fill_value=0)
    detail = original.to_frame().assign(rows=counts, missing=counts.eq(0), repeated=counts.gt(1),
                                        wrong_arm=wrong.reindex(original.index, fill_value=False))
    detail["affected"] = detail[["missing", "repeated", "wrong_arm"]].any(axis=1)
    detail["units"] = 1
    summary = detail.groupby("assigned").sum()
    unexpected = len(n.index.difference(original.index))
    return dict(ok=not unexpected and not bool(detail.affected.any()), by_arm=summary,
                unexpected=unexpected, distinct=len(n), extra_rows=len(got)-len(n),
                repeated=int(n.gt(1).sum()), conflicts=int(got.groupby(level=0).nunique().gt(1).sum()))


def audit(df, log, *, key, arm, assigned=None):
    """Return a dict of ok, by_arm (DataFrame), distinct, repeated, conflicts, extra_rows, unexpected.

    assigned names the arm column in the log if different. All rows count toward
    the original arm of the ID. Affected counts the union of defects by assigned ID.
    """
    return _counts(df, log, key, arm, assigned)


def guard(df, log, *, key, arm, assigned=None):
    """Pass the original frame through, raising ValueError if audit finds any discrepancy."""
    if not audit(df, log, key=key, arm=arm, assigned=assigned)["ok"]:
        raise ValueError("Do not aggregate. Inspect team.audit for mismatches.")
    return df


def delivery(df, log, *, key, arm, days, delay, now, through, assigned=None):
    """Return audit plus per-arm timing, required_through, earliest and ready.

    days and delay are whole elapsed days. Require aware now and source through
    cutoffs and log.assigned_at. Open, both, lag_only, source_only and covered
    groups are exclusive. earliest assumes a reconciled file and source coverage.
    """
    result = audit(df, log, key=key, arm=arm, assigned=assigned)
    starts = pd.DatetimeIndex(log["assigned_at"])
    now, through = pd.Timestamp(now), pd.Timestamp(through)
    if (starts.hasnans or starts.tz is None or pd.isna(through) or pd.isna(now)
            or through.tz is None or now.tz is None or through > now or starts.max() > now
            or type(days) is not int or days < 1 or type(delay) is not int or delay < 0):
        raise ValueError("Check timestamps and durations.")
    ends = starts + pd.Timedelta(days=days)
    release = ends + pd.Timedelta(days=delay)
    opened, lag, source = ends > now, release > now, ends > through
    counts = pd.DataFrame(dict(assigned=log[assigned or arm].astype("string").array,
                               open=opened, both=~opened & lag & source,
                               source_only=~opened & ~lag & source, lag_only=~opened & lag & ~source,
                               covered=~opened & ~lag & ~source)).groupby("assigned").sum()
    return dict(**{**result, "by_arm": result["by_arm"].join(counts)}, earliest=release.max(),
                required_through=ends.max(), ready=result["ok"] and release.max() <= now and ends.max() <= through)


def _digest(obj):
    return sha256(json.dumps(obj, sort_keys=True, allow_nan=False).encode()).hexdigest()


def _decimal(value):
    v = Decimal(str(value))
    if not v.is_finite():
        raise ValueError("Nonfinite value.")
    raw = format(v, "f")
    return "0" if not v else raw.rstrip("0").rstrip(".") if "." in raw else raw


def _state(df, log, key, arm, assigned, value):
    guard(df, log, key=key, arm=arm, assigned=assigned)
    labels = _fields(df, key, arm)
    values = [_decimal(v) for v in df[value]]
    return dict(columns=dict(key=key, arm=arm, assigned=assigned, value=value),
                roster=_digest(sorted(labels.items())), order=_digest(list(labels.index)),
                keyed=_digest(sorted(zip(labels.index, values))))


def save(df, log, path, *, key, arm, value, assigned=None):
    """Record aggregate fingerprints for one numeric column and ID order. Keep path independently.

    Same inputs are safe to rerun. Refuse to replace an existing different file.
    """
    state = _state(df, log, key, arm, assigned, value)
    content = json.dumps(dict(state=state, checksum=_digest(state)), sort_keys=True).encode()
    file = Path(path)
    with NamedTemporaryFile(dir=file.parent, delete=False) as tmp:
        try:
            tmp.write(content)
            tmp.flush()
            os.fsync(tmp.fileno())
            try:
                os.link(tmp.name, file)
            except FileExistsError:
                if file.is_symlink() or not file.is_file() or file.read_bytes() != content:
                    raise
        finally:
            Path(tmp.name).unlink(missing_ok=True)


def compare(df, log, path):
    """Return dict with matches (keyed numeric values) and reordered. Requires the original deposit.

    Missing, altered or inconsistent evidence raises. Neither operation attests to
    provenance or the analysis. Protect the file separately from candidates.
    """
    path = Path(path)
    if path.is_symlink() or not path.is_file():
        raise FileNotFoundError("Recover the original deposit.")
    record = json.loads(path.read_bytes())
    original = record["state"]
    if _digest(original) != record["checksum"]:
        raise ValueError("Check the record.")
    current = _state(df, log, **original["columns"])
    if current["roster"] != original["roster"]:
        raise ValueError("Assignment history changed.")
    return dict(matches=current["keyed"] == original["keyed"], reordered=current["order"] != original["order"])
