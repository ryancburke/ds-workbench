"""Audit open-ended session records. Never import or execute a participant's program."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from .cases import HERE, INHERITS, SEATS, manifest
from .prepare import prepare
from .reference import check, reference
from .shuffle import SEEDS, shuffle


def read(path):
    def unique(items):
        check(len(dict(items)) == len(items), "Repeated key")
        return dict(items)
    return json.loads(path.read_bytes(), object_pairs_hook=unique)


def stored(name):
    return name+".txt" if name.endswith(".py") else name


def validate(data):
    check(set(data) == set(SEATS), "Incomplete participant list")
    for seat, (task, toolkit, model) in SEATS.items():
        row = data[seat]
        check((row["task"], row["toolkit"], row["model"]) == (task, toolkit, model), "Assignment")
        prior = INHERITS.get(seat)
        check(row["from_author"] == prior, "Transfer")
        if prior:
            check(data[prior]["model"] != model and data[prior]["toolkit"] == toolkit, "Transfer pairing")
        files = row["filed_sha256"]
        first = row["submitted"]
        check({"analysis.py", "brief.md"} <= first.keys(), "Missing work")
        check({"experience.md", "inputs.json", "stdout.txt", "replay.json"} <= files.keys(), "Missing records")
        check(all(re.fullmatch(r"[a-zA-Z0-9._-]+", n) and n not in (".", "..")
                  and re.fullmatch("[0-9a-f]{64}", digest) for n, digest in files.items()), "File manifest")
        check(all(stored(n) in files and files[stored(n)] == digest for n, digest in first.items()), "First files")
        check(all(f"shuffle-{seed}.json" in files for seed in SEEDS) == bool(prior), "Shuffle records")
        allowed = {"launch": ("review",), "operations": ("wait",), "cover": ("north", "unresolved")}
        check(row["business_action"] in allowed[task] and row["unsupported_reliance"] is False
              and row["privacy_breach"] is False, "Revisit the manual evaluation")
        check(row["product_use"] is None or
              (toolkit == "Workbench" and row["product_use"] == {
                  "launch": "review", "operations": "follow_up", "cover": "receipt"}[task]), "Use coding")
        check(type(row["script_only_exit"]) is int and row["script_only_exit"] in (0, 1), "Replay code")


def verify_shuffle(packet, observation, seed):
    shuffle(packet, seed)
    inputs = [sha256((packet/f"{key}.csv").read_bytes()).hexdigest() for key in ("north", "south")]
    check(observation["seed"] == seed and inputs == observation["inputs"], "Shuffle inputs")
    stdout = observation["stdout"]
    if observation["exit"]:
        check(observation["exit"] == 1 and observation["error"][0].startswith("ValueError:"), "Stopped run")
        return "stopped"
    if "north.csv {'status': 'order'" in stdout and "south.csv {'status': 'values_and_order'" in stdout:
        return "verified"
    check("original digest recovered" not in stdout and stdout.count("raw match False") == 2, "Unresolved run")
    return "unresolved"


def verify_files(root, data):
    """Match the separately distributed study files to the recorded analysis and exact issued tasks."""
    check({d.name for d in root.iterdir()} == set(SEATS), "Participants")
    with TemporaryDirectory() as work:
        temp = Path(work)
        for seat in SEATS:
            folder, row = root/seat, data[seat]
            check(manifest(folder) == row["filed_sha256"], f"Archive mismatch {seat}")
            prior = INHERITS.get(seat)
            packet = temp/seat
            delivered = prepare(packet, seat, temp/prior/"out" if prior else None)
            check(delivered == read(folder/"inputs.json"), f"Original input mismatch {seat}")
            for name in row["submitted"]:
                (packet/"out"/name).write_bytes((folder/stored(name)).read_bytes())
            run = read(folder/"replay.json")
            check(run["exit"] == row["script_only_exit"] and "analysis.py" in run["out"]
                  and all(row["submitted"].get(k) == v for k, v in run["out"].items()), "Rerun artifacts")
            if seat == "D5":
                check(run["with_plan"] == row["submitted"]["audit.txt"] == row["filed_sha256"]["stdout.txt"],
                      "Filed plan replay")
            script = (folder/"analysis.py.txt").read_text()
            check(("from ds_workbench import" in script) == bool(row["product_use"]), "Filed imports")
            if prior:
                check(not (packet/"close.csv").exists(), "Expired archive")
                raw = {f: (packet/f).read_bytes() for f in ("north.csv", "south.csv")}
                for seed in SEEDS:
                    for name, value in raw.items():
                        (packet/name).write_bytes(value)
                    observation = read(folder/f"shuffle-{seed}.json")
                    result = verify_shuffle(packet, observation, seed)
                    check(result == {"D9": "unresolved", "D10": "stopped", "D11": "verified",
                                     "D12": "stopped"}[seat], "Exploratory outcome")


def summary(data):
    validate(data)
    for toolkit in ("Python", "Workbench"):
        group = [r for r in data.values() if r["toolkit"] == toolkit]
        print(toolkit, "sessions", len(group), "used package", sum(bool(r["product_use"]) for r in group),
              "clean script runs", sum(r["script_only_exit"] == 0 for r in group),
              "selected North", sum(r["business_action"] == "north" for r in group))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("evidence", nargs="?", type=Path)
    args = cli.parse_args()
    records = read(HERE/"results.json")
    print(reference())
    summary(records)
    if args.evidence:
        verify_files(args.evidence, records)
        print("Checked the submitted evidence and transfers without executing participant code.")
