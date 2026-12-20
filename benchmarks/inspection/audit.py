"""Verify the comparison and optionally its evidence archive, without executing submitted code."""
import argparse
import ast
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from .prepare import HERE, SEATS, commitment, manifest, prepare

CONTROLS = ("table", "eligible_through", "checks")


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
    if "controls" in result:
        attrs = {a.attr for a in ast.walk(tree) if isinstance(a, ast.Attribute)}
        check(result["controls"] == [k for k in CONTROLS if k in attrs], "Unexpected control")
    replay = json.loads((folder/"replay.json").read_bytes())
    check(replay["exit"] == result["exit"] and not replay["different"] and not replay["absent"],
          "Replay differs for "+seat)
    check(all(result["filed"].get(k) == v for k, v in replay["generated"].items()), "Output mismatch")
    if result["exit"] == 0:
        check("Successful IPython cells" in (folder/"stdout.txt").read_text(), "Missing execution")


def verify(archive=None, *, repeat=False):
    data = json.loads((HERE/("repeat.json" if repeat else "results.json")).read_bytes())
    inputs = json.loads((HERE/"inputs.json").read_bytes())
    plan = (HERE/"PLAN.md").read_text()
    check(commitment(inputs) in plan, "Inputs differ from plan")
    for src in [HERE/"team_checks.py", HERE.parent/"first_use/team_analysis.py", HERE.parent/"pandas_choice/team_pandas.py"]:
        check(sha256(src.read_bytes()).hexdigest() in plan, "Changed comparator")
    seats = ({"R"+k[1:]: k for k in SEATS if k.startswith("V")} if repeat else {k: k for k in SEATS})
    check(set(data) == set(seats) and set(inputs) == set(SEATS), "Missing session")
    counts = {k: Counter() for k in ("R" if repeat else "IV")}
    if archive:
        name, version = ("REPEAT.md", "dev12") if repeat else ("PLAN.md", "dev11")
        wheel = archive/"tested-builds"/f"ds_workbench-0.5.0.{version}-py3-none-any.whl"
        check(sha256(wheel.read_bytes()).hexdigest() in (HERE/name).read_text(), "Changed wheel")
    with TemporaryDirectory() as tmp:
        for seat, original in seats.items():
            task, model, order = SEATS[original]
            row, root = data[seat], Path(tmp)/seat
            check((row["task"], row["model"], row["first"]) == (task, model, order), "Changed allocation")
            check(prepare(root, original) == inputs[original] and row["issued"] == commitment(inputs[original]),
                  "Changed desk")
            check(set(row["filed"]) == {"out/analysis.py", "out/brief.md"}, "Check submission")
            check(row["request"] and row["discovery"], "Missing interview summary")
            check(row["used"] in {"custom", "team", "workbench", "both"}, "Unknown classification")
            totals = counts[seat[0]]
            totals[row["used"]] += 1
            totals["explain"] += row["explain"]
            totals["replayed"] += row["exit"] == 0
            totals["intact"] += row["intact"]
            if repeat:
                check(set(row["controls"]) <= set(CONTROLS), "Unknown control")
                for key in CONTROLS:
                    totals[key] += key in row["controls"]
            if archive:
                _filed(archive, seat, row, root)
    return {k: dict(v) for k, v in counts.items()}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("archive", nargs="?", type=Path)
    folder = cli.parse_args().archive
    print(verify(folder))
    print(verify(folder, repeat=True))
