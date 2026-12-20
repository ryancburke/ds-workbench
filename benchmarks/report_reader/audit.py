"""Check the frozen allocations, actions, choices and optional evidence archive offline."""
from collections import Counter
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from benchmarks.business.cases import manifest
from .cases import HERE, SEATS
from .prepare import issue

CHOICES = {"Workbench", "Python", "Both", "Neither"}
ACTIONS = {f"{tool} {action}" for tool in ("workbench","python")
           for action in ("open","check","fees","details")}


def check(condition, message):
    if not condition:
        raise ValueError(message)


def load(path):
    return json.loads(path.read_bytes())


def extract(folder):
    files = manifest(folder)
    check(set(files) == {"brief.md","events.txt","feedback.md","locked.json"}, "unexpected files")
    check(load(folder/"locked.json") == {k:files[k] for k in ("brief.md","events.txt")}, "submission drift")
    route = (folder/"brief.md").read_text(encoding="utf-8").strip().splitlines()[-1]
    choice = (folder/"feedback.md").read_text(encoding="utf-8").strip().splitlines()[0]
    check(route.startswith("Route: ") and choice.startswith("Choice: "), "missing response")
    return dict(route=route[7:], choice=choice[8:],
                actions=(folder/"events.txt").read_text().splitlines(), files=files)


def validate(repeat=False, archive=None):
    prefix = "repeat_" if repeat else ""
    rows = load(HERE/(prefix+"results.json"))
    inputs = load(HERE/(prefix+"inputs.json"))
    check(rows.keys() == inputs["desks"].keys() == SEATS.keys(), "allocation differs")
    if repeat:
        orig = load(HERE/"inputs.json")
        check(orig["cases"] == inputs["cases"], "case drift")
        for path, digest in orig["views"].items():
            if "/python/" in path:
                check(inputs["views"].get(path) == digest, "comparator drift")
    if archive:
        for name in ("cases","views"):
            check(inputs[name] == manifest(archive/name), f"{name} drift")
    for seat,(case,model,first) in SEATS.items():
        row = rows[seat]
        check((row["case"],row["model"],row["first_listed"]) == (case,model,first), seat)
        check(row["route"] in CHOICES and row["choice"] in CHOICES, seat)
        check(set(row["actions"]) <= ACTIONS, seat)
        expected = {"Both":{"workbench","python"}, "Neither":set()}.get(row["route"], {row["route"].lower()})
        check(expected <= {x.split()[0] for x in row["actions"]}, seat)
        if archive:
            with TemporaryDirectory() as tmp:
                issued = issue(Path(tmp)/seat,archive/"views"/case,first,repeat=repeat)
                check(issued == inputs["desks"][seat], f"{seat} input drift")
            for key, value in extract(archive/"evidence"/seat).items():
                check(row[key] == value, f"{seat} {key} drift")
    return rows


if __name__ == "__main__":
    path = Path(sys.argv[1]) if len(sys.argv)>1 else None
    for later in (False,True):
        group = "repeat" if later else "initial"
        sessions = validate(later, path/group if path else None)
        print(group, len(sessions))
        for field in ("route","choice"):
            print(field, dict(Counter(r[field] for r in sessions.values())))
