"""Prepare offline packets from three checksum-pinned public CSVs. Never run submissions."""
import argparse
import csv
from decimal import Decimal
import hashlib
import io
import json
from pathlib import Path
import re
import shutil

HERE = Path(__file__).parent
SOURCES = json.loads((HERE / "sources.json").read_text())
ROLES = {"P": "PORTFOLIO", "A": "AUTHOR", "I": "INVESTIGATOR"}
PAIRS = {"I1": "A2", "I2": "A1", "I3": "A4", "I4": "A3"}
KEY = {"F1": "same", "F2": "values", "F3": "same", "F4": "invalid", "F5": "order",
       "F6": "both", "F7": "invalid", "F8": "invalid", "F9": "values"}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def pin(value):
    return sha(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("ascii"))


def source(raw, name):
    spec = SOURCES[name]
    data = (raw / f"{name}.csv").read_bytes()
    if sha(data) != spec["sha256"]:
        raise ValueError(f"{name} source digest mismatch")
    rows = list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"), newline="")))
    if len(rows) != spec["rows"]:
        raise ValueError(f"{name} row count mismatch")
    return rows


def write(path, fields, rows):
    with path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(fields)
        writer.writerows(rows)


def packet(root, code):
    dest = root / code
    dest.mkdir()
    (dest / "out").mkdir()
    shutil.copyfile(HERE / (ROLES[code[0]] + ".md"), dest / "TASK.md")
    if code[1] in "34":
        shutil.copyfile(HERE.parents[1] / "docs/EXPERIMENTS.md", dest / "EXPERIMENTS.md")
    return dest


def initial(raw, root):
    retail, appeals, callbacks = (source(raw, name) for name in ("hillstrom", "rondeau", "resume"))
    root.mkdir()
    labels = {"Womens E-Mail": "womens", "Mens E-Mail": "mens", "No E-Mail": "none"}
    base = [[f"{i:06}", labels[r["segment"]], r["spend"]] for i, r in enumerate(retail, 1)
            if r["segment"] != "Mens E-Mail"]
    roster = [r[:2] for r in base]
    plan = dict(schema="ds_workbench.fixed_horizon.v1", experiment_id="exercise",
                assignment_snapshot="public-extract", outcome_window="two weeks",
                unit="customer", treatment="arm", treated_value="womens", control_value="none",
                outcome="spend", outcome_type="continuous", expected_units=len(base),
                expected_treated_share=0.5, minimum_effect=None, assignments_sha256=pin(sorted(roster)))
    for index in "1234":
        p = packet(root, "P" + index)
        write(p / "retail.csv", ["customer", "arm", "conversion"],
              ((f"{i:06}", labels[r["segment"]], r["conversion"]) for i, r in enumerate(retail, 1)))
        write(p / "appeals.csv", ["supporter", "group", "donation"],
              ((r["rownames"], r["treattype"], r["donation"]) for r in appeals))
        write(p / "callbacks.csv", ["application", "job_ad_id", "signal", "callback"],
              ((i, r["job_ad_id"], r["race"], r["received_callback"]) for i, r in enumerate(callbacks, 1)))
        a = packet(root, "A" + index)
        (a / "plan.json").write_text(json.dumps(plan, indent=2) + "\n")
        (a / "plan.pin").write_text(pin(plan) + "\n")
        write(a / "roster.csv", ["customer", "arm"], roster)
        write(a / "original.csv", ["customer", "arm", "spend"], base)


def delivery(dest, base, key):
    rows = [r.copy() for r in base]
    roster = [r[:2] for r in rows]
    fields = ["customer", "arm", "spend"]
    if key == "F2":
        other = next(r for r in rows if r[1] == rows[0][1] and Decimal(r[2]) != Decimal(rows[0][2]))
        rows[0][2], other[2] = other[2], rows[0][2]
    if key == "F3":
        fields = ["note", "spend", "arm", "customer"]
        rows = [("loaded", format(Decimal(s), ".3f"), a, u) for u, a, s in rows]
    if key == "F4":
        rows[0][2] = ""
    if key in ("F6", "F9"):
        rows[0][2] = str(Decimal(rows[0][2]) + Decimal("0.01"))
    if key in ("F5", "F6"):
        rows.reverse()
    if key == "F7":
        roster[0][1] = rows[0][1] = "none" if rows[0][1] == "womens" else "womens"
    if key == "F8":
        rows[1] = rows[0].copy()
    dest.mkdir()
    write(dest / "roster.csv", ["customer", "arm"], roster)
    write(dest / "delivery.csv", fields, rows)


def files(folder):
    return {path.relative_to(folder).as_posix(): sha(path.read_bytes())
            for path in sorted(folder.rglob("*")) if path.is_file()}


def capture(root):
    """Record inspected first submissions outside the participant folders before transfer."""
    record = {}
    for author in sorted(PAIRS.values()):
        out = root / author / "out"
        if not out.is_dir() or out.is_symlink() or any(f.is_symlink() for f in out.rglob("*")) or sum(
            f.stat().st_size for f in out.rglob("*") if f.is_file()
        ) > 65536:
            raise ValueError(f"Check retention limits for {author}")
        path = out / "token.txt"
        value = path.read_text().strip() if path.is_file() else ""
        token = value if re.fullmatch("[0-9a-f]{64}", value) else None
        record[author] = dict(token=token, hashes=files(out))
    return record


def transfer(root, custody, *, evidence_only=False):
    if capture(root) != custody:
        raise ValueError("Author archive differs from the independent record")
    for investigator, author in PAIRS.items():
        a = root / author
        dest = packet(root, investigator)
        for name in ("plan.json", "plan.pin"):
            shutil.copyfile(a / name, dest / name)
        out = a / "out"
        if custody[author]["token"] is not None:
            (dest / "token.txt").write_text(custody[author]["token"] + "\n")
        if evidence_only:
            evidence = dest / "author"
            evidence.mkdir()
            for item in out.iterdir():
                if item.is_file() and item.suffix in {".json", ".txt", ".md"} and item.name != "token.txt":
                    shutil.copyfile(item, evidence / item.name)
        else:
            shutil.copytree(out, dest / "author", ignore=shutil.ignore_patterns("token.txt"))
        with (a / "original.csv").open(newline="") as stream:
            _, *base = csv.reader(stream)
        (dest / "feeds").mkdir()
        for key in KEY:
            delivery(dest / "feeds" / key, base, key)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    phase = parser.add_mutually_exclusive_group(required=True)
    phase.add_argument("--raw", type=Path)
    phase.add_argument("--capture", type=Path)
    phase.add_argument("--transfer", type=Path)
    args = parser.parse_args()
    if args.capture:
        record = capture(args.root)
        with args.capture.open("x", encoding="utf-8") as file:
            file.write(json.dumps(record, indent=2, sort_keys=True) + "\n")
    elif args.transfer:
        transfer(args.root, json.loads(args.transfer.read_text()))
    else:
        initial(args.raw, args.root)
