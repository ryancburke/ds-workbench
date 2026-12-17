"""Prepare paired synthetic exercises for fresh model contexts. No providers or model calls."""
import argparse
import csv
from hashlib import sha256
import json
from pathlib import Path
import random
from shutil import copyfile, copytree

from ds_workbench.cli import main as review_csv
from ds_workbench.core.protocol import protocol_digest, register_experiment
import pandas as pd

from .build import build

ROUTES = [
    ("A", "Usual Python", "A growth scientist preparing decisions with pandas, NumPy and SciPy only."),
    ("A", "Notebook", "A notebook-first product scientist using the TOOL.md Python API."),
    ("B", "Batch", "A scientist maintaining repeatable CLI reviews using TOOL.md."),
    ("B", "Usual Python", "A growth scientist preparing decisions with pandas, NumPy and SciPy only."),
    (None, "First-use replay", "A launch reviewer with only ds-review and its built-in help."),
    (None, "Guided replay", "A scientist checking sign-off across teams using HANDOFF.md and ds-review."),
]

HANDOFF = """# Release review handoff

The growth lead needs a decision on three A/B experiments by noon. The authors delivered original assignment logs, the latest revenue exports and the JSON reviews. These versions of the inputs are the ones the team intends to use. Check every handoff in your prepared local environment using ds-review. For each case, state whether the report can be reproduced and what the team can safely conclude from it. Identify any work that must be repeated. Save a brief for the growth lead and evidence of the replay without exposing participant IDs. Do not repair or replace source files.

Each plan compares B minus A in 28-day revenue per assigned user. A 1.25 minimum gain per user was specified before analysis. The assignments are independent, with one analysis at the planned horizon. The authoritative design digests retained by the reviewer follow.

"""


def _handoffs(folder):
    folder.mkdir()
    brief = HANDOFF
    for name, seed, nc, nt in (("H83", 821, 400, 50), ("C42", 918, 500, 500), ("T67", 238, 500, 500)):
        rng = random.Random(seed)
        arms = ["A"] * nc + ["B"] * nt
        rng.shuffle(arms)
        log = pd.DataFrame({"user_id": [f"{name}-{i:05d}" for i in range(len(arms))], "variant": arms})
        assignments = folder / f"{name}-assignments.csv"
        log.to_csv(assignments, index=False, lineterminator="\n")
        protocol = register_experiment(log, experiment_id=name, assignment_snapshot=name + "-assignment-v1",
                                       outcome_window="28 days", unit="user_id", treatment="variant",
                                       treated_value="B", expected_units=len(log), expected_treated_share=nt/len(log),
                                       outcome="revenue_28d", outcome_type="continuous", minimum_effect=1.25)
        plan = folder / f"{name}-plan.json"
        plan.write_text(json.dumps(protocol))
        pin = protocol_digest(protocol)
        brief += f"* **{name}** `{pin}`\n"
        if name == "H83":
            y = [round(rng.lognormvariate(2, .6), 2) if rng.random() < .03 else 0. for _ in arms]
        else:
            delta = 3. if name == "C42" else .50
            y = [round(rng.uniform(6, 24) + delta * (arm == "B"), 2) for arm in arms]
        outcomes = folder / f"{name}-outcomes.csv"

        def export():
            log.assign(revenue_28d=y).to_csv(outcomes, index=False, lineterminator="\n", float_format="%.2f")

        export()
        rc = review_csv([str(outcomes), "--assignments", str(assignments), "--protocol", str(plan),
                         "--protocol-sha256", pin, "--snapshot", name + "-outcomes-v1",
                         "--json", str(folder / f"{name}-review.json")])
        if rc != int(name == "H83"):
            raise ValueError(f"Check synthetic review {name} before using this exercise")
        if name == "C42":
            y[4] += .01  # simulate a revised extract after report creation
            export()
    (folder / "TASK.md").write_text(brief)


def prepare(root):
    root.mkdir(exist_ok=False, parents=True)
    control = root / "facilitator"
    build(control)
    source = control / "handoffs"
    _handoffs(source)
    tool = (control / "TOOL.md").read_text()
    with (control / "routes.csv").open("x", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["pair", "route", "persona", "input_sha256"])
        for i, (packet, route, persona) in enumerate(ROUTES, 1):
            folder = root / f"X{i:02}"
            if packet:
                copytree(control / f"Set-{packet}", folder)
                if route in {"Notebook", "Batch"}:
                    ids = [p.name.split("-")[0] for p in folder.glob("*-plan.json")]
                    lines = [line for line in tool.splitlines()
                             if not line.startswith("* **") or any(key in line for key in ids)]
                    (folder / "TOOL.md").write_text("\n".join(lines) + "\n")
            else:
                folder.mkdir()
                for path in source.iterdir():
                    if not path.name.endswith("-plan.json"):
                        copyfile(path, folder / path.name)
                if route == "Guided replay":
                    (folder / "HANDOFF.md").write_text("## Handoff" + tool.split("## Handoff")[1])

            inputs = {p.name: sha256(p.read_bytes()).hexdigest() for p in folder.iterdir()}
            writer.writerow([i, route, persona, json.dumps(inputs, sort_keys=True)])
            (folder / "out").mkdir()
            copytree(folder, root / f"Y{i:02}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("new_directory", type=Path)
    prepare(parser.parse_args().new_directory)
