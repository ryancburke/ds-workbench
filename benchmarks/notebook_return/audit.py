"""Count paired choices. Optionally verify the evidence without running participant code."""
from collections import Counter
import json
from pathlib import Path
import re
import sys

from benchmarks.notebook_choice.prepare import commitment
from .prepare import HERE, SEATS, inventory, manifest, notebook
from .probes import GO, variants

WORKBENCH = {"audit_roster", "require_roster", "check_delivery"}
TEAM = {"reconcile", "readiness"}
JOBS = ("courier", "payments")
REPEAT = ("N01", "N04", "N05", "N08", "N10", "N11", "N14", "N15")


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


def extract(folder, case, first):
    files = manifest(folder)
    check(read(folder/"lock.json") == {k: files[k] for k in ("brief.md", "analysis.ipynb", "activity.jsonl")},
          f"Filed work differs in {folder}")
    book = read(folder/"analysis.ipynb")
    starter = notebook(case, first)["cells"]
    check(len(book["cells"]) > len(starter), "No additional cells")
    for actual, expected in zip(book["cells"], starter):
        for key in ("source", "id", "metadata", "cell_type"):
            check(actual[key] == expected[key], "Changes to inherited cells")
    events = [json.loads(line) for line in (folder/"activity.jsonl").read_text().splitlines()]
    check(events[-1]["action"] == "submit" and events[-1]["ok"], "Missing final submission")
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


def collect(archive, seat):
    folder = archive/"evidence"/seat
    model, first, *pair = SEATS[seat]
    feedback = (folder/"feedback.md").read_text().strip()
    preference = re.match(r"Next (Team|Workbench|Both|Custom|Depends)\b", feedback, re.I)
    check(preference, f"Check interview for {seat}")
    return dict(model=model, first=first, next=preference[1].title(), digest=commitment(manifest(folder)),
                **{job: extract(folder/job, case, first) for job, case in zip(JOBS, pair)})


def verify(archive=None, *, repeat=False):
    rows = read(HERE/("repeat_results.json" if repeat else "results.json"))
    check(set(rows) == set(REPEAT if repeat else SEATS), "Incomplete participant set")
    check(inventory() == read(HERE/"inputs.json"), "Changed inputs")
    for seat, row in rows.items():
        model, first, *pair = SEATS[seat]
        check((row["model"], row["first"]) == (model, first), "Changed assignment")
        check(row["next"] in {"Team", "Workbench", "Both", "Custom", "Depends"}, "Unknown preference")
        if archive:
            check(row == collect(archive, seat), f"Archive drift for {seat}")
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


def metrics(rows):
    jobs = [row[k] for row in rows.values() for k in JOBS]
    probes = [(r["replay"][key], expected) for r in jobs for key, expected in variants(r["case"]).items()]
    return dict(pairs=Counter((row["courier"]["route"], row["payments"]["route"]) for row in rows.values()),
                next=Counter(row["next"] for row in rows.values()),
                correct=sum((r["decision"] == "GO") == (r["case"] in GO) for r in jobs),
                exact=sum(r["replay"]["original"] == dict(ok=True, exact=True, calls=r["calls"]) for r in jobs),
                gate=sum(t["ok"] and ("margin" in t["calls"]) == expected for t, expected in probes),
                probes=len(probes))


if __name__ == "__main__":
    for group in ("initial", "repeat"):
        print(group)
        path = Path(sys.argv[1])/group if len(sys.argv) > 1 else None
        for key, count in metrics(verify(path, repeat=group == "repeat")).items():
            print(key, count)
