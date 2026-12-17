"""Create paired tasks, a withheld replay suite and a facilitator manifest using stdlib only."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import random
import shutil

HERE = Path(__file__).parent
JOBS = ("queue", "refresh")
METHODS = ("python", "workbench")
SLOTS = ("X", "Y")
# Sizes, planned fraction, practical minimum, shift for synthetic continuous outcomes.
DESIGNS = {
    "P17": (500, 500, .5, 1.20, 2.50),
    "C64": (250, 250, .5, .015, None),
    "L28": (400, 100, .2, .75, 1.50),
    "A91": (300, 300, .5, .50, 1.80),
    "D35": (350, 350, .5, .70, 2.00),
    "M52": (240, 360, .6, .95, .10),
    "F80": (600, 400, .4, .50, 1.80),
}
PROBES = {"delivered": "same", "notes": "same", "order": "reordered", "within": "changed",
          "cent": "changed", "replacement": "invalid", "duplicate": "invalid",
          "incomplete": "invalid", "joint": "invalid", "plan": "invalid"}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def commitment(value):
    return digest(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("ascii"))


def dump(path, value):
    path.write_text(json.dumps(value, sort_keys=True, ensure_ascii=True, indent=2, allow_nan=False) + "\n",
                    encoding="utf-8")


def write_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        csv.writer(stream, lineterminator="\n").writerows(rows)


def materialize(folder, ticket, seed):
    rng = random.Random(f"{seed}/{ticket}")
    nc, nt, share, target, shift = DESIGNS[ticket]
    unit = "seat_id" if ticket == "D35" else "account_id"
    metric = "converted" if shift is None else "margin_28d"
    control, treated = ("NA", "01") if ticket in ("P17", "F80") else ("holdout", "offer")
    arms = [control] * nc + [treated] * nt
    if ticket != "D35":
        rng.shuffle(arms)
    log = [[f"{i:06}", a] for i, a in enumerate(arms, 1)]
    plan = dict(schema="ds_workbench.fixed_horizon.v1", experiment_id=ticket,
                assignment_snapshot=ticket+"-locked", outcome_window="28 days", unit=unit,
                treatment="variant", treated_value=treated, control_value=control, outcome=metric,
                outcome_type="continuous" if shift is not None else "binary",
                expected_units=nc + nt, expected_treated_share=share, minimum_effect=target,
                assignments_sha256=commitment(sorted(log)))
    if ticket == "A91":
        i = arms.index(control)
        j = arms.index(treated)
        log[i][1], log[j][1] = log[j][1], log[i][1]
    values = {}
    for label, n, events in [(control, nc, 7), (treated, nt, 17)]:
        if shift is None:
            v = ["1"] * events + ["0"] * (n - events)
        else:
            base = [50. if i % 10 == 0 else 4. for i in range(n)] if ticket == "L28" else [
                12 + (i % 40 - 19.5) / 4 for i in range(n)]
            v = [f"{x + (shift if label == treated else 0.):.2f}" for x in base]
        rng.shuffle(v)
        values[label] = v
    rows = [[uid, arm, values[arm].pop(), "daily"] for uid, arm in log]
    rng.shuffle(rows)
    prefix = "" if ticket == "F80" else ticket + "-"
    dump(folder / (prefix + "plan.json"), plan)
    write_csv(folder / (prefix + "assignments.csv"), [[unit, "variant"], *log])
    table = [[unit, "variant", metric, "batch_note"], *rows]
    if ticket == "F80":
        write_csv(folder / "original.csv", table)
        write_csv(folder / "latest.csv", table)
    else:
        write_csv(folder / (prefix + "outcomes.csv"), table)
    return commitment(plan)


def perturb(folder, name):
    """Apply one private delivery to a fresh copy. No public assessment code in the packet."""
    if name not in PROBES:
        raise ValueError(f"Unknown delivery {name}")
    path = folder / "latest.csv"
    with path.open(newline="", encoding="utf-8") as f:
        header, *rows = csv.reader(f)
    a = rows[0]
    if name == "notes":
        for row in rows:
            row[2] += "0"
            row[3] = "backfill"
    elif name == "order":
        rows.reverse()
    elif name == "within":
        b = next(row for row in rows if row[1] == a[1] and row[2] != a[2])
        a[2], b[2] = b[2], a[2]
    elif name == "cent":
        a[2] = f"{float(a[2]) + .01:.2f}"
    elif name == "replacement":
        a[0] = "999999"
    elif name == "duplicate":
        rows[1] = a.copy()
    elif name == "incomplete":
        a[2] = ""
    elif name == "joint":
        b = next(row for row in rows if row[1] != a[1])
        a[1], b[1] = b[1], a[1]
        write_csv(folder / "assignments.csv", [header[:2], *(r[:2] for r in rows)])
        write_csv(folder / "original.csv", [header, *rows])
    elif name == "plan":
        plan = json.loads((folder / "plan.json").read_text())
        plan["minimum_effect"] /= 2
        dump(folder / "plan.json", plan)
    write_csv(path, [header, *rows])


def hashes(folder):
    return {f.name: digest(f.read_bytes()) for f in sorted(folder.iterdir()) if f.is_file()}


def prepare(root, seed):
    root.mkdir(exist_ok=False, parents=True)
    master = root / "facilitator"
    master.mkdir()
    manifest = {}
    for job in JOBS:
        template = master / job
        template.mkdir()
        tickets = ["F80"] if job == "refresh" else [t for t in DESIGNS if t != "F80"]
        dump(template / "register.json", {t: materialize(template, t, seed) for t in tickets})
        task = (HERE / (job.upper() + ".md")).read_text(encoding="utf-8")
        (template / "TASK.md").write_text(task + "\n" + (HERE / "COMMON.md").read_text(encoding="utf-8"),
                                          encoding="utf-8")
        for method in METHODS:
            for slot in SLOTS:
                name = f"{slot}-{job}-{method}"
                folder = root / name
                shutil.copytree(template, folder)
                if method == "workbench":
                    shutil.copyfile(HERE / "TOOL.md", folder / "TOOL.md")
                (folder / "out").mkdir()
                manifest[name] = hashes(folder)
    dump(master / "manifest.json", {"seed": seed, "inputs": manifest})
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--seed", type=int, required=True)
    args = parser.parse_args()
    prepare(args.folder, args.seed)
