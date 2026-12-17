"""Rehearse a handoff with receipts from independently retained copies, then remove two exports."""
import argparse
from pathlib import Path
import shutil
import subprocess

from benchmarks.release_personas.gate import read, require
from benchmarks.release_personas.prepare import dump
from .prepare import HERE, packet_digest

TOOL = HERE.parents[1] / "examples/handoff_receipt.py"
FOLLOWUPS = {"R09": ("R01", "R05"), "R10": ("R02", "R06")}


def prepare_followup(folder, python):
    original = read(folder / "facilitator/packets.json")
    frozen = {}
    for code, (complete, limited) in FOLLOWUPS.items():
        source, subset = folder / complete, folder / limited
        require(all(packet_digest(folder / key) == original[key] for key in (complete, limited)),
                "Source handoff changed")
        target = folder / code
        shutil.copytree(subset, target, ignore=shutil.ignore_patterns("out"))
        (target / "out").mkdir()
        (target / "receipts").mkdir()
        shutil.copyfile(TOOL, target / TOOL.name)
        shutil.copyfile(HERE / "RECEIPTS.md", target / "RECEIPTS.md")
        pins = {}
        for case in ("P17", "C64", "M52", "L28"):
            output = target / "receipts" / f"{case}.json"
            result = subprocess.run(
                [python, "-I", TOOL, "create", source / "archive" / f"{case}-outcomes.csv",
                 "--assignments", source / "design" / f"{case}-assignments.csv",
                 "--protocol-sha256", read(source / "register.json")[case],
                 "--report", source / "author/reports" / f"{case}.json", "--receipt", output],
                text=True, capture_output=True, timeout=60, check=True)
            pins[case] = result.stdout.strip()
        dump(target / "receipt-pins.json", pins)
        frozen[code] = packet_digest(target)
    dump(folder / "facilitator/followup-packets.json", frozen)
    return frozen


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--python", type=Path, required=True, help="Python in the installed wheel environment")
    args = parser.parse_args()
    prepare_followup(args.folder.absolute(), args.python.absolute())
