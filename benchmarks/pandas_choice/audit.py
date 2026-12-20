"""Verify the synthetic task and evidence manifests without executing any participant program."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from . import followup, prepare

HERE = prepare.HERE


def check(ok, message):
    if not ok:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_bytes())


def _archived(folder, seat, result, issued):
    files = prepare.manifest(folder)
    check(result["archived"] == prepare.commitment(files), "Changed archive for "+seat)
    for name, digest in result["filed"].items():
        stored = name + ".txt" if name.endswith(".py") else name
        check(files.get(stored) == digest, "Changed submission for "+seat)
    check((folder/"feedback.md").read_text().strip(), "Missing interview")
    code = (folder/"out/analysis.py.txt").read_text()
    check(code.startswith((issued/"starter.py").read_text()), "Changed inherited cells")
    check(result["imports"] == [k for k, module in (("wb", "ds_workbench"), ("py", "team_pandas"))
                                if module in code], "Toolkit in script differs")
    replay = read(folder/"replay.json")
    check(replay["exit"] == result["exit"] and not replay["different"] and not replay["absent"],
          "Replay differs for "+seat)
    check(all(result["filed"].get(k) == v for k, v in replay["generated"].items()), "Output mismatch")
    check(set(result["filed"])-set(replay["generated"]) <= {"out/brief.md"}, "Missing output")
    check("Successful IPython cells" in (folder/"stdout.txt").read_text(), "Missing execution")
    if result["probes"] is not None:
        check(read(folder/"probes.json") == result["probes"], "Changed probe results")


def verify(*, repeat=False, archive=None):
    seats, build = (followup.EXTRA, followup.repeat) if repeat else (prepare.SEATS, prepare.prepare)
    inputs = read(HERE/("extra.json" if repeat else "inputs.json"))
    data = read(HERE/("repeat.json" if repeat else "results.json"))
    plan = (HERE/("FOLLOWUP.md" if repeat else "PLAN.md")).read_text()
    check(prepare.commitment(inputs) in plan, "Inputs differ from plan")
    check(sha256((HERE/"team_pandas.py").read_bytes()).hexdigest() in (HERE/"PLAN.md").read_text(),
          "Comparator changed")
    check(set(data) == set(inputs) == set(seats), "Missing session")
    choices = Counter()
    with TemporaryDirectory() as tmp:
        for seat, (task, model, order) in seats.items():
            row, root = data[seat], Path(tmp)/seat
            check((row["task"], row["model"], row["first"]) == (task, model, order), "Changed allocation")
            check(build(root, seat) == inputs[seat] and row["issued"] == prepare.commitment(inputs[seat]),
                  "Changed desk")
            check(row["exit"] == 0 and {"out/analysis.py", "out/brief.md"} <= row["filed"].keys(), "Missing work")
            check(row["request"] and row["discovery"], "Missing interview summary")
            imports = {"workbench": ["wb"], "team": ["py"], "custom": [], "both": ["wb", "py"]}
            check(imports[row["used"]] == row["imports"], "Inspect actual calls before classification")
            choices[row["used"]] += 1
            if archive:
                folder = archive/("follow-up" if repeat else "evidence")/seat
                _archived(folder, seat, row, root)
    return dict(choices=dict(choices), completed=len(data))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("archive", nargs="?", type=Path)
    folder = cli.parse_args().archive
    for repeat in (False, True):
        print("Examples" if repeat else "First group", verify(repeat=repeat, archive=folder))
