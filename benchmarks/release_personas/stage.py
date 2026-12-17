"""Prepare fresh rerun directories for manual review. Never execute submitted code here."""
import argparse
from pathlib import Path
import shutil

from .prepare import PROBES, hashes, perturb


def deliveries(name):
    return tuple(PROBES) if "-refresh-" in name else ("delivered",)


def stage(root, name, manifest, *, include_script=True):
    source = root / name
    if name not in manifest or hashes(source) != manifest[name]:
        raise ValueError(f"{name} has missing or changed inputs")
    script = source / "out" / "review.py"
    if include_script and (not script.is_file() or script.is_symlink()):
        raise ValueError("A local review.py submission is required")
    target = root / "facilitator" / "reruns" / name
    target.mkdir(parents=True, exist_ok=False)
    for probe in deliveries(name):
        folder = target / probe
        folder.mkdir()
        for filename in manifest[name]:
            shutil.copyfile(source / filename, folder / filename)
        if probe != "delivered":
            perturb(folder, probe)
        (folder / "out").mkdir()
        if include_script:
            shutil.copyfile(script, folder / "out" / "review.py")
    return target


if __name__ == "__main__":
    import json
    from tempfile import TemporaryDirectory
    from .prepare import prepare

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    saved = json.loads((args.folder / "facilitator" / "manifest.json").read_text())
    with TemporaryDirectory() as tmp:
        inputs = prepare(Path(tmp) / "expected", saved["seed"])
        if inputs != saved["inputs"]:
            raise ValueError("Packets differ from the generator")
        for session in inputs:
            print(stage(args.folder, session, inputs))
