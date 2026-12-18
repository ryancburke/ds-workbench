"""Reconstruct the answer key from raw synthetic records. No Workbench or submitted code."""
from collections import Counter
import csv
from datetime import datetime, timedelta
from decimal import Decimal
import json
from pathlib import Path
from statistics import mean, variance
from tempfile import TemporaryDirectory

from scipy.stats import t

from .cases import HERE, issue


def check(ok, label):
    if not ok:
        raise ValueError(label)


def rows(path):
    with path.open(encoding="ascii", newline="") as stream:
        return list(csv.reader(stream))[1:]


def commercial(root):
    ledger = dict(rows(root/"D1/allocation.csv"))
    original = rows(root/"D1/close.csv")
    north, south = (rows(root/"D9"/f"{name}.csv") for name in ("north", "south"))
    check(north == original[::-1] and Counter(ledger.values()) == {"A": 1200, "B": 1200}, "Order or allocation")
    for delivery in (original, north, south):
        check(len(delivery) == len(ledger) and {r[0]: r[1] for r in delivery} == ledger, "Mapping")
        check(Counter(tuple(r[1:]) for r in delivery) == Counter(tuple(r[1:]) for r in original), "Totals")
    moves = []
    for before, after in zip(original, south, strict=True):
        check(before[:2] == after[:2] and before[3:] == after[3:], "South sequence or covariates")
        if before[2] != after[2]:
            moves.append((before[1], Decimal(after[2])-Decimal(before[2])))
    check(sorted(moves) == [("B", Decimal("-26.85")), ("B", Decimal("26.85"))], "Offsetting changes")
    a, b = ([Decimal(r[2]) for r in original if r[1] == group] for group in "AB")
    check((sum(a), sum(b)) == (Decimal("16109.34"), Decimal("20112.38")), "Arm sums")
    delta = mean(b)-mean(a)
    x, y = variance(a)/len(a), variance(b)/len(b)
    df = (x+y)**2 / (x*x/(len(a)-1)+y*y/(len(b)-1))
    half = float(t.ppf(.975, float(df))) * float((x+y).sqrt())
    interval = [float(delta)-half, float(delta)+half]
    check(interval[0] > 1.20, "Below hurdle")
    return dict(effect=float(delta), interval=interval, changed_south=len(moves), moved_north=len(north))


def operations(root):
    ledger = rows(root/"D5/allocation.csv")
    packet = rows(root/"D5/dashboard.csv")
    assigned = {key: arm for key, arm, _ in ledger}
    crm = Counter(row[0] for row in packet)
    check(Counter(assigned.values()) == Counter(row[1] for row in packet) == {"A": 450, "B": 450}, "Split")
    check(not (set(crm)-set(assigned)), "Unknown units")
    missing = len(set(assigned)-set(crm))
    repeats = sum(count > 1 for count in crm.values())
    conflicts = len({key for key, arm, _ in packet if arm != assigned[key]})
    check(missing == repeats == conflicts == 2, "CRM defects")
    now = datetime.fromisoformat("2026-10-24T12:00:00+00:00")
    through = now - timedelta(days=3)
    lag = timedelta(hours=48)
    ends = [datetime.fromisoformat(stamp)+timedelta(days=14) for _, _, stamp in ledger]
    ready = sum(end <= through and end+lag <= now for end in ends)
    awaiting = sum(end+lag > now for end in ends)
    check((ready, awaiting) == (700, 100), "Timing")
    return dict(ready=ready, awaiting_lag=awaiting, missing=missing, repeated=repeats, wrong_arm=conflicts,
                required_through=max(ends).isoformat(), earliest=(max(ends)+lag).isoformat())


def reference():
    with TemporaryDirectory() as work:
        root = Path(work)
        for seat in ("D1", "D5", "D9"):
            delivered = issue(root/seat, seat, root/"D1/out")
            for name, digest in delivered.items():
                if name.endswith(".csv"):
                    check(digest in (HERE/"PLAN.md").read_text(), f"Input commitment {name}")
        return dict(commercial=commercial(root), operations=operations(root))


if __name__ == "__main__":
    print(json.dumps(reference(), indent=2))
