"""Generate independent CSV inputs. Standard library only, no product or reference code."""
import argparse
import csv
from hashlib import sha256
from pathlib import Path
import random

SEEDS = {"screen": 901787, "confirm": 489901}


def write_csv(path, fields, rows):
    with path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(fields)
        writer.writerows(rows)


def fingerprint(root):
    h = sha256()
    for path in sorted(root.glob("*.csv")):
        h.update(path.name.encode() + b"\0" + sha256(path.read_bytes()).digest())
    return h.hexdigest()


def generate(root, seed):
    """Two independent draws from all prespecified families. IDs do not name the case."""
    root.mkdir(parents=True, exist_ok=False)
    rng = random.Random(seed)
    plans, frozen, logs, extracts = [], [], [], []

    def continuous(n, scale=1, shift=0):
        # Variation on the grid avoids CSV round-trip noise in the translation test.
        return [shift + scale * rng.randint(-16, 16) / 8 for _ in range(n)]

    def events(n, k):
        return [1] * k + [0] * (n - k)

    def case(control, treatment, *, kind="continuous", threshold=.2, split=None, fault=None):
        ident = f"X{rng.getrandbits(52):013x}"
        n, m = len(control), len(treatment)
        # Text and leading zeroes, non-default direction, independent row and log orders.
        a, b = rng.choice([("A", "B"), ("on", "off"), ("01", "00"), ("X", "NA")])
        ids = [f"{i:06}" for i in range(n + m)]
        rng.shuffle(ids)
        rows = [[ident, uid, a if i < n else b, y]
                for i, (uid, y) in enumerate(zip(ids, control + treatment))]
        original = [row[:3] for row in rows]
        current = [row.copy() for row in original]
        plans.append((ident, kind, a, b, n + m, split if split is not None else m / (m + n), threshold))
        if fault == "joint":
            for i in [0, n]:
                current[i][2] = rows[i][2] = a if i == n else b
        if fault == "swap":
            rows[1][2], rows[n][2] = b, a
        if fault == "replace":
            rows[n + 1][1] = "0000000"
        if fault == "lost":
            rows.pop()
        if fault == "duplicate":
            rows[-1][1] = rows[0][1]
        if fault == "duplicate_log":
            current[-1][1] = current[0][1]
        if fault == "unknown":
            rows[n + 1][2] = "neither"
        if fault == "missing":
            rows[0][-1] = rows[n][-1] = ""
        if fault == "invalid":
            rows[0][-1] = 2
        rng.shuffle(original)
        rng.shuffle(current)
        rng.shuffle(rows)
        frozen.extend(original)
        logs.extend(current)
        extracts.extend(rows)

    # Means. Include a shift that must leave the estimand and its uncertainty unchanged.
    x, y = continuous(63), continuous(81, shift=.5)
    case(x, y)
    case([v + 2**40 for v in x], [v + 2**40 for v in y])
    case(continuous(30), continuous(97, 3))
    case(continuous(77, 3), continuous(19, .5, -2))
    case(continuous(90), continuous(90, shift=1.5))
    case(continuous(73, shift=1), continuous(41, shift=-1))
    case(continuous(6), continuous(3))
    case(continuous(57, 1 / 1024), continuous(40, 1 / 1024, .001953125), threshold=.001)
    case(continuous(45), [1] * 38)
    case([round(rng.expovariate(1), 4) for _ in range(90)],
         [round(rng.expovariate(.7), 4) for _ in range(101)])
    case(continuous(101) + [140], continuous(128) + [165])
    case([3] * 14, [4] * 18)

    # Binary data. Include Fisher/interval disagreement and both boundaries.
    for n, i, m, j in [(12, 0, 12, 4), (30, 0, 90, 0), (12, 12, 13, 13),
                       (43, 1, 120, 2), (25, 1, 32, 24), (71, 65, 36, 10),
                       (20, 0, 21, 21), (18, 18, 13, 0), (25, 10, 50, 20),
                       (3, 0, 5, 2), (80, 28, 120, 60), (54, 2, 60, 9)]:
        case(events(n, i), events(m, j), kind="binary", threshold=.05)

    for fault in ("joint", "swap", "replace", "lost", "duplicate", "duplicate_log", "unknown", "missing"):
        case(continuous(62), continuous(62, shift=3), fault=fault)
    case(events(41, 12), events(37, 25), kind="binary", fault="invalid")
    case(continuous(72), continuous(28, shift=3), split=.5)
    case(continuous(15), continuous(3), split=.02)
    case(continuous(40), continuous(60), split=.5)
    assert len(plans) == len({row[0] for row in plans}) == 36
    write_csv(root / "design.csv", ["id", "kind", "control", "treated", "units", "share", "minimum"], sorted(plans))
    fields = ["id", "unit", "arm"]
    for filename, rows in (("original", frozen), ("current", logs), ("outcomes", extracts)):
        rows.sort(key=lambda row: row[0])
        write_csv(root / (filename + ".csv"), fields + (["metric"] if filename == "outcomes" else []), rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("seed", type=int)
    args = parser.parse_args()
    generate(args.directory, args.seed)
    print(fingerprint(args.directory))
