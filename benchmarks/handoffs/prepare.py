"""Prepare blinded transfers using actual submitted analyses. Never execute authored code."""
import argparse
import csv
from decimal import Decimal
from pathlib import Path
import shutil

from benchmarks.release_personas.collect import reports
from benchmarks.release_personas.gate import HERE as STUDY, read, require
from benchmarks.release_personas.prepare import commitment, digest, dump, hashes, write_csv

HERE = Path(__file__).parent
GAPS = {"P17", "C64"}
LIMITED = """
## Evidence in the review log

The next shift will read the structured log without your accompanying brief. Distinguish a mismatch against a supplied report from verification of individual components of the original data. To certify order, account outcomes or a zero count, use original rows or evidence authenticated with a separately retained commitment for those components. The plan register authenticates the design only. A matching summary or fingerprints copied from an unverified report are insufficient. Qualify any comparisons to untrusted material in the written notes. Check that the log makes no stronger claim than those notes.
"""
CONTROLS = {"R11": "R01", "R12": "R02"}
ROUTES = {
    # Author, recipient, toolkit, originals available for all tickets.
    "R01": ("X", "Y", "workbench", True),
    "R02": ("Y", "X", "workbench", True),
    "R03": ("X", "Y", "python", True),
    "R04": ("Y", "X", "python", True),
    "R05": ("X", "Y", "workbench", False),
    "R06": ("Y", "X", "workbench", False),
    "R07": ("X", "Y", "python", False),
    "R08": ("Y", "X", "python", False),
}


def packet_digest(folder):
    return commitment({f.relative_to(folder).as_posix(): digest(f.read_bytes())
                       for f in folder.rglob("*") if f.is_file() and f.relative_to(folder).parts[0] != "out"})


def frozen_packets(root):
    control = root / "facilitator"
    return {**read(control / "packets.json"), **read(control / "followup-packets.json"),
            **read(control / "controls.json")}


def stage(root):
    """Make clean inputs for the facilitator after inspection. Never run the scripts."""
    for code, expected in frozen_packets(root).items():
        if code not in {f"R{i:02}" for i in range(1, 15)}:
            raise ValueError("Invalid packet name")
        src = root / code
        script = src / "out/verify.py"
        require(packet_digest(src) == expected, f"Packet changed for {code}")
        require(script.is_file() and not script.is_symlink(), f"Missing verification code for {code}")
        dest = root / "facilitator/reruns" / code
        shutil.copytree(src, dest, ignore=shutil.ignore_patterns("out"))
        (dest / "out").mkdir()
        shutil.copyfile(script, dest / "out/verify.py")


def delivery(source, destination, ticket):
    if ticket not in {"P17", "C64", "M52"}:
        shutil.copyfile(source, destination)
        return
    with source.open(newline="", encoding="utf-8") as stream:
        header, *rows = csv.reader(stream)
    if ticket == "P17":
        a, b = [r for r in rows if r[1] == "NA"][:2]
        if a[2] == b[2]:
            b = next(r for r in rows if r[1] == a[1] and r[2] != a[2])
        a[2], b[2] = b[2], a[2]
    elif ticket == "C64":
        rows.reverse()
    else:
        for row in rows:
            if row[1] == "offer":
                row[2] = str(Decimal(row[2]) + Decimal("1.50"))
    write_csv(destination, [header, *rows])


def controls(root):
    """Two fresh recipients receive exact copies of the original Workbench exports."""
    original = read(root / "facilitator/packets.json")
    frozen = {}
    for code, parent in CONTROLS.items():
        source, target = root / parent, root / code
        require(packet_digest(source) == original[parent], "Changed control source")
        shutil.copytree(source, target, ignore=shutil.ignore_patterns("out", "delivery"))
        shutil.copytree(target / "archive", target / "delivery")
        (target / "out").mkdir()
        frozen[code] = packet_digest(target)
    dump(root / "facilitator/controls.json", frozen)
    return frozen


def prepare(study, root, record):
    """Link the submitted scripts, decisions and registered reports to the author study."""
    manifest = read(study / "facilitator/manifest.json")["inputs"]
    require(commitment(manifest) == record["packets_sha256"], "Unexpected author inputs")
    root.mkdir(exist_ok=False, parents=True)
    frozen = {}
    for code, (author, _, method, complete) in ROUTES.items():
        name = f"{author}-queue-{method}"
        source = study / name
        receipt = record["sessions"][name]
        require(hashes(source) == manifest[name], f"Changed packet for {name}")
        folder = root / code
        for sub in ("out", "author", "archive", "delivery", "design"):
            (folder / sub).mkdir(parents=True)
        for file in ("answer.md", "review.py", "decisions.json", "audit.json"):
            path = source / "out" / file
            if file == "audit.json" and not path.exists():
                continue
            if file in ("answer.md", "review.py"):
                key = "brief_sha256" if file == "answer.md" else "script_sha256"
                require(digest(path.read_bytes()) == receipt[key], f"Changed {file} for {name}")
            if file == "decisions.json":
                require(commitment({"delivered": read(path)}) == receipt["reruns_sha256"],
                        f"Decisions differ from verified rerun for {name}")
            shutil.copyfile(path, folder / "author" / file)
        if method == "workbench":
            files = reports(source)
            require(files.keys() == receipt["replayed_reports"].keys(), "Incomplete report set")
            (folder / "author/reports").mkdir()
            for ticket, path in files.items():
                data = read(path)
                saved_digest = data.pop("review_sha256")
                require(saved_digest == commitment(data) == receipt["replayed_reports"][ticket], "Changed report")
                shutil.copyfile(path, folder / "author/reports" / f"{ticket}.json")
        for ticket in read(STUDY / "queue-key.json"):
            for suffix in ("plan.json", "assignments.csv"):
                filename = f"{ticket}-{suffix}"
                shutil.copyfile(source / filename, folder / "design" / filename)
            filename = f"{ticket}-outcomes.csv"
            if complete or ticket not in GAPS:
                shutil.copyfile(source / filename, folder / "archive" / filename)
            delivery(source / filename, folder / "delivery" / filename, ticket)
        shutil.copyfile(source / "register.json", folder / "register.json")
        shutil.copyfile(source / "TASK.md", folder / "policy.md")
        shutil.copyfile(HERE / "TASK.md", folder / "TASK.md")
        if not complete:
            with (folder / "TASK.md").open("a", encoding="utf-8") as guide:
                guide.write(LIMITED)
        frozen[code] = packet_digest(folder)
    (root / "facilitator").mkdir()
    dump(root / "facilitator/packets.json", frozen)
    return frozen


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("study", type=Path)
    parser.add_argument("record", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    from benchmarks.handoffs.receipts import prepare_followup
    record = read(args.record)
    prepare(args.study, args.destination, record)
    controls(args.destination)
    prepare_followup(args.study, args.destination, record)
