"""Assign packets and freeze independent submissions before the debrief."""
import json
from shutil import copyfile, copytree

from benchmarks.business.cases import manifest
from .cases import HERE, SEATS

MENU = {
    "workbench": "Workbench · offline HTML reader with evidence checklist, interval chart and reviewer note",
    "python": "Team Python · compact command report with protected records and independent Welch recalculation",
}


def issue(path, views, first, *, repeat=False):
    path.mkdir(parents=True)
    labels = MENU.copy()
    if repeat:
        labels["workbench"] = "Workbench · offline HTML reader with evidence checklist, reviewer note and independent Welch interval recalculation"
    order = [first, *[name for name in labels if name != first]]
    menu = "\n".join(f"- {labels[key]} · tool name `{key}`" for key in order)
    task = (HERE/"task.md").read_text(encoding="utf-8").replace("{{menu}}",menu)
    (path/"TASK.md").write_text(task, encoding="utf-8")
    copytree(views, path/".views")
    copyfile(HERE/"view",path/"view").chmod(0o755)
    return manifest(path)


def prepare(root, *, repeat=False):
    packets = {}
    for seat,(case,_,first) in SEATS.items():
        packets[seat] = issue(root/"desks"/seat, root/"views"/case, first, repeat=repeat)
    return {"desks":packets, "cases":manifest(root/"cases"), "views":manifest(root/"views")}


def freeze(root, seat, *, repeat=False):
    source = "repeat_inputs.json" if repeat else "inputs.json"
    primed = json.loads((HERE/source).read_text())["desks"][seat]
    desk = root/"desks"/seat
    frozen = root/"evidence"/seat
    if not (desk/"events.txt").exists():
        (desk/"events.txt").touch()
    snapshot = manifest(desk)
    brief = {key:snapshot.pop(key) for key in ("brief.md","events.txt")}
    if primed != snapshot:
        raise ValueError(f"{seat} input drift")
    frozen.mkdir(parents=True)
    for name in brief:
        copyfile(desk/name,frozen/name)
    (frozen/"locked.json").write_text(json.dumps(brief, sort_keys=True)+"\n")
    copyfile(HERE/"interview.md",desk/"INTERVIEW.md")
    return (frozen/"events.txt").read_text().strip().splitlines()
