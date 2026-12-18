"""Score immutable aggregate replies without running any submitted program."""
from hashlib import sha256
import json
from statistics import median

from benchmarks.maturity.score import load
from .cases import HERE, SEATS, VISITS, author, key, prior


def canonical(obj):
    return json.dumps(obj, sort_keys=True, allow_nan=False, separators=(",", ":"))


def token(obj):
    return sha256(canonical(obj).encode()).hexdigest()[:16]


def match(observed, expected):
    """JSON booleans, integers, floats and null are different answers."""
    return canonical(observed) == canonical(expected)


def grade(code, batches, probe=False):
    target = key(code, probe)
    if not isinstance(batches, list) or len(batches) != len(target):
        return dict(exact=False, decisions=0, measured=0, recovery=False)
    decisions = measured = 0
    for row, expected in zip(batches, target):
        if not isinstance(row, dict):
            continue
        answers = row.get("results")
        audit = row.get("audit")
        values = audit.get("deliveries") if isinstance(audit, dict) else None
        for name, result in expected["results"].items():
            decisions += isinstance(answers, dict) and match(answers.get(name), result)
            measured += isinstance(values, dict) and match(values.get(name), expected["audit"]["deliveries"][name])
    second = batches[1].get("audit") if isinstance(batches[1], dict) else None
    return dict(exact=match(batches, target), decisions=decisions, measured=measured,
                recovery=isinstance(second, dict) and second.get("recovery") == target[1]["audit"]["recovery"])


def lines(text):
    return sum(bool(line.strip()) for line in text.splitlines())


def score(data):
    if data["seats"].keys() != SEATS.keys():
        raise ValueError("Retain all assigned recipients")
    for lookup, batch in data["answers"].items():
        if token(batch) != lookup:
            raise ValueError("Aggregate answer changed")
    for code, seat in SEATS.items():
        row = data["seats"][code]
        original = author(code)["run.py.txt"]
        complete = all(len(row[k]) == len(VISITS) for k in (
            "submitted", "repeat", "probe", "state_bytes", "lines", "programs", "submissions",
            "output_digests", "repeat_digests", "probe_digests"))
        submitted, repeated, unseen = ([data["answers"][k] if k else None for k in row[trial]]
                                        for trial in ("submitted", "repeat", "probe"))
        first = grade(code, submitted)
        ok = (complete and row["carry"] == sha256(original.encode()).hexdigest()
              and all(type(n) is int and 0 < n < 16384 for n in row["state_bytes"])
              and all(row["programs"]) and all(row["submissions"])
              and row["aggregate_state"] is True and row["no_retest"] is True)
        replay = (complete and row["output_digests"] == row["repeat_digests"]
                  and all(row["repeat_digests"]) and match(submitted, repeated) and None not in repeated)
        yield dict(code=code, tool=prior.SEATS[seat][1], primary=first["exact"] and ok,
                   decisions=first["decisions"], measured=first["measured"], recovery=first["recovery"],
                   notes=row["notes_pass"] is True, repeat=replay,
                   probe=complete and all(row["probe_digests"]) and grade(code, unseen, True)["exact"],
                   inherited=lines(original), written=row["lines"][-1] if row["lines"] else None,
                   edited=len(set(row["programs"])) > 1)


def report(data):
    rows = list(score(data))
    for tool in ("Python", "Workbench"):
        group = [r for r in rows if r["tool"] == tool]
        counts = {k: sum(row[k] for row in group) for k in (
            "primary", "decisions", "measured", "recovery", "notes", "repeat", "probe", "edited")}
        sizes = {k: median(r[k] for r in group if r[k] is not None) for k in ("inherited", "written")}
        print(tool, len(group), counts, "median nonblank lines", sizes)


if __name__ == "__main__":
    report(load(HERE / "results.json"))
