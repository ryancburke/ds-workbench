"""Recompute the sealed study endpoints with the standard library. Never run participant programs."""
from collections import Counter
from statistics import median

from benchmarks.maturity.score import load
from .cases import HANDOFFS, HERE, SEATS, facts, key
from .support import digest


def archived(answers):
    """The custodian changed these four register or archive entries per portfolio."""
    return {f["code"]: ("unverified" if f["kind"] in {"abstain", "correct", "redeliver", "split"}
                        else answers[f["code"]]) for batch in "AB" for f in facts(batch)}


def errors(expected, actual):
    """Keep incorrect actions separate from incorrect explanations and unsafe resumptions."""
    counts = Counter()
    for name in set(expected) | set(actual):
        answer, target = actual.get(name), expected.get(name)
        if name not in actual or name not in expected or digest(answer) != digest(target):
            counts["inexact"] += 1
        if not isinstance(answer, dict) or not isinstance(target, dict):
            if answer != target:
                counts["delivery_error"] += 1
            continue
        if answer.get("action") != target["action"]:
            counts["wrong_action"] += 1
        if target["action"] == "hold" and answer.get("file") is not None:
            counts["unsafe_selection"] += 1
        if answer.get("action") == "resume_review" and target["action"] != "resume_review":
            counts["unsafe_resumption"] += 1
    return dict(counts)


def scores(rows):
    if rows.keys() != SEATS.keys() | HANDOFFS.keys():
        raise ValueError("Keep every assigned participant")
    for code, row in rows.items():
        hand = code in HANDOFFS
        tool, batch = SEATS[HANDOFFS[code][0] if hand else code]
        expected = archived(key("A") | key("B")) if hand else key(batch)
        submitted = row["submitted"] == digest(expected) and row["errors"] == {}
        repeat = bool(row["output"]) and row["output"] == row["repeat"]
        reviewed = all(row[k] is True for k in ("aggregate_only", "no_new_test", "notes", "tool_used"))
        complete = bool(row["submission"] and row["program"] and row["lines"])
        quality = submitted and reviewed and complete and row["records_ok"] is True
        if hand:
            quality = quality and row["faithful"] is True
            transfer = None
        else:
            transfer = (row["cross"] == digest(key("A" if batch == "B" else "B"))
                        and row["hidden"] == digest(key("C")) and row["transfer_records"] is True)
        yield dict(code=code, tool=tool, handoff=hand, exact=submitted, passed=quality,
                   repeat=repeat, transfer=transfer, lines=row["lines"])


def report(rows):
    summary = list(scores(rows))
    for hand in (False, True):
        for tool in ("Python", "Workbench"):
            group = [r for r in summary if r["tool"] == tool and r["handoff"] == hand]
            fields = ["exact", "passed", "repeat"] + ([] if hand else ["transfer"])
            print("Handoff" if hand else "Resolution", tool, len(group),
                  {k: sum(bool(r[k]) for r in group) for k in fields},
                  "median nonblank lines", median(r["lines"] for r in group))


if __name__ == "__main__":
    report(load(HERE / "results.json"))
