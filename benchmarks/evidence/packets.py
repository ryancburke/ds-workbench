"""Assign packets without disclosing later visits. Keep submissions inert during collection."""
import shutil

from benchmarks.maturity.cases import checksum, save
from .cases import HERE, SEATS, SUCCESSORS, facts
from .support import read


def inputs(folder):
    return {p.relative_to(folder).as_posix(): checksum(p) for p in folder.rglob("*")
            if p.is_file() and p.name != "run.py"}


def issue(folder, root, code, visit):
    folder.mkdir(parents=True)
    (folder / "cases").mkdir()
    authors = SUCCESSORS.get(code, (code,))
    tool = SEATS[authors[0]][0]
    for src, dst in (("support.py", "support.py"), (tool+".md", "REFERENCE.md"), ("TASK.md", "TASK.md")):
        shutil.copyfile(HERE / src, folder / dst)
    priority = []
    prior = {}
    kinds = {1: ("both", "swap", "versions"), 2: ("silent", "nested", "forged"),
             3: ("silent", "nested", "stale"), 4: ("late", "both", "omitted")}[visit]
    for author in authors:
        batch = SEATS[author][1]
        for f in facts(batch):
            key = f["code"]
            shutil.copytree(root / "fixtures" / batch / str(visit) / key, folder / "cases" / key)
            if f["story"] in kinds:
                priority.append(key)
        if code in SUCCESSORS:
            prior.update(read(root / "submissions" / author / "2/results.json"))
    text = "Explain these cases in your handoff.\n\n" + "\n".join(sorted(priority))
    if prior:
        save(folder / "prior-answers.json", prior)
        text += ("\n\nThe original analysts and exports are unavailable. Their last answers are supplied as "
                 "untrusted context. Independently check all evidence and explain any priority changes.")
    (folder / "PRIORITY.md").write_text(text + "\n")
    save(folder / "files.json", inputs(folder))


def collect(folder, target, original):
    if any((folder / k).is_symlink() or checksum(folder / k) != v for k, v in original.items()):
        raise ValueError("Issued inputs changed")
    target.mkdir(parents=True)
    for name in ("run.py", "results.json", "note.md"):
        path = folder / name
        if path.is_file() and not path.is_symlink():
            shutil.copyfile(path, target / (name + ".txt" if name.endswith(".py") else name))
