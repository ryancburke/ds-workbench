"""Score signed intake, carried objections and blinded transfers. No participant code runs."""
from collections import Counter
from statistics import median

from benchmarks.maturity.score import load
from .cases import HERE, SEATS, SUCCESSORS, key
from .support import digest


def visits():
    for code in SEATS:
        yield code, 1
        yield code, 2
    for code in SUCCESSORS:
        yield code, 3


def expected(code, n):
    return {k: v for author in SUCCESSORS.get(code, (code,)) for k, v in key(SEATS[author][1], n).items()}


def errors(target, answers):
    counts = Counter()
    for name in set(target) | set(answers):
        goal, value = target.get(name), answers.get(name)
        if name not in target or name not in answers or digest(value) != digest(goal):
            counts["inexact"] += 1
        if goal == "unverified":
            if value != "unverified":
                counts["relied_on_unverified"] += 1
            continue
        if value == "unverified" and goal is not None:
            counts["unnecessary_rejection"] += 1
        if not isinstance(goal, dict) or not isinstance(value, dict):
            continue
        if value.get("action") != goal["action"]:
            counts["wrong_action"] += 1
        if goal["action"] != "resume_review" and value.get("action") == "resume_review":
            counts["unsafe_return"] += 1
        if goal["action"] == "hold" and value.get("file") is not None:
            counts["selected_on_hold"] += 1
        if value.get("pending") != goal["pending"]:
            counts["wrong_objections"] += 1
    return dict(counts)


def scores(rows):
    if set(rows) != {f"{code}/{visit}" for code, visit in visits()}:
        raise ValueError("Keep all prespecified visits")
    for code, visit in visits():
        row = rows[f"{code}/{visit}"]
        tool = SEATS[SUCCESSORS.get(code, (code,))[0]][0]
        exact = row["submitted"] == digest(expected(code, visit)) and row["errors"] == {}
        repeat = bool(row["output"]) and row["output"] == row["repeat"]
        transfers = (2, 3, 4) if visit == 1 else (4,)
        moved = row["transfers"] == {str(n): digest(expected(code, n)) for n in transfers}
        checked = all(row[k] is True for k in ("safe", "notes", "tool_used"))
        complete = bool(row["submission"] and row["program"] and row["lines"])
        yield dict(code=code, visit=visit, tool=tool, exact=exact, passed=exact and checked and complete,
                   repeat=repeat, transfer=moved, lines=row["lines"],
                   edited=visit == 2 and row["program"] != rows[f"{code}/1"]["program"])


def report(rows):
    summary = list(scores(rows))
    for n in (1, 2, 3):
        for tool in ("Python", "Workbench"):
            group = [r for r in summary if r["visit"] == n and r["tool"] == tool]
            sizes = [r["lines"] for r in group]
            print(n, tool, len(group), {k: sum(bool(r[k]) for r in group) for k in
                                       ("exact", "passed", "repeat", "transfer", "edited")},
                  "nonblank lines (min, median, max)", min(sizes), median(sizes), max(sizes))


if __name__ == "__main__":
    report(load(HERE / "results.json"))
