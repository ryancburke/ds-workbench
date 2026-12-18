"""Only issue the assigned brief and files. Programs are collected as inert text."""
import shutil

from benchmarks.maturity.cases import checksum, save
from .cases import HANDOFFS, HERE, SEATS, facts
from .support import digest, read


def inputs(folder):
    return {p.relative_to(folder).as_posix(): checksum(p) for p in folder.rglob("*") if p.is_file()}


def issue(folder, fixtures, code, batch=None):
    tool, default = SEATS[code]
    batch = batch or default
    folder.mkdir(parents=True)
    shutil.copytree(fixtures / batch, folder / "cases")
    for src, dst in (("support.py", "support.py"), (tool+".md", "REFERENCE.md"), ("TASK.md", "TASK.md")):
        shutil.copyfile(HERE / src, folder / dst)
    priority = sorted(f["code"] for f in facts(batch) if f["kind"] in
                      ("competing", "missing", "split", "correct", "restricted", "restore"))
    (folder / "PRIORITY.md").write_text("\n".join(priority) + "\n")
    save(folder / "files.json", inputs(folder))


def handoff(folder, submissions, fixtures, code):
    tool = SEATS[HANDOFFS[code][0]][0]
    folder.mkdir(parents=True)
    for src, dst in (("support.py", "support.py"), ("archive_"+tool+".md", "REFERENCE.md"),
                     ("HANDOFF.md", "TASK.md")):
        shutil.copyfile(HERE / src, folder / dst)
    archive, registry = {}, {}
    for author in HANDOFFS[code]:
        batch = SEATS[author][1]
        records = read(submissions / author / "records.json")
        for f in facts(batch):
            key, kind = f["code"], f["kind"]
            row = records[key]
            pins = read(fixtures / batch / key / "pins.json")
            wb = tool == "Workbench"
            pins["resolution_sha256"] = row["resolution_sha256"] if wb else digest(row)
            registry[key] = pins
            if kind == "abstain":
                continue
            if kind == "correct":
                (row if wb else row["result"])["action"] = "resume_review"
                if wb:
                    row["resolution_sha256"] = digest({k: v for k, v in row.items() if k != "resolution_sha256"})
            if kind == "redeliver":
                pins["checkpoint_sha256"] = digest(["new delivery", key])
            if kind == "split":
                pins["evidence_sha256"] = digest(["superseding register", key])
            archive[key] = row
    save(folder / "registry.json", registry)
    save(folder / "archive.json", archive)


def collect(folder, target, original, code):
    if any((folder / k).is_symlink() or checksum(folder / k) != v for k, v in original.items()):
        raise ValueError("Issued inputs changed")
    target.mkdir(parents=True)
    files = ("run.py", "results.json", "records.json") if code in SEATS else ("verify.py", "verified.json")
    for name in (*files, "note.md"):
        path = folder / name
        if path.is_file() and not path.is_symlink():
            shutil.copyfile(path, target / (name + ".txt" if name.endswith(".py") else name))
