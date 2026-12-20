"""Verify the comparison and optionally its evidence archive, without executing submitted code."""
import argparse
import ast
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from .prepare import HERE, SEATS, commitment, manifest, prepare


def check(ok, message):
    if not ok:
        raise ValueError(message)


def _filed(archive, seat, result, root):
    folder = archive/"evidence"/seat
    files = manifest(folder)
    check(result["archived"] == commitment(files), "Changed archive for "+seat)
    check(files.get("out/analysis.py.txt") == result["filed"]["out/analysis.py"], "Changed script")
    check(files.get("out/brief.md") == result["filed"]["out/brief.md"], "Changed brief")
    check((folder/"feedback.md").read_text().strip(), "Missing interview")
    code = (folder/"out/analysis.py.txt").read_text()
    check(result["intact"] == code.startswith((root/"starter.py").read_text()), "Changed inherited cells")
    tree = ast.parse(code)
    modules = {a.name for node in ast.walk(tree) if isinstance(node, ast.Import) for a in node.names}
    modules.update(node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom))
    imports = [k for k, module in (("wb", "ds_workbench"), ("py", "team_checks")) if module in modules]
    check(imports == result["imports"], "Inspect the imports again")
    methods = [getattr(a.func, "attr", "") for a in ast.walk(tree) if isinstance(a, ast.Call)]
    check(("explain" in methods) == result["explain"], "Unexpected explanation call")
    replay = json.loads((folder/"replay.json").read_bytes())
    check(replay["exit"] == result["exit"] and not replay["different"] and not replay["absent"],
          "Replay differs for "+seat)
    check(all(result["filed"].get(k) == v for k, v in replay["generated"].items()), "Output mismatch")
    if result["exit"] == 0:
        check("Successful IPython cells" in (folder/"stdout.txt").read_text(), "Missing execution")


def verify(archive=None):
    data = json.loads((HERE/"results.json").read_bytes())
    inputs = json.loads((HERE/"inputs.json").read_bytes())
    plan = (HERE/"PLAN.md").read_text()
    check(commitment(inputs) in plan, "Inputs differ from plan")
    for src in [HERE/"team_checks.py", HERE.parent/"first_use/team_analysis.py", HERE.parent/"pandas_choice/team_pandas.py"]:
        check(sha256(src.read_bytes()).hexdigest() in plan, "Changed comparator")
    check(set(data) == set(inputs) == set(SEATS), "Missing session")
    counts = {"I": Counter(), "V": Counter()}
    with TemporaryDirectory() as tmp:
        for seat, (task, model, order) in SEATS.items():
            row, root = data[seat], Path(tmp)/seat
            check((row["task"], row["model"], row["first"]) == (task, model, order), "Changed allocation")
            check(prepare(root, seat) == inputs[seat] and row["issued"] == commitment(inputs[seat]), "Changed desk")
            check(set(row["filed"]) == {"out/analysis.py", "out/brief.md"}, "Check submission")
            check(row["request"] and row["discovery"], "Missing interview summary")
            check(row["used"] in {"custom", "team", "workbench", "both"}, "Unknown classification")
            totals = counts[seat[0]]
            totals[row["used"]] += 1
            totals["explain"] += row["explain"]
            totals["replayed"] += row["exit"] == 0
            totals["intact"] += row["intact"]
            if archive:
                _filed(archive, seat, row, root)
    return {k: dict(v) for k, v in counts.items()}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("archive", nargs="?", type=Path)
    print(verify(cli.parse_args().archive))
