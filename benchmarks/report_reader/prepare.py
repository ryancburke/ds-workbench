"""Assign packets and freeze independent submissions before the debrief."""
import json
from shutil import copyfile, copytree

from benchmarks.business.cases import manifest
from .cases import HERE, SEATS

MENU = {
    "workbench": "Workbench · offline HTML reader with evidence checklist, interval chart and reviewer note",
    "python": "Team Python · compact command report with protected records and independent Welch recalculation",
}


def issue(path, views, first):
    path.mkdir(parents=True)
    order = [first, *[name for name in MENU if name != first]]
    menu = "\n".join(f"- {MENU[key]} · tool name `{key}`" for key in order)
    task = (HERE/"task.md").read_text(encoding="utf-8").replace("{{menu}}",menu)
    (path/"TASK.md").write_text(task, encoding="utf-8")
    copytree(views, path/".views")
    copyfile(HERE/"view",path/"view").chmod(0o755)
    return manifest(path)


def prepare(root):
    packets = {}
    for seat,(case,_,first) in SEATS.items():
        packets[seat] = issue(root/"desks"/seat, root/"views"/case, first)
    return {"desks":packets, "cases":manifest(root/"cases"), "views":manifest(root/"views")}


def freeze(root, seat):
    primed = json.loads((HERE/"inputs.json").read_text())["desks"][seat]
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
