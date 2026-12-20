"""Team Python shortcuts for two-arm experiments. Call start() for the entry points.

Use audit for dashboard deliveries. For a fixed continuous money metric, plan before
opening outcomes, review once at close, then verify or compare_pair after expiry.
All file inputs are local CSV or JSON paths. Returns plain dictionaries.
"""
import csv
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from hashlib import sha256
import json
from math import isfinite, sqrt
from pathlib import Path
import re
from statistics import mean, variance

import pandas as pd
from scipy.stats import binomtest, t

__all__ = ["start", "plan", "review", "verify", "compare_pair", "audit", "save"]


def start():
    """Print the available team functions."""
    from inspect import signature
    for name in __all__[1:]:
        fn = globals()[name]
        print(name + str(signature(fn)), fn.__doc__, sep="\n    ")


def _require(test, message):
    if not test:
        raise ValueError(message)


def _encode(obj):
    return json.dumps(obj, sort_keys=True, allow_nan=False, separators=(",", ":")).encode("ascii")


def _digest(obj):
    return sha256(_encode(obj)).hexdigest()


def save(obj, path):
    """Write a JSON result. Identical repeats are safe. Keep shared files outside protected records."""
    path = Path(path)
    blob = _encode(obj) + b"\n"
    if path.is_symlink() or path.exists():
        _require(not path.is_symlink() and path.is_file() and path.read_bytes() == blob, "Refusing overwrite")
    else:
        with path.open("xb") as stream:
            stream.write(blob)


def _load(path):
    def unique(items):
        _require(len(dict(items)) == len(items), "Repeated JSON key")
        return dict(items)
    return json.loads(Path(path).read_bytes(), object_pairs_hook=unique)


def _table(path, unit, arm, *, ledger=False, timed=False):
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        names = next(reader, [])
        _require(len(set(names)) == len(names) and all(n.strip() for n in names), "Invalid header")
        _require(unit != arm and {unit, arm} <= set(names), "Supply the ID and arm names")
        rows = list(reader)
        _require(all(len(r) == len(names) and all("\x00" not in c for c in r) for r in rows), "Bad row")
    df = pd.DataFrame(rows, columns=names, dtype=str)
    for k in (unit, arm):
        _require(all(x and x == x.strip() for x in df[k]), "Missing or padded ID or arm")
    if ledger:
        wanted = {unit, arm} | ({"assigned_at"} if timed else set())
        _require(set(names) == wanted and df[unit].is_unique and df[arm].nunique() == 2, "Invalid ledger")
    return df.set_index(unit)


def _time(stamp):
    dt = datetime.fromisoformat(stamp)
    _require(dt.tzinfo is not None, "UTC offset required")
    return dt.astimezone(timezone.utc)


def audit(ledger, data, *, unit, arm, window_days, lag_days, as_of, complete_through):
    """Check assignments and timing by assigned arm. Ledger also needs assigned_at. Use ISO times with offsets."""
    now, water = _time(as_of), _time(complete_through)
    _require(water <= now and type(window_days) is type(lag_days) is int and window_days > 0 and lag_days >= 0,
             "Check timing inputs")
    log = _table(ledger, unit, arm, ledger=True, timed=True)
    source = _table(data, unit, arm)
    assigned = log.assigned_at.map(_time)
    _require(assigned.max() <= now, "Future assignment")
    end = assigned + timedelta(days=window_days)
    lag = timedelta(days=lag_days)
    closed, known, old = end <= now, end <= water, end <= now - lag
    checks = pd.DataFrame(dict(covered=known & old, open=~closed, source_only=closed & ~known & old,
                               lag_only=closed & known & ~old, both=closed & ~known & ~old))
    counts = source.groupby(level=0).size().reindex(log.index, fill_value=0)
    prescribed = log[arm].reindex(source.index)
    wrong = source.index[prescribed.notna() & (prescribed != source[arm])]
    checks["missing"] = counts == 0
    checks["repeated"] = counts > 1
    checks["wrong_arm"] = log.index.isin(wrong)
    checks["affected"] = checks[["missing", "repeated", "wrong_arm"]].any(axis=1)
    return dict(by_arm=checks.groupby(log[arm]).sum().to_dict("index"),
                unexpected=len(source.index.difference(log.index)), extra_rows=int(source.index.duplicated().sum()),
                required_through=end.max().isoformat(), earliest=(end.max()+lag).isoformat(),
                as_of=as_of, complete_through=complete_through, window_days=window_days, lag_days=lag_days)


def _assignments(arms):
    return _digest(sorted(arms.items()))


def plan(ledger, *, records, unit, arm, treated, metric, expected_n, share, window_days, minimum=None):
    """Record the fixed design in a new protected directory. Use a continuous USD metric, dollars and text labels."""
    labels = _table(ledger, unit, arm, ledger=True)[arm]
    _require(len(labels) == expected_n and 0 < share < 1 and treated in set(labels)
             and labels.value_counts().min() >= 3, "Check population and arms")
    _require(metric and metric not in {unit, arm} and type(window_days) is int and window_days > 0, "Check design")
    _require(minimum is None or (isfinite(minimum) and minimum > 0), "Check threshold")
    design = dict(unit=unit, arm=arm, treated=treated, metric=metric, n=expected_n, share=share, minimum=minimum,
                  window_days=window_days, assignments=_assignments(labels))
    root = Path(records)
    root.mkdir(exist_ok=True, parents=True)
    save(design, root/"plan.json")
    return design


def _design(ledger, records):
    d = _load(Path(records)/"plan.json")
    labels = _table(ledger, d["unit"], d["arm"], ledger=True)[d["arm"]]
    _require(_assignments(labels) == d["assignments"], "Different ledger")
    return d, labels


def _cents(amount):
    _require(re.fullmatch(r"[+-]?[0-9]{1,14}(\.[0-9]{1,2})?", amount), "Expect USD to the cent")
    return int(Decimal(amount)*100)


def _values(data, d, labels):
    df = _table(data, d["unit"], d["arm"])
    _require(df.index.is_unique and _assignments(df[d["arm"]]) == _assignments(labels), "Roster mismatch")
    return {k: _cents(v) for k, v in df[d["metric"]].items()}


def _moments(cents):
    values = [x/100 for x in cents]
    return dict(n=len(values), mean=mean(values), variance=variance(values))


def _welch(summary):
    a, b = summary["control"], summary["treated"]
    x, y = a["variance"]/a["n"], b["variance"]/b["n"]
    _require(x+y > 0, "No variance")
    df = (x+y)**2 / (x*x/(a["n"]-1) + y*y/(b["n"]-1))
    delta, half = b["mean"]-a["mean"], float(t.ppf(.975, df))*sqrt(x+y)
    return dict(effect=delta, ci_low=delta-half, ci_high=delta+half, df=df)


def review(ledger, data, *, records, output):
    """Check roster and compute Welch. Write one JSON with arm moments and a keyed check. Pin it in records."""
    root = Path(records)
    _require(not Path(output).resolve().is_relative_to(root.resolve()), "Separate output and records")
    d, labels = _design(ledger, root)
    values = _values(data, d, labels)
    treated = labels == d["treated"]
    _require(binomtest(int(treated.sum()), len(labels), d["share"]).pvalue >= .001, "Allocation imbalance")
    summary = {k: _moments(values[i] for i in labels.index[mask])
               for k, mask in (("treated", treated), ("control", ~treated))}
    result = dict(design=d, arms=summary, estimate=_welch(summary), keyed=_digest(sorted(values.items())),
                  ordered=_digest(list(values)), limits="Fixed independent arms. Verify follow-up and source.")
    save(_digest(result), root/"pin.json")
    save(result, output)
    return result


def verify(ledger, report, *, records):
    """Use the independently retained records and ledger. Recompute the Welch interval without source rows."""
    d, _ = _design(ledger, records)
    saved = _load(report)
    _require(_digest(saved) == _load(Path(records)/"pin.json") and saved["design"] == d, "Unverified report")
    _require(_welch(saved["arms"]) == saved["estimate"], "Arithmetic differs")
    return saved


def compare_pair(ledger, report, first, second, *, records):
    """Verify the report. Check two files by ID and order separately, including counts by assigned arm."""
    saved = verify(ledger, report, records=records)
    d, labels = _design(ledger, records)
    _require(saved["design"] == d, "Plan changed")
    left, right = (_values(f, d, labels) for f in (first, second))
    def compare(values):
        return dict(outcomes_match=_digest(sorted(values.items())) == saved["keyed"],
                    order_matches=_digest(list(values)) == saved["ordered"])
    counts = {arm: sum(left[k] != right[k] for k in labels.index[labels == arm]) for arm in sorted(set(labels))}
    return dict(first=compare(left), second=compare(right), between_by_arm=counts, between=sum(counts.values()))
