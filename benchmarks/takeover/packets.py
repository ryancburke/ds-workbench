"""Facilitator operations. Never execute submitted code on collection."""
from pathlib import Path
import shutil

from benchmarks.maturity.cases import checksum, manifest, save


def issue(source, folder, *, previous=None, script=None):
    """Issue a single visit from cases.prepare, with separately supplied state."""
    shutil.copytree(source, folder)
    if previous is not None:
        if (folder / "previous.json").exists():
            raise ValueError("The initial state is already supplied")
        shutil.copyfile(previous, folder / "previous.json")
    if not (folder / "previous.json").is_file():
        raise ValueError("A prior state is required")
    save(folder / "pins.json", {p.name: checksum(p) for p in folder.iterdir()})
    if script is not None:
        shutil.copyfile(script, folder / "investigate.py")


def collect(folder, target, original_pins):
    """Compare to the facilitator's pre-visit pins and retain even incomplete work."""
    target.mkdir(parents=True)
    for name in ("investigate.py", "note.md", "results.json", "state.json", "audit.json"):
        src = folder / name
        if src.is_file() and not src.is_symlink():
            shutil.copyfile(src, target / (name + ".txt" if name.endswith(".py") else name))
    changed = [k for k, v in original_pins.items()
               if (folder / k).is_symlink() or not (folder / k).is_file() or checksum(folder / k) != v]
    return manifest(target), changed
