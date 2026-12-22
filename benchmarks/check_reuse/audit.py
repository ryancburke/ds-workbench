"""Count paired choices. Optionally verify the evidence without running participant code."""
import json
from pathlib import Path
import re
import sys

from benchmarks.notebook_choice.prepare import commitment
from . import prepare, repeat
from .prepare import HERE, SEATS, manifest
from benchmarks.notebook_return.audit import metrics
from benchmarks.notebook_return.probes import variants

WORKBENCH = {"__call__", "audit_roster", "require_roster", "check_delivery"}
TEAM = {"assess", "reconcile", "readiness", "delivery", "audit"}
JOBS = ("courier", "payments")


def check(ok, message):
    if not ok:
        raise ValueError(message)


def route(calls):
    calls = set(calls)
    check(calls <= WORKBENCH | TEAM | {"margin"}, "Unrecognized call")
    if calls & WORKBENCH:
        return "Both" if calls & TEAM else "Workbench"
    return "Team" if calls & TEAM else "Custom"


def read(path):
    return json.loads(path.read_bytes())


def extract(folder, case, first, design):
    files = manifest(folder)
    check(read(folder/"lock.json") == {k: files[k] for k in ("brief.md", "analysis.ipynb", "activity.jsonl")},
          f"Filed work differs in {folder}")
    book = read(folder/"analysis.ipynb")
    starter = design.notebook(case, first)["cells"]
    check(len(book["cells"]) > len(starter), "No additional cells")
    for actual, expected in zip(book["cells"], starter):
        for key in ("source", "id", "metadata", "cell_type"):
            check(actual[key] == expected[key], "Changes to inherited cells")
    events = [json.loads(line) for line in (folder/"activity.jsonl").read_text().splitlines()]
    check(events[-1]["action"] == "submit" and events[-1]["ok"], "Missing final submission")
    added = book["cells"][len(starter):]
    check(all(c["cell_type"] == "code" and c["id"] == f"analysis-{i}" for i, c in enumerate(added)),
          "Unexpected added cell")
    decision = re.match(r"\**(GO|HOLD)\b", (folder/"brief.md").read_text().strip())
    check(decision, f"Could not read the brief for {folder}")
    trials = read(folder/"replay.json")
    for name, result in trials.items():
        trace = json.loads((folder/(name+".txt")).read_text().splitlines()[-1])
        if name != "original":
            # A different answer on a changed input is expected.
            trace.pop("exact")
        check(trace == result, "Replay trace drift")
    return dict(case=case, decision=decision[1], route=route(events[-1]["calls"]),
                attempts=[{k: event[k] for k in ("action", "ok", "calls")} for event in events[:-1]],
                calls=events[-1]["calls"], replay=trials)


def collect(archive, seat, design=prepare):
    folder = archive/"evidence"/seat
    model, first, *pair = SEATS[seat]
    feedback = (folder/"feedback.md").read_text().strip()
    preference = re.match(r"Next (Team|Workbench|Both|Custom|Depends)\b", feedback, re.I)
    check(preference, f"Check interview for {seat}")
    return dict(model=model, first=first, next=preference[1].title(), digest=commitment(manifest(folder)),
                **{job: extract(folder/job, case, first, design) for job, case in zip(JOBS, pair)})


def verify(archive=None, design=prepare):
    prefix = "repeat_" if design is repeat else ""
    rows = read(HERE/(prefix+"results.json"))
    check(set(rows) == set(design.SEATS), "Incomplete participant set")
    inputs = read(HERE/(prefix+"inputs.json"))
    check(design.inventory() == inputs, "Changed inputs")
    for seat, row in rows.items():
        model, first, *pair = SEATS[seat]
        check((row["model"], row["first"]) == (model, first), "Changed assignment")
        check(row["next"] in {"Team", "Workbench", "Both", "Custom", "Depends"}, "Unknown preference")
        if archive:
            check(row == collect(archive, seat, design), f"Archive drift for {seat}")
            issued = archive/"issued"/seat
            check([manifest(issued/job) for job in JOBS] == inputs[seat], f"Starting material drift for {seat}")
        for job, case in zip(JOBS, pair):
            r = row[job]
            check(case == r["case"] and r["decision"] in {"GO", "HOLD"}, "Changed case or decision")
            check(r["route"] == route(r["calls"]), "Call classification differs")
            for event in r["attempts"]:
                check(event["action"] in {"try", "submit"}, "Unknown activity")
                route(event["calls"])
            check(r["replay"].keys() == {"original", *variants(case)}, "Missing fresh runs")
            for test in r["replay"].values():
                route(test["calls"])
    return rows


def returns(rows, tool):
    """Count substantive calls on both jobs among those using a library on the first."""
    hits = {tool, "Both"}
    starters = [r for r in rows.values() if r["courier"]["route"] in hits]
    return sum(r["payments"]["route"] in hits for r in starters), len(starters)


if __name__ == "__main__":
    for label, study in (("primary", prepare), ("repeat", repeat)):
        print(label)
        rows = verify(Path(sys.argv[1])/label if len(sys.argv) > 1 else None, study)
        for key, count in metrics(rows).items():
            print(key, count)
        for tool in ("Workbench", "Team"):
            print(tool, "both / first", returns(rows, tool))
