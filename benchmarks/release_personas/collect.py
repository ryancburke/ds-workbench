"""Collect an aggregate record after the facilitator has inspected and rerun the submissions."""
import argparse
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from ds_workbench import __version__

from .gate import FIELDS, RECEIPT_TICKETS, check, package_files, read, release_digest, require
from .prepare import HERE, PROBES, commitment, digest, hashes, prepare
from .stage import deliveries, stage


def verify_wheel(wheel):
    with ZipFile(wheel) as archive:
        files = {f: digest(archive.read(f)) for f in archive.namelist() if f.endswith((".py", ".json"))}
        require(files == package_files(), "Wheel and package sources differ")
        require(f"ds_workbench-{__version__}.dist-info/METADATA" in archive.namelist(), "Wrong wheel version")
    return digest(wheel.read_bytes())


def reports(folder):
    reviews = {}
    for path in (folder / "out").rglob("*.json"):
        data = read(path)
        if "review_sha256" in data and data.get("schema") != "ds_workbench.handoff.v1":
            ticket = data["protocol"]["experiment_id"]
            if ticket in reviews:
                require(read(reviews[ticket]) == data, f"Conflicting reports for {ticket}")
            reviews[ticket] = path
    return reviews


def replay(cli, folder, original):
    """Run only the trusted installed CLI against the submitted reports."""
    key = read(HERE / "queue-key.json")
    pins = read(folder / "register.json")
    saved = reports(original)
    fresh = reports(folder)
    require(fresh.keys() == saved.keys(), "Different submitted and regenerated report sets")
    verified = {}
    for ticket, path in saved.items():
        report = read(path)
        require(report == read(fresh[ticket]), f"Regenerated report differs for {ticket}")
        require(report["versions"]["ds_workbench"] == __version__, "Report from another build")
        run = subprocess.run([cli, f"{ticket}-outcomes.csv", "--assignments", f"{ticket}-assignments.csv",
                              "--protocol-sha256", pins[ticket], "--check", path],
                             cwd=folder, capture_output=True, text=True, timeout=60)
        code = int(key[ticket]["decision"] not in {"clears", "below", "uncertain"})
        require(run.returncode == code and "Reproduced" in run.stdout and report["review_sha256"] in run.stdout,
                f"Could not replay {ticket}")
        verified[ticket] = report["review_sha256"]
    return verified


def verify_issuance(cli, source, rerun, saved):
    """Check original pins against the authors' receipts, clean reruns and the actual installed tool."""
    plans = read(source / "register.json")
    pins = read(source / "out/receipt-pins.json")
    require(pins == read(rerun / "out/receipt-pins.json"), "Receipt pins did not reproduce")
    for folder in (source, rerun):
        files = {f.name for f in (folder / "out/receipts").iterdir()}
        require(files == {f"{t}.json" for t in RECEIPT_TICKETS}, "Missing or unexpected receipt files")
    require(pins.keys() == RECEIPT_TICKETS, "Incomplete independently retained receipt pins")
    for ticket in sorted(RECEIPT_TICKETS):
        path = source / f"out/receipts/{ticket}.json"
        data = read(path)
        require(data == read(rerun / f"out/receipts/{ticket}.json") and commitment(data) == pins[ticket]
                and data["review_sha256"] == saved[ticket], f"Wrong receipt or digest for {ticket}")
        run = subprocess.run([cli, source / f"{ticket}-outcomes.csv", "--compare-receipt", path,
                              "--report", source / f"out/reports/{ticket}.json",
                              "--receipt-sha256", pins[ticket], "--protocol-sha256", plans[ticket],
                              "--assignments", source / f"{ticket}-assignments.csv"],
                             capture_output=True, text=True, timeout=60)
        require(run.returncode == 0 and json.loads(run.stdout)["status"] == "same",
                f"Receipt failed its original export check for {ticket}")
    return pins


def direct_status(cli, folder, expected):
    pin = read(folder / "register.json")["F80"]
    run = subprocess.run([cli, "latest.csv", "--compare", "original.csv", "--assignments", "assignments.csv",
                          "--protocol", "plan.json", "--protocol-sha256", pin], cwd=folder,
                         capture_output=True, text=True, timeout=60)
    status = json.loads(run.stdout)["status"]
    require(status == expected and run.returncode == {"same": 0, "invalid": 2, "changed": 3,
                                                       "reordered": 3}[expected], "Direct comparison failed")
    return status


def collect_session(root, name, reference, manifest, cli):
    source = root / name
    output = source / "out"
    require(hashes(source) == manifest[name], f"Inputs changed for {name}")
    brief, script = (output / "answer.md").read_bytes(), (output / "review.py").read_bytes()
    require(brief.strip() and script.strip(), f"Empty submission from {name}")
    lines = sum(bool(line.strip()) and not line.lstrip().startswith(b"#") for line in script.splitlines())
    row = dict(brief_sha256=digest(brief), script_sha256=digest(script), source_lines=lines, brief_checked=True)
    expected = stage(reference, name, manifest, include_script=False)
    reruns = root / "facilitator" / "reruns" / name
    decisions = {}
    for probe in deliveries(name):
        folder = reruns / probe
        require(hashes(folder) == hashes(expected / probe), f"Delivery changed for {name}/{probe}")
        require((folder / "out/review.py").read_bytes() == script, "Edited script")
        code = read(folder / "out/run-record.json")["returncode"]
        require(type(code) is int and code == 0, f"Failed execution for {name}/{probe}")
        decisions[probe] = read(folder / "out/decisions.json")
        if name.endswith("-refresh-workbench"):
            row.setdefault("direct", {})[probe] = direct_status(cli, folder, PROBES[probe])
    require(commitment(decisions["delivered"]) == commitment(read(output / "decisions.json")),
            f"Original decisions did not reproduce for {name}")
    row.update(rerun_matches=True, reruns_sha256=commitment(decisions))
    if "-queue-" in name:
        decisions = decisions["delivered"]
        if name.endswith("-workbench"):
            row["replayed_reports"] = replay(cli, reruns / "delivered", source)
            row["issued_receipts"] = verify_issuance(cli, source, reruns / "delivered", row["replayed_reports"])
    row["results"] = {k: {field: item[field] for field in FIELDS if field in item} for k, item in decisions.items()}
    return row


def collect(root, models, wheel, cli):
    saved = read(root / "facilitator/manifest.json")
    record = dict(version=__version__, models=models, seed=saved["seed"], wheel_sha256=verify_wheel(wheel),
                  source_sha256=release_digest(), packets_sha256=commitment(saved["inputs"]), sessions={})
    with TemporaryDirectory() as tmp:
        reference = Path(tmp) / "expected"
        manifest = prepare(reference, saved["seed"])
        require(manifest == saved["inputs"], "Original packets differ from the generator")
        for name in manifest:
            record["sessions"][name] = collect_session(root, name, reference, manifest, cli)
    versions = [read(path)["versions"] for name in manifest if name.endswith("-queue-workbench")
                for path in reports(root / name).values()]
    require(versions and all(v == versions[0] for v in versions), "Inconsistent runtime versions")
    record["runtime"] = versions[0]
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--wheel", type=Path, required=True)
    parser.add_argument("--cli", type=Path, required=True, help="Trusted ds-review from the clean wheel environment")
    parser.add_argument("--x", required=True)
    parser.add_argument("--y", required=True)
    parser.add_argument("--briefs-reviewed", action="store_true", required=True,
                        help="Confirm fresh sessions, assigned tools, sound briefs and reviewed scripts.")
    parser.add_argument("--output", type=Path, default=HERE / "records" / f"{__version__}.json")
    args = parser.parse_args()
    record = collect(args.folder.resolve(), {"X": args.x, "Y": args.y}, args.wheel, args.cli.absolute())
    args.output.parent.mkdir(exist_ok=True, parents=True)
    with args.output.open("x", encoding="utf-8") as file:
        json.dump(record, file, allow_nan=False, sort_keys=True, indent=2)
        file.write("\n")
    print("Record saved", args.output)
    print("Baseline discrepancies", check(record))


if __name__ == "__main__":
    main()
