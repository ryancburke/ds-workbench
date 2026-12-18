"""Issue staged directories. Never execute submitted code during collection."""
from copy import deepcopy
import shutil

from benchmarks.maturity.cases import checksum, save
from .cases import HERE, SEATS
from .support import digest


def issue(folder, fixtures, code, batch, script=None):
    tool = SEATS[code][0]
    folder.mkdir(parents=True)
    shutil.copytree(fixtures / batch / tool, folder / "cases")
    for src, dst in (("support.py", "support.py"), ("TASK.md", "TASK.md"), (tool+".md", "REFERENCE.md")):
        shutil.copyfile(HERE / src, folder / dst)
    save(folder / "pins.json", inputs(folder))
    if script is not None:
        shutil.copyfile(script, folder / "run.py")


def inputs(folder):
    return {p.relative_to(folder).as_posix(): checksum(p) for p in folder.rglob("*")
            if p.is_file() and p.name != "run.py"}


def expiry(folder, code, evidence):
    """The register predates both archive alterations. Neither copy contains a CSV."""
    folder.mkdir(parents=True)
    workbench = SEATS[code][0] == "Workbench"
    records = deepcopy(evidence)
    pins = {}
    for i, (name, obj) in enumerate(sorted(records.items())):
        if workbench:
            pins[name] = {k: obj[k] for k in ("plan_sha256", "checkpoint_sha256", "investigation_sha256")}
            row = obj
        else:
            pins[name] = dict(digest=digest(obj), plan_sha256=obj["plan_sha256"], head_sha256=obj["head_sha256"])
            row = obj["result"]
        if i in (2, 8):
            row["status"] = "unchanged" if row["status"] == "revision" else "revision"
            if workbench and i == 8:
                obj["investigation_sha256"] = digest({k: v for k, v in obj.items() if k != "investigation_sha256"})
    save(folder / "registry.json", pins)
    save(folder / "evidence.json", records)
    for name in ("support.py", "TASK.md", "EXPIRY.md"):
        shutil.copyfile(HERE / name, folder / name)


def collect(folder, target, original, visit):
    target.mkdir(parents=True)
    names = (["verify.py", "verified.json", "note.md"] if visit == 3 else
             ["run.py", "results.json", "evidence.json", "note.md"])
    for name in names:
        src = folder / name
        if src.is_file() and not src.is_symlink():
            shutil.copyfile(src, target / (name + ".txt" if name.endswith(".py") else name))
    if any((folder / k).is_symlink() or checksum(folder / k) != v for k, v in original.items()):
        raise ValueError("Issued inputs changed")
