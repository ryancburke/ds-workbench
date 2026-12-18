"""Participant-facing materials only."""
from pathlib import Path
import shutil
from .cases import HERE, READERS, WRITERS


def issue(folder: Path, code: str, sample: Path):
    folder.mkdir(parents=True)
    tool = (WRITERS | READERS)[code][0]
    for name in ("smoke.py", "kit.py", "TASK.md"):
        shutil.copyfile(HERE / name, folder / name)
    shutil.copyfile(HERE / ("operator.md" if code in WRITERS else "reader.md"), folder / "ROLE.md")
    shutil.copyfile(HERE / (tool+".md"), folder / "REFERENCE.md")
    shutil.copyfile(HERE.parent / "evidence" / "support.py", folder / "support.py")
    shutil.copyfile(sample, folder / "sample.json")
