"""Verify the frozen choice records. Participant programs are never imported or executed."""
import argparse
from collections import Counter
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from benchmarks.business.reference import check
from benchmarks.notebook_choice.audit import read
from .followup import EXTRA
from .prepare import HERE, SEATS, commitment, manifest, prepare

INPUTS = "cfd7fd4086c1f0627cc63010969c6d6eead1f5ba121820eb5ae2175b15649761"
REPEAT = "6bd9cc419915370735eb8e8991cff18818c9af66e8c273cee3a838722cf25845"


def _filed(folder, row, seat):
    files = manifest(folder)
    check(commitment(files) == row["archived"], "Archive differs for "+seat)
    for name, digest in row["filed"].items():
        stored = name + ".txt" if name.endswith(".py") else name
        check(files.get(stored) == digest, "Submission differs for "+seat)
    check("feedback.md" in files, "Missing interview")
    code = (folder/"out/analysis.py.txt").read_text()
    check(row["imports"] == [k for k, module in (("wb", "ds_workbench"), ("py", "team_analysis"))
                             if module in code], "Toolkit in script differs")
    run = read(folder/"replay.json")
    check(run["exit"] == row["exit"] and not run["different"], "Replay differs")
    outputs = {k: v for k, v in row["filed"].items() if k != "out/brief.md"}
    check(all(outputs.get(k) == v for k, v in run["generated"].items()), "Output mismatch")
    check(set(outputs) - set(run["generated"]) == set(run["absent"]), "Missing output")
    stdout = (folder/"stdout.txt").read_text()
    if seat == "Q04":
        check("FileNotFoundError" in stdout and "vault/original.json" in stdout, "Lost failure")
        check("Successful IPython cells 4" in (folder/"restored.txt").read_text(), "Missing recovery")
    else:
        check("Successful IPython cells" in stdout, "Missing execution")
    if seat in {"R04", "R07"}:
        for name in run["absent"]:
            if "fingerprints" in name or "reference" in name:
                check((folder/name).read_text().strip() in stdout, "Fingerprint record differs")


def verify(data, *, repeat=False, archive=None):
    seats = EXTRA if repeat else SEATS
    inputs = read(HERE/"inputs.json")
    check(commitment(inputs) == INPUTS, "First inputs changed")
    check(commitment({"R"+k[1:]: v for k, v in inputs.items()}) == REPEAT, "Repeat inputs changed")
    check(set(data) == set(seats), "Missing session")
    check(sha256((HERE/"team_analysis.py").read_bytes()).hexdigest() ==
          "64a2481a90102c6ea6d51237b5df96b53a9d33a315d4dad78e304fa0ccd97a9d", "Changed comparator")
    choices = Counter()
    with TemporaryDirectory() as tmp:
        for seat, (task, model, order) in seats.items():
            row, key = data[seat], "Q"+seat[1:]
            check((row["task"], row["model"], row["first"]) == (task, model, order), "Changed allocation")
            check(row["issued"] == commitment(inputs[key]), "Wrong inputs")
            check(row["exit"] == int(seat == "Q04"), "Changed failure")
            check({"out/analysis.py", "out/brief.md"} <= row["filed"].keys(), "Missing submission")
            check(row["request"] and row["discovery"] in {"used", "looked", "skipped"}, "Missing feedback")
            used = {"workbench": ["wb"], "team": ["py"], "custom": [], "both": ["wb", "py"]}
            check(row["used"] in used and row["imports"] == used[row["used"]], "Review the tool classification")
            choices[row["used"]] += 1
            if archive:
                folder = archive/("follow-up" if repeat else "evidence")/seat
                _filed(folder, row, seat)
            if task != "migration" or archive:
                issued = prepare(Path(tmp)/seat, key, frozen=archive/"original" if archive else None)
                check(issued == inputs[key], "Regenerated files differ")
    return dict(choices=dict(choices), clean=sum(row["exit"] == 0 for row in data.values()))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("archive", nargs="?", type=Path)
    folder = cli.parse_args().archive
    for name in ("results", "repeat"):
        print(name, verify(read(HERE/(name+".json")), repeat=name == "repeat", archive=folder))
