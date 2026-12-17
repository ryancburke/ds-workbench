"""Join frozen R answers to sealed candidate reports. No product imports."""
import argparse
import csv
from hashlib import sha256
import json
import math
from pathlib import Path

TOLERANCE = 1e-10
NUMBERS = {"effect": "effect", "se": "se", "low": "ci_low", "high": "ci_high", "p": "p_value"}
COUNTS = {"missing": "missing_units", "unexpected": "unexpected_units", "wrong": "wrong_arm"}


def digest_reports(folder):
    h = sha256()
    for path in sorted(folder.glob("*.json")):
        h.update(path.name.encode() + b"\0" + sha256(path.read_bytes()).digest())
    return h.hexdigest()


def compare(expected, actual):
    """Compare every required field, including absence. Invalid input must fail explicitly."""
    errors, differences = [], {}

    def check(field, ok):
        if not ok:
            errors.append(field)

    def number(field, value):
        if expected[field] == "":
            check(field, value is None)
        elif type(value) not in (int, float) or not math.isfinite(value):
            errors.append(field)
        else:
            differences[field] = abs(value - float(expected[field]))
            check(field, differences[field] <= TOLERANCE)

    status = expected["status"]
    if status == "invalid":
        check("invalid", actual.get("exit") == 2 and "report" not in actual and bool(actual.get("error")))
        return errors, differences
    r = actual.get("report", {})
    ev, est = r.get("evidence", {}), r.get("estimate", {})
    check("replay", actual.get("reproduced") is True)
    check("exit", actual.get("exit") == (0 if status == "valid" else 1))
    check("verdict", r.get("verdict") == status)
    check("id", r.get("protocol", {}).get("experiment_id") == expected["id"])
    check("estimate_presence", ("estimate" in r) == (status in {"valid", "caution"}))
    check("action", r.get("practical_effect", "") == expected["action"])
    check("blocker", [f.get("check") for f in r.get("findings", []) if f.get("severity") == "critical"]
          == ([expected["blocker"]] if expected["blocker"] else []))
    for field, attr in NUMBERS.items():
        number(field, est.get(attr))
    number("allocation_p", ev.get("sample_ratio", {}).get("p_value"))
    for field, attr in COUNTS.items():
        check(field, ev.get("reconciliation", {}).get(attr) == int(expected[field]))
    if status == "valid" and all(type(est.get(k)) in (int, float) for k in ("ci_low", "ci_high")):
        direction = ("increase" if est["ci_low"] > 0 else
                     "decrease" if est["ci_high"] < 0 else "unresolved")
        check("direction", direction == expected["direction"])
    return errors, differences


def score(reference, folder):
    with reference.open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    keys = {row["id"] for row in rows}
    if not keys or len(keys) != len(rows) or keys != {p.stem for p in folder.glob("*.json")}:
        raise ValueError("Both runs need the same nonempty set of unique cases")
    failures, maximum, counts = {}, {}, {}
    for row in rows:
        item = json.loads((folder / (row["id"] + ".json")).read_text())
        errors, differences = compare(row, item)
        for k, v in differences.items():
            maximum[k] = max(maximum.get(k, 0), v)
            counts[k] = counts.get(k, 0) + 1
        if errors:
            failures[row["id"]] = errors
    return dict(cases=len(keys), passed=len(keys) - len(failures), failures=failures, comparisons=counts,
                max_absolute_errors=maximum, reports_sha256=digest_reports(folder))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("reference", type=Path)
    parser.add_argument("reports", type=Path)
    args = parser.parse_args()
    result = score(args.reference, args.reports)
    print(json.dumps(result, indent=2, sort_keys=True))
    raise SystemExit(int(bool(result["failures"])))
