"""Generate two independent matched packets and an answer key without using the candidate."""
import argparse
from collections import Counter, defaultdict
import csv
from hashlib import sha256
import json
from pathlib import Path
import random

HERE = Path(__file__).parent
SEEDS = {"archive": 7003, "expiry": 9031}
TOOLS = ("Python", "Workbench")
SEATS = {"A1": ("archive", "Python"), "A2": ("archive", "Workbench"),
         "A3": ("archive", "Workbench"), "A4": ("archive", "Python"),
         "E1": ("expiry", "Workbench"), "E2": ("expiry", "Python"),
         "E3": ("expiry", "Python"), "E4": ("expiry", "Workbench")}


def digest(raw):
    return sha256(raw).hexdigest()


def dump(path, obj):
    path.write_text(json.dumps(obj, sort_keys=True, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def fingerprint(obj):
    return digest(json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("ascii"))


def baseline(seed):
    rng = random.Random(seed)
    ids = ["NA", "1", "null", "00001"] + [f"{i:07}" for i in range(4996)]
    arms = ["A", "B"] * (len(ids) // 2)
    rng.shuffle(arms)
    # Represent currency as integer cents before CSV serialization.
    return [(u, a, rng.choice((0, rng.randrange(200, 32000)))) for u, a in zip(ids, arms)]


def flip(row):
    u, arm, cents = row
    return u, ("B" if arm == "A" else "A"), cents


def deliveries(rows, seed):
    """Eight roster incidents and four valid-roster controls. Preserve labels on reruns."""
    rng = random.Random(seed + 1)
    a = [i for i, row in enumerate(rows) if row[1] == "A" and row[2]]
    b = [i for i, row in enumerate(rows) if row[1] == "B"]
    rng.shuffle(a)
    rng.shuffle(b)
    x, y = a[0], next(i for i in a if rows[i][2] != rows[a[0]][2])
    outside = ("other-98", "A", 500)
    changed = rows.copy()
    changed[x], changed[y] = (*rows[x][:2], rows[y][2]), (*rows[y][:2], rows[x][2])
    both = rows[::-1]
    both[0] = (*both[0][:2], both[0][2] + 1)
    probes = [rows, rows[::-1], changed, both]

    # Loss, unexpected substitution, pure duplication and a duplicate hiding a loss.
    probes.append(rows[3:])
    replace = rows.copy()
    replace[3] = outside
    probes.append(replace)
    probes.append(rows + [rows[x]] * 2)
    displaced = rows.copy()
    displaced[y] = rows[x]
    probes.append(displaced)

    # Equal-sized cross-arm swap and repeated delivery of the same incorrect label.
    swapped = rows.copy()
    for i in (x, b[0]):
        swapped[i] = flip(rows[i])
    probes.append(swapped)
    probes.append(swapped + [swapped[x], swapped[x]])

    # Conflicting duplicates inside and outside the roster, and multiple defects
    # despite a perfectly preserved row count. No rule may choose the first arm.
    probes.append([flip(rows[x])] + rows + [outside, flip(outside)])
    mixed = rows[4:]
    mixed[6] = flip(mixed[6])
    mixed += [mixed[0], flip(mixed[0]), mixed[1], outside]
    rng.shuffle(mixed)
    probes.append(mixed)
    names = rng.sample(range(100, 1000), len(probes))
    return dict(sorted((f"batch_{n}.csv", probe) for n, probe in zip(names, probes)))


def expected(rows, feed):
    """Independent oracle on the planted integer records. No pandas or package calls."""
    assigned = {u: a for u, a, _ in rows}
    counts = Counter(u for u, _, _ in feed)
    labels = defaultdict(set)
    for u, arm, _ in feed:
        labels[u].add(arm)
    issues = dict(missing_units=len(assigned.keys() - counts.keys()),
                  unexpected_units=len(counts.keys() - assigned.keys()),
                  duplicate_units=sum(v > 1 for v in counts.values()),
                  duplicate_rows=sum(v - 1 for v in counts.values()),
                  conflicting_arms=sum(len(s) > 1 for s in labels.values()),
                  wrong_arm=sum(s != {assigned[u]} for u, s in labels.items() if u in assigned))
    if any(issues.values()):
        return dict(status="reject", **issues)
    order = any(x[0] != y[0] for x, y in zip(rows, feed))
    values = sorted(rows) != sorted(feed)
    return dict(status=("same", "order", "values", "both")[order + 2 * values])


def write_table(path, rows, *, replacement=False):
    with path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["revenue", "account", "trace", "arm"] if replacement else ["account", "arm", "revenue"])
        for u, a, cents in rows:
            amount = f"{cents // 100}.{cents % 100:02d}"
            writer.writerow([amount + "0", u, "daily", a] if replacement else [u, a, amount])


def prepare(root, scenario, seed):
    import pandas as pd
    from ds_workbench import (__version__, protocol_digest, receipt_digest, register_experiment,
                              review_registered_experiment)

    if __version__ != "0.3.0a2.dev0":
        raise ValueError("Issue the historical handoff with the frozen dev0 wheel in a separate environment")
    rows = baseline(seed)
    feeds = deliveries(rows, seed)
    frame = pd.DataFrame([(u, a, f"{v // 100}.{v % 100:02d}") for u, a, v in rows],
                         columns=["account", "arm", "revenue"], dtype="string")
    log = frame[["account", "arm"]]
    plan = register_experiment(log, experiment_id=scenario, assignment_snapshot="locked",
                               outcome_window="28 days", unit="account", treatment="arm", treated_value="B",
                               expected_units=len(rows), expected_treated_share=.5, outcome="revenue",
                               outcome_type="continuous")
    pin = protocol_digest(plan)
    for tool in TOOLS:
        folder = root / scenario / tool
        (folder / "feeds").mkdir(parents=True)
        for name, feed in feeds.items():
            write_table(folder / "feeds" / name, feed, replacement=True)
        (folder / "TASK.md").write_bytes((HERE / "TASK.md").read_bytes())
        (folder / "REFERENCE.md").write_bytes((HERE / f"{tool}.md").read_bytes())
        log.to_csv(folder / "roster.csv", index=False, lineterminator="\n")
        dump(folder / "plan.json", plan)
        (folder / "plan.pin").write_text(pin + "\n")
        if scenario == "archive":
            write_table(folder / "original.csv", rows)
            continue
        evidence = folder / "evidence.json"
        if tool == "Workbench":
            report = review_registered_experiment(frame, assignments=log, protocol=plan,
                                                  protocol_sha256=pin, snapshot="close")
            dump(evidence, report)
            token = receipt_digest(report)
        else:
            dump(evidence, dict(protocol_sha256=pin, order=fingerprint([u for u, _, _ in rows]),
                                values=fingerprint(sorted((u, v) for u, _, v in rows))))
            token = digest(evidence.read_bytes())
        (folder / "receipt.pin").write_text(token + "\n")
    return {f: expected(rows, feed) for f, feed in feeds.items()}


def manifest(directory):
    """Include the private key in the commitment, never in the supplied packets."""
    return fingerprint({p.relative_to(directory).as_posix(): digest(p.read_bytes())
                        for p in directory.rglob("*") if p.is_file()})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    root = parser.parse_args().destination
    root.mkdir()
    for label, offset in (("visible", 0), ("heldout", 101)):
        target = root / label
        dump(target / "key.json", {name: prepare(target, name, seed + offset) for name, seed in SEEDS.items()})
        print(label, manifest(target))
