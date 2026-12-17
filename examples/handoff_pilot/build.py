"""Prepare a fresh facilitator kit. Only the builder needs SciPy and DS Workbench."""
import argparse
import csv
from io import StringIO
import json
from pathlib import Path
import random
import shutil
import zipfile

import pandas as pd
from scipy.stats import ttest_ind

from ds_workbench import __version__, register_experiment, protocol_digest
from .desk import digest, write_csv, zip_packet
from .score import LOG_FIELDS, CRITERIA

HERE = Path(__file__).parent
VERSION = "0.3.0a2.dev0"
WHEEL = f"ds_workbench-{VERSION}-py3-none-any.whl"
TESTED = "735fcd86032bfbbd7587e511dc665431280495a1528bae5a5f3dd72f8b209033"
CASES = {
    "Ridge": (3106, "A colleague circulated a buyers-only estimate because Support suspected zero amounts "
              "were caused by lost tracking events. No investigation has cleared this concern."),
    "Harbor": (3104, "Operations reconciled the payment feed, including zero amounts. "
               "No alternative analysis or unresolved tracking concern was reported."),
}
# Each row gives the recipient's two trials, then whether the author sees them in reverse.
# Tool, case and recipient period occur in all eight combinations exactly once.
SEQUENCES = (
    (("Ridge", "Workbench"), ("Harbor", "Python"), False),
    (("Harbor", "Python"), ("Ridge", "Workbench"), False),
    (("Ridge", "Python"), ("Harbor", "Workbench"), True),
    (("Harbor", "Workbench"), ("Ridge", "Python"), True),
)


def csv_bytes(header, rows):
    stream = StringIO()
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(header)
    writer.writerows(rows)
    return stream.getvalue().encode()


def experiment(name):
    """Fixed fictional trials. Freeze the log before generating revenue."""
    rng = random.Random(CASES[name][0])
    arms = ["A", "B"] * 800
    rng.shuffle(arms)
    units = [f"{i:06}" for i in range(len(arms))]
    log = pd.DataFrame(dict(account=units, arm=arms))
    plan = register_experiment(log, experiment_id=name, assignment_snapshot="locked",
                               outcome_window="28 days", unit="account", treatment="arm", treated_value="B",
                               expected_units=len(arms), expected_treated_share=.5, outcome="revenue",
                               outcome_type="continuous", minimum_effect=1.25)
    rows = []
    for unit, arm in zip(units, arms):
        cents = 0 if rng.random() < .30 else rng.randint(400, 2000) + (300 if arm == "B" else 0)
        rows.append([unit, arm, f"{cents / 100:.2f}"])
    rng.shuffle(rows)
    treated, control = ([float(v) for _, a, v in rows if a == label] for label in "BA")
    lo, hi = ttest_ind(treated, control, equal_var=False).confidence_interval()
    if not (0 < lo < hi and (lo > 1.25 if name == "Ridge" else lo < 1.25 < hi)):
        raise ValueError("Recheck thresholds before using new fixtures")
    truth = dict(effect=round((sum(treated) - sum(control)) / 800, 8),
                 low=round(float(lo), 8), high=round(float(hi), 8))
    common = {"plan.json": (json.dumps(plan, indent=2) + "\n").encode(),
              "roster.csv": csv_bytes(["account", "arm"], zip(units, arms))}
    return common, protocol_digest(plan), rows, truth


def deliveries(name, rows, rng):
    """Produce three equally formatted exports with hidden, shuffled labels."""
    swap = [row.copy() for row in rows]
    other = next(r for r in swap if r[1] == swap[0][1] and r[2] != swap[0][2])
    swap[0][2], other[2] = other[2], swap[0][2]
    bad = [row.copy() for row in rows]
    if name == "Ridge":
        bad[1] = bad[0].copy()
        probes = [(rows[::-1], "order"), (swap, "values"), (bad, "invalid · duplicate and missing account")]
    else:
        other = next(r for r in bad if r[1] != bad[0][1])
        bad[0][1], other[1] = other[1], bad[0][1]
        probes = [(rows, "same"), (swap[::-1], "both"), (bad, "invalid · conflicting assignments")]
    rng.shuffle(probes)
    packet, key = {}, {}
    for label, (table, kind) in zip(("J", "K", "L"), probes):
        packet[label + ".csv"] = csv_bytes(["revenue", "arm", "account"],
                                           ((v + "0", a, u) for u, a, v in table))
        key[label] = kind
    return packet, key


def build(root, wheel, seed=47612, *, practice=False):
    if __version__ != VERSION or wheel.name != WHEEL or (not practice and digest(wheel.read_bytes()) != TESTED):
        raise ValueError("Use the tested development wheel and matching builder version")
    root.mkdir(exist_ok=False, parents=True)
    for folder in ("authors", "cards", "private", "custody", "intake", "reviews", "answers", "sealed"):
        (root / folder).mkdir()
    for method in ("Python", "Workbench"):
        shutil.copyfile(HERE / f"{method}.md", root / "cards" / f"{method}.md")
    for name in ("desk.py", "score.py", "FACILITATOR.md", "PROTOCOL.md",
                 "RUBRIC.md", "INVITE.txt", "INFORMATION.md", "setup.md"):
        shutil.copyfile(HERE / name, root / name)
    shutil.copyfile(wheel, root / WHEEL)
    rng = random.Random(seed)
    sequences = list(SEQUENCES)
    rng.shuffle(sequences)
    ids = rng.sample(range(100, 999), 16)
    schedule, trials = [], {}
    for pair, (one, two, reverse) in enumerate(sequences, 1):
        for period, (name, method) in enumerate((one, two), 1):
            ticket, mask = f"T{ids.pop()}", f"Q{ids.pop()}"
            author_period = 3 - period if reverse else period
            slot = dict(pair=f"D{pair}", ticket=ticket, method=method, case=name,
                        author_period=author_period, reviewer_period=period)
            schedule.append(slot)
            common, plan_pin, rows, truth = experiment(name)
            card = {"REFERENCE.md": (HERE / f"{method}.md").read_bytes()}
            task = (HERE / "AUTHOR.md").read_text().replace("{context}", CASES[name][1])
            author = {**common, **card, "TASK.md": task.encode(),
                      "original.csv": csv_bytes(["account", "arm", "revenue"], rows)}
            feeds, key = deliveries(name, rows, rng)
            review = {**common, **card, **feeds, "TASK.md": (HERE / "REVIEWER.md").read_bytes(),
                      "answer.txt": (HERE / "answer.txt").read_bytes()}
            for folder in ("custody", "intake", "answers"):
                (root / folder / ticket).mkdir()
            (root / "custody" / ticket / "plan.pin").write_text(plan_pin + "\n")
            zip_packet(root / "authors" / (ticket + ".zip"), author)
            zip_packet(root / "private" / (ticket + ".zip"), review)
            trials[ticket] = dict(**slot, blind=mask, expected=truth, feeds=key, context=CASES[name][1])
    write_csv(root / "schedule.csv", list(schedule[0]), schedule)
    page = (HERE / "START-HERE.html").read_text()
    if practice:
        page = page.replace("Facilitator only", "Practice only · local wheel")
    (root / "START-HERE.html").write_text(page.replace("/*SCHEDULE*/[]", json.dumps(schedule)))
    write_csv(root / "observations.csv", LOG_FIELDS, [dict(ticket=t) for t in trials])
    # Never include the working log in the static manifest.
    files = [p for p in root.rglob("*") if p.is_file() and p.name != "observations.csv"]
    manifest = dict(version=VERSION, seed=seed, practice=practice, criteria=CRITERIA, trials=trials,
                    files={p.relative_to(root).as_posix(): digest(p.read_bytes()) for p in sorted(files)})
    (root / "private/manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("wheel", type=Path)
    parser.add_argument("--seed", type=int, default=47612)
    parser.add_argument("--practice", action="store_true", help="Allow a locally rebuilt wheel for rehearsal only")
    args = parser.parse_args()
    build(args.destination, args.wheel, args.seed, practice=args.practice)
    with zipfile.ZipFile(str(args.destination) + ".zip", "x", zipfile.ZIP_DEFLATED) as z:
        for path in sorted(args.destination.rglob("*")):
            z.write(path, path.relative_to(args.destination.parent))


if __name__ == "__main__":
    main()
