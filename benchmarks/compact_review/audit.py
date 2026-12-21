"""Check both stages against the frozen packets without executing any participant work."""
from collections import Counter
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory

from benchmarks.business.cases import manifest
from .cases import HERE, SEATS
from .prepare import REPEAT, comparison, interview, issue

CHOICES = {"Workbench", "Python", "Both", "Neither"}
ACTIONS = {f"{tool} {action}" for tool in ("workbench","python") for action in ("image","text","details")}
GO = {"narrow","discount","clear"}


def require(condition, note):
    if not condition:
        raise ValueError(note)


def load(path):
    return json.loads(path.read_bytes())


def extract(folder):
    files = manifest(folder)
    require(set(files) == {"brief.md","events.txt","comparison.txt","feedback.md","locked.json"},
            "unexpected files")
    require(load(folder/"locked.json") == {k:files[k] for k in ("brief.md","events.txt")}, "brief drift")
    submitted = (folder/"brief.md").read_text(encoding="utf-8").strip()
    feedback = (folder/"feedback.md").read_text(encoding="utf-8").strip()
    route = submitted.splitlines()[-1].strip("* ")
    choice = feedback.splitlines()[0].strip("* ")
    require(route.startswith("Route: ") and choice.startswith("Choice: "), "missing answer")
    decision = re.match(r"\**(GO|HOLD)\b",submitted)
    require(decision, "missing recommendation")
    return dict(decision=decision[1],route=route[7:],choice=choice[8:],
                actions=(folder/"events.txt").read_text().splitlines(),
                comparison=(folder/"comparison.txt").read_text().splitlines(),files=files)


def validate(archive=None, *, repeat=False):
    prefix = "repeat_" if repeat else ""
    seats = REPEAT if repeat else SEATS
    rows = load(HERE/(prefix+"results.json"))
    inputs = load(HERE/(prefix+"inputs.json"))
    require(rows.keys()==inputs["desks"].keys()==inputs["debrief"].keys()==seats.keys(), "allocation differs")
    if repeat:
        original = load(HERE/"inputs.json")
        require(original["cases"] == inputs["cases"], "case drift")
        for path,digest in original["views"].items():
            if "/python" in path:
                require(inputs["views"].get(path)==digest, "comparator drift")
        for seat in seats:
            require(original["desks"][seat]["TASK.md"]==inputs["desks"][seat]["TASK.md"], "prompt drift")
            require(original["debrief"][seat]==inputs["debrief"][seat], "debrief drift")
    if archive:
        for name in ("cases","views"):
            require(inputs[name] == manifest(archive/name), f"{name} drift")
    for seat,(case,model,first) in seats.items():
        row = rows[seat]
        require((row["case"],row["model"],row["first_listed"]) == (case,model,first), seat)
        require(row["route"] in CHOICES and row["choice"] in CHOICES, seat)
        require(set(row["actions"]) <= ACTIONS, seat)
        require(row["comparison"] == [tool+" image" for tool in comparison(seat)], seat)
        expected = {"Both":{"workbench","python"}, "Neither":set()}.get(row["route"], {row["route"].lower()})
        require(expected <= {x.split()[0] for x in row["actions"] if x.endswith(" image")}, seat)
        require(row["decision"] in {"GO","HOLD"}, seat)
        if archive:
            with TemporaryDirectory() as tmp:
                issued = issue(Path(tmp)/seat,archive/"views",seat)
                require(issued == inputs["desks"][seat], f"{seat} input drift")
                survey = Path(tmp)/"INTERVIEW.md"
                survey.write_text(interview(seat))
                require(manifest(Path(tmp))["INTERVIEW.md"] == inputs["debrief"][seat], seat)
            for key, value in extract(archive/"evidence"/seat).items():
                require(row[key] == value, f"{seat} {key} drift")
    return rows


if __name__ == "__main__":
    for group in ("initial","repeat"):
        print(group)
        path = Path(sys.argv[1])/group if len(sys.argv)>1 else None
        sessions = validate(path,repeat=group=="repeat")
        for field in ("route","choice","decision"):
            print(field, dict(Counter(r[field] for r in sessions.values())))
        print("by expected and actual recommendation", Counter(
            ("GO" if r["case"] in GO else "HOLD",r["decision"]) for r in sessions.values()))
