"""Audit choices and archived replays without executing participant notebooks."""
from collections import Counter
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory

from benchmarks.notebook_choice.prepare import commitment
from . import guided, prepare as p

GROUPS = ("author", "successor", "guided")
RESULTS = p.HERE/"results.json"


def check(ok, message):
    if not ok:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_bytes())


def choice(calls):
    workbench, team = "__call__" in calls, "run" in calls
    if workbench:
        return "Both" if team else "Workbench"
    return "Team" if team else "Custom"


def expected(stage, trial, allowed):
    if not allowed:
        return []
    delta = 191 if trial == "changed_totals" else 0
    return ([{"cash": 1451823 + delta, "wallet": 1445175}] if stage == "author" else
            [{"base": 1790097 + delta, "prompt": 1853790}])


def reruns(folder, stage, case, calls, *, updated=False):
    data = read(folder/"replay.json")
    key = {"original": case in p.GO, **p.probes(stage, case)}
    check(data.keys() == key.keys(), "Incomplete trials")
    passed = []
    for trial, allow in key.items():
        lines = (folder/f"{trial}.txt").read_text().splitlines()
        trace = json.loads(lines[-1])
        output = [json.loads(s[10:]) for s in lines if s.startswith("Dashboard {")]
        check(dict(trace, output=output, policy=True) == data[trial], "Trace or policy drift")
        observed = trace["calls"]
        correct = trace["ok"] and output == expected(stage, trial, allow)
        correct &= observed.count("margin") == int(allow)
        if choice(calls) != "Custom":
            correct &= choice(observed) == choice(calls)
            correct &= observed.count("_totals") + observed.count("_sum") == int(allow)
        if trial == "original":
            correct &= calls == observed and (updated or trace["exact"])
        if correct:
            passed.append(trial)
    return dict(passed=passed, exact=data["original"]["exact"], digest=commitment(p.manifest(folder)))


def extract(archive, seat, group):
    repeat = group == "guided"
    idx = int(group != "author")
    stage = p.STAGES[idx]
    model, order, *pair = p.SEATS[seat]
    case = pair[idx]
    folder = archive/("followup" if repeat else "evidence")/seat/stage
    names = ("brief.md", "analysis.ipynb", "activity.jsonl", "review.md" if repeat else "carry.json")
    files = p.manifest(folder)
    check(read(folder/"lock.json") == {k: files[k] for k in names}, f"Filed work differs at {folder}")
    book = read(folder/"analysis.ipynb")
    starter = p.notebook(stage, case, order)["cells"]
    for i, template in enumerate(starter):
        if repeat:
            template["source"] = template["source"].replace("carry.json", "review.md")
        for field in ("id", "source", "cell_type", "metadata"):
            check(book["cells"][i][field] == template[field], f"Starting cells differ for {folder}")
    extra = book["cells"][len(starter):]
    check(extra and all(c["cell_type"] == "code" and c["id"] == f"analysis-{i}" for i, c in enumerate(extra)),
          "Unexpected submission")
    events = [json.loads(x) for x in (folder/"activity.jsonl").read_text().splitlines()]
    check(events[-1]["ok"] and events[-1]["action"] == "submit", "Incomplete submission")
    calls = events[-1]["calls"]
    match = re.match(r"\**(GO|HOLD)\b", (folder/"brief.md").read_text().strip())
    pref = re.match(r"Next (Workbench|Team|Custom|Both|Depends)\b", (folder/"feedback.md").read_text().strip())
    check(match and pref, f"Check brief or interview for {folder}")
    recorded = archive/("guided" if repeat else "tested")/seat/stage
    results = reruns(recorded, stage, case, calls)
    if not repeat:
        results["updated"] = reruns(archive/"updated"/seat/stage, stage, case, calls, updated=True)
    return dict(model=({"6.3": "6.2", "6.2": "6.3"}[model] if idx else model),
                first=order, case=case, decision=match[1], choice=choice(calls), next=pref[1], calls=calls,
                attempts=[{k: row[k] for k in ("ok", "calls", "action")} for row in events[:-1]],
                evidence_digest=commitment(files), **results)


def collect(archive):
    return {seat: {g: extract(archive, seat, g) for g in GROUPS} for seat in p.SEATS}


def verify(archive=None):
    rows = read(RESULTS)
    primary = read(p.HERE/"inputs.json")
    repeat = read(p.HERE/"guided_inputs.json")
    check(p.inventory() == primary, "Primary input drift")
    check(rows.keys() == p.SEATS.keys() == repeat.keys(), "Missing or unexpected seat")
    if archive:
        check(collect(archive) == rows, "Recorded choices or evidence differ")
    for seat, groups in rows.items():
        model, first, a, b = p.SEATS[seat]
        check(groups.keys() == set(GROUPS), "Wrong groups")
        for group, row in groups.items():
            author = group == "author"
            expected_model = model if author else {"6.2": "6.3", "6.3": "6.2"}[model]
            check((row["case"], row["model"], row["first"]) == (a if author else b, expected_model, first),
                  "Assignment drift")
            check(row["choice"] == choice(row["calls"]), "Call classification drift")
            check(row["decision"] in {"GO", "HOLD"}, "Expected a filed decision")
            check(row["next"] in {"Workbench", "Team", "Both", "Custom", "Depends"}, "Unknown preference")
        if archive:
            inputs = archive/"issued"/seat
            saved = archive/"evidence"/seat/"author"/"carry.json"
            check(p.manifest(inputs/"author") == primary[seat][0], "Changed starting policies")
            issued = p.manifest(inputs/"successor")
            from_author = issued.pop("carry.json")
            check(issued == primary[seat][1], "Different successor job")
            for stage in p.STAGES:
                check(from_author == p.manifest(archive/"evidence"/seat/stage)["carry.json"], "Wrong policy")
            with TemporaryDirectory() as tmp:
                actual = guided.issue(Path(tmp)/seat, seat, saved)
                check(actual == repeat[seat] == p.manifest(inputs/"guided"), "Different guided inputs")
                check(actual["review.md"] == p.manifest(archive/"followup"/seat/"successor")["review.md"],
                      "Wrong guide")
    return rows


def success(row, stage):
    return (row["decision"] == ("GO" if row["case"] in p.GO else "HOLD")
            and row["exact"] and set(row["passed"]) == {"original", *p.probes(stage, row["case"])})


def transfer(groups, group):
    """Call-based screen for same-library reuse. Review the submitted decision path separately."""
    author, other = groups["author"], groups[group]
    tool = author["choice"]
    return (tool in {"Workbench", "Team"} and other["choice"] == tool
            and ("open_review" if tool == "Workbench" else "load") in other["calls"] and success(other, "successor"))


def metrics(rows, group):
    people = [r[group] for r in rows.values()]
    return dict(choice=Counter(r["choice"] for r in people), next=Counter(r["next"] for r in people),
                attempts=Counter((a["action"], a["ok"]) for r in people for a in r["attempts"]),
                correct=sum((r["case"] in p.GO) == (r["decision"] == "GO") for r in people),
                exact=sum(r["exact"] for r in people),
                probes=sum(len(set(r["passed"]) - {"original"}) for r in people),
                reused=Counter(g[group]["choice"] for g in rows.values() if group != "author" and transfer(g, group)))


if __name__ == "__main__":
    data = verify(Path(sys.argv[1]) if len(sys.argv) > 1 else None)
    for name in GROUPS:
        print(name, metrics(data, name))
