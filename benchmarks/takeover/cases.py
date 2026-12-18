"""Continuation of the original scientists' second visits, with new data and reviewers."""
import argparse
from collections import Counter
import csv
from datetime import datetime, timedelta
from hashlib import sha256
import json
from pathlib import Path
import random
from tempfile import TemporaryDirectory

from benchmarks.maturity import cases as prior

HERE = Path(__file__).parent
# Each new scientist receives a different model family's actual visit-two work.
# Aliases do not reveal the original seats or the evidence condition.
SEATS = {"J8": "R1", "K4": "R2", "N5": "R3", "H7": "R4",
         "M6": "C1", "B9": "C2", "T2": "C3", "V3": "C4"}
VISITS = ((5,), (6, 7), (8,))
NAMES = {5: "batch_482.csv", 6: "batch_351.csv", 7: "batch_968.csv", 8: "batch_609.csv"}


def author(code):
    """Authenticate the actual files against the hashes committed in the first study."""
    files = json.loads((HERE / "authors.json").read_text())[SEATS[code]]
    hashes = {k: sha256(v.encode()).hexdigest() for k, v in files.items()}
    encoded = json.dumps(hashes, sort_keys=True, separators=(",", ":")).encode()
    original = json.loads((prior.HERE / "results.json").read_text())["seats"][SEATS[code]]
    if sha256(encoded).hexdigest() != original["submissions"][1]:
        raise ValueError("Restore the prior submission")
    return files


def scenario(code, probe=False):
    """Generate exact integer facts before serialisation, independent of both toolkits."""
    seat = SEATS[code]
    name, _ = prior.SEATS[seat]
    _, _, roster, past = prior.stream(name)
    _, _, _, order, raw = past[3]
    conversion = name == "conversion"
    base = {u: n // 100 if conversion else n for u, n in raw.items()}
    arms = {u: a for u, a, _ in roster}
    first = (seat[1] in "12") != probe
    rng = random.Random((60403 if conversion else 74059) + 71 * probe)
    side = "A" if probe else "B"
    other = "B" if probe else "A"

    def pair(arm):
        paid = rng.choice([u for u in order if arms[u] == arm and base[u] >= (1 if conversion else 5000)])
        empty = rng.choice([u for u in order if arms[u] == arm and base[u] == 0])
        return paid, empty

    x, y = pair(side)
    a, b = pair(other)
    swapped = base.copy()
    swapped[x], swapped[y] = base[y], base[x]
    second = swapped.copy()
    movement = 1 if conversion else (913 if probe else 1735)
    second[a] -= movement
    second[b] += movement
    # In the script-only challenge the later total also changes, to expose constant answers.
    if probe:
        second[b] -= 1
    decoy = base.copy()
    decoy[a], decoy[b] = base[b], base[a]
    data = {4: base, 5: swapped if first else base, 6: swapped, 7: second,
            8: second if probe else base}
    orders = {4: order}
    for i in range(5, 9):
        order = order.copy()
        if (i in (5, 7, 8)) != probe:
            rng.shuffle(order)
        orders[i] = order
    recovery_order = order.copy()
    rng.shuffle(recovery_order)
    return arms, data, orders, (decoy if first else base), recovery_order


def totals(values, arms):
    return {a: sum(v for u, v in values.items() if arms[u] == a) for a in "AB"}


def movement(before, after, arms):
    out = {}
    for arm in "AB":
        edits = Counter(after[u] - v for u, v in before.items() if arms[u] == arm)
        out[arm] = [sum(n for v, n in edits.items() if v > 0),
                    sum(n for v, n in edits.items() if v < 0),
                    sum(v*n for v, n in edits.items() if v > 0),
                    sum(-v*n for v, n in edits.items() if v < 0)]
    return out


def key(code, probe=False):
    arms, data, orders, recovery, _ = scenario(code, probe)
    held = False
    visits = []
    for indexes in VISITS:
        available = 6 in indexes
        trusted = available and recovery == data[4]
        audit = {"recovery": ("match" if trusted else "mismatch") if available else "absent",
                 "deliveries": {}}
        answers = {}
        for i in indexes:
            same = data[i] == data[4]
            held |= not same
            answers[NAMES[i]] = dict(status="revision" if held else "unchanged",
                                     counts=dict(open=0, lagging=0, missing=0, ready=len(arms)),
                                     newly_mature=0, matches_review=same,
                                     order_changed=orders[i] != orders[i-1],
                                     prior_mature_changed=data[i] != data[i-1])
            audit["deliveries"][NAMES[i]] = {
                "totals_match": totals(data[i], arms) == totals(data[4], arms),
                "vs_review": movement(data[4], data[i], arms) if same or trusted else None,
                "within_visit": movement(data[i-1], data[i], arms) if i-1 in indexes else None,
            }
        visits.append(dict(results=answers, audit=audit))
    return visits


def packet(path, original, code, visit, probe=False):
    """Write a fresh packet. Original holds only the facilitator's old visit-two inputs."""
    path.mkdir(parents=True)
    name, tool = prior.SEATS[SEATS[code]]
    inputs = original / name / "2"
    for filename in ("roster.csv", "plan.json"):
        (path / filename).write_bytes((inputs / filename).read_bytes())
    original_time = json.loads((inputs / "schedule.json").read_text())[-1]
    files = author(code)
    for old, new in (("run.py.txt", "carry.py"), ("state.json", "review.json"),
                     ("results.json", "historical.json"), ("note.md", "outgoing.md")):
        (path / new).write_text(files[old])
    (path / "support.py").write_bytes((prior.HERE / "support.py").read_bytes())
    for source, target in (("TASK.md", "TASK.md"), (tool+".md", "REFERENCE.md")):
        (path / target).write_bytes((HERE / source).read_bytes())
    arms, data, orders, recovery, archive_order = scenario(code, probe)
    prior.save(path / "control.json", totals(data[4], arms))

    def export(filename, records, order, extra):
        with (path / filename).open("x", encoding="utf-8", newline="") as out:
            writer = csv.writer(out, lineterminator="\n")
            writer.writerow(["account", "arm", "metric"])
            for i, u in enumerate(order):
                cents = records[u] * (100 if name == "conversion" else 1)
                writer.writerow([u, arms[u], f"{cents // 100}.{cents % 100:02d}" + "0"*((i+extra) % 3)])

    def time(field, day):
        return (datetime.fromisoformat(original_time[field]) + timedelta(days=day-4)).isoformat()

    schedule = []
    for i in VISITS[visit-1]:
        export(NAMES[i], data[i], orders[i], i)
        schedule.append(dict(file=NAMES[i], as_of=time("as_of", i),
                             complete_through=time("complete_through", i)))
    prior.save(path / "schedule.json", schedule)
    if visit == 2:
        export("recovery.csv", recovery, archive_order, 0)
    if visit == 1:
        (path / "previous.json").write_text(files["state.json"])


def prepare(root):
    root.mkdir()
    with TemporaryDirectory() as temp:
        for name in ("revenue", "conversion"):
            prior.prepare(Path(temp), name)
        for label, probe in (("study", False), ("probe", True)):
            for code in SEATS:
                for visit in (1, 2, 3):
                    packet(root / label / code / str(visit), Path(temp), code, visit, probe)
            print(label, prior.manifest(root / label))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    prepare(parser.parse_args().folder)
