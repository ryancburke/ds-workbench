"""Assign packets. Only release the side-by-side interview after the initial brief is locked."""
from hashlib import sha256
import json
from shutil import copyfile, copytree

from benchmarks.business.cases import manifest
from .cases import CASES, HERE, SEATS

MENU = {
    "workbench":"Workbench · offline report with an interval chart, record checks and a fee table",
    "python":"Team Python · command output with a numeric table, record checks and fee comparisons",
}
REPEAT = {seat:SEATS[seat] for seat in (
    "C01","C03","C05","C07","C09","C11","C14","C16","C18","C20","C22","C24")}


def pair(first):
    return [first, "python" if first=="workbench" else "workbench"]


def comparison(seat):
    # Cross the comparison order with model and listing order inside each case.
    _, model, first = SEATS[seat]
    return pair(first)[::1 if model=="6.3" else -1]


def interview(seat):
    a,b = comparison(seat)
    return (HERE/"interview.md").read_text().replace("{{first}}",a).replace("{{second}}",b)


def issue(path, views, seat):
    case,_,first = SEATS[seat]
    _,old,new = CASES[case]
    path.mkdir(parents=True)
    lines = "\n".join(f"- {MENU[key]} · {key}" for key in pair(first))
    task = (HERE/"task.md").read_text().replace("{{menu}}",lines)
    (path/"TASK.md").write_text(task.replace("{{old}}",f"{old:.2f}").replace("{{new}}",f"{new:.2f}"))
    copytree(views/case,path/".views")
    copyfile(HERE/"screen",path/"screen").chmod(0o755)
    return manifest(path)


def prepare(root, *, repeat=False):
    seats = REPEAT if repeat else SEATS
    return {"desks":{seat:issue(root/"desks"/seat,root/"views",seat) for seat in seats},
            "debrief":{seat:sha256(interview(seat).encode()).hexdigest() for seat in seats},
            "views":manifest(root/"views"), "cases":manifest(root/"cases")}


def freeze(root, seat, *, repeat=False):
    locked = json.loads((HERE/("repeat_inputs.json" if repeat else "inputs.json")).read_bytes())
    desk, out = root/"desks"/seat, root/"evidence"/seat
    if not (desk/"events.txt").exists():
        (desk/"events.txt").touch()
    snapshot = manifest(desk)
    brief = {key:snapshot.pop(key) for key in ("brief.md","events.txt")}
    if snapshot != locked["desks"][seat]:
        raise ValueError(f"{seat} input drift")
    out.mkdir(parents=True)
    for name in brief:
        copyfile(desk/name,out/name)
    (out/"locked.json").write_text(json.dumps(brief,sort_keys=True)+"\n")
    (desk/"INTERVIEW.md").write_text(interview(seat))
    return (out/"events.txt").read_text().splitlines()


def collect(root, seat, *, repeat=False):
    inputs = json.loads((HERE/("repeat_inputs.json" if repeat else "inputs.json")).read_bytes())
    desk, out = root/"desks"/seat, root/"evidence"/seat
    primed = inputs["desks"][seat] | {"INTERVIEW.md":inputs["debrief"][seat]}
    current = manifest(desk)
    for f in ("feedback.md","comparison.txt"):
        current.pop(f)
    if current != primed | json.loads((out/"locked.json").read_bytes()):
        raise ValueError(f"{seat} post-task drift")
    for f in ("feedback.md","comparison.txt"):
        copyfile(desk/f,out/f)
