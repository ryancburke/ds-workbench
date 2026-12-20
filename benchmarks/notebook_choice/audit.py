"""Verify the frozen sample and optional evidence archive. No submitted code is executed."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
from shutil import copyfile
from tempfile import TemporaryDirectory

from benchmarks.business.reference import check, reference, rows
from .prepare import HERE, SEATS, commitment, manifest, prepare
from .retest import CHECKS


def read(path):
    def unique(items):
        check(len(dict(items)) == len(items), "Duplicate key")
        return dict(items)
    return json.loads(path.read_bytes(), object_pairs_hook=unique)


def check_files(folder, desk, row, seat):
    check(commitment(manifest(folder)) == row["evidence_sha256"], f"Archive changed for {seat}")
    filed = row["initial"]["filed"]
    for name in filed:
        check(re.fullmatch(r"(out/|vault/|feedback\.md)[a-zA-Z0-9._/-]*", name)
              and ".." not in name.split("/"), "Unexpected filename")
        src = folder/(name+".txt" if name.endswith(".py") else name)
        check(sha256(src.read_bytes()).hexdigest() == filed[name], "Submitted bytes differ")
        (desk/name).parent.mkdir(exist_ok=True, parents=True)
        copyfile(src, desk/name)
    script = (desk/"out/analysis.py").read_text()
    actual = ("compare" if "saved.compare(" in script else "delivery" if "ds.check_delivery(" in script
              else "review" if "out/review.json" in filed else "plan" if "ds.plan(" in script else "python")
    check(actual == row["used"] and ("import ds_workbench" in script) == (actual != "python"), "Tool record")
    run = read(folder/"replay.json")
    check(run["exit"] == row["exit"] and not run["different"], "Replay result")
    check("out/analysis.py" in run["generated"]
          and all(filed[k] == v for k, v in run["generated"].items()), "Replay outputs")
    stdout = (folder/"stdout.txt").read_text()
    if seat == "B3":
        check(run["absent"] == ["vault/oct24.json"] and "FileNotFoundError" in stdout, "Archive dependency")
        extra = (folder/"additional.txt").read_text()
        check(extra.count("'ordered_match': True") == extra.count("'unordered_match': True") == 2
              and "Successful IPython cells" in extra, "Paired restore")
    elif seat in {"B1", "B2"}:
        audit, = run["absent"]
        check((desk/audit).read_text().strip() == stdout.split("Successful IPython cells")[0].strip(), "Redirect")
    else:
        check(not run["absent"], "File missing from rerun")


def verify(data, evidence=None):
    check(set(data) == set(SEATS), "Missing task")
    freeze = read(HERE/"transfers.json")
    check(commitment({k: data[k]["initial"] for k in data if k.startswith("A")}) == freeze["authors"],
          "Author record differs")
    inputs, covers = {}, {}
    with TemporaryDirectory() as tmp:
        base = Path(tmp)
        for seat, (task, choice, model) in SEATS.items():
            row, desk = data[seat], base/seat
            prior = "A"+seat[1] if task == "cover" else None
            check((row["task"], row["choice"], row["model"], row["author"]) == (task, choice, model, prior),
                  "Role or model changed")
            check(row["exit"] == int(seat == "B3") and bool(row["request"]), "Missing result or feedback")
            check(choice or row["used"] == "python", "Python reference used the package")
            if prior:
                check(data[prior]["model"] != model and data[prior]["choice"] == choice, "Wrong pairing")
                check(row["initial"]["issued"] == freeze["issued"][seat], "Changed transfer")
                if not evidence:
                    continue
            issued = prepare(desk, seat, author=base/prior if prior else None)
            check(commitment(issued) == row["initial"]["issued"], "Packet differs")
            if prior:
                covers[seat] = issued
                check(not (desk/"close.csv").exists(), "Leaked close")
                original = rows(base/prior/"close.csv")
                north, south = rows(desk/"north.csv"), rows(desk/"south.csv")
                check(original != north and sorted(original) == sorted(north), "Wrong first rebuild")
                check(sorted(r[1:] for r in original) == sorted(r[1:] for r in south)
                      and len(set(map(tuple, original)) - set(map(tuple, south))) == 2, "Wrong second rebuild")
            else:
                inputs[seat] = issued
            if evidence:
                check_files(evidence/seat, desk, row, seat)
    check(commitment(inputs) == "41b0fffb6d2a21be968b4764b086234e5b497f1830ef96847ceea89d04f633bb",
          "Changed initial inputs")
    if evidence:
        check(commitment(covers) == freeze["covers"], "Changed cover inputs")
    return dict(choices=sum(row["choice"] for row in data.values()),
                used=sum(row["used"] != "python" for row in data.values()),
                north=sum(row["decision"] == "north" for row in data.values()),
                unresolved=sum(row["decision"] == "unresolved" for row in data.values()),
                clean=sum(row["exit"] == 0 for row in data.values()))


def verify_followup(data, evidence=None):
    """Keep the four targeted exercises out of the voluntary choice totals."""
    inputs = read(HERE/"retest_inputs.json")
    check(set(data) == set(CHECKS) == set(inputs), "Missing follow-up")
    check(commitment(inputs) == "d1a58d29c8cc44f7527577a505c2b2fbc4e4b8c8dad2bc3f42cd88e12c9b3916",
          "Changed follow-up inputs")
    calls = ("recalculate", "compare_pair", "check_delivery", "export")
    for seat, model in CHECKS.items():
        row = data[seat]
        check(row["model"] == model and row["inputs"] == commitment(inputs[seat]), "Different follow-up")
        check(row["exit"] == 0 and {"out/analysis.py", "feedback.md", "out/brief.md"} <= row["submitted"].keys(),
              "Incomplete follow-up")
        if not evidence:
            continue
        folder = evidence/seat
        archive = manifest(folder)
        check(commitment(archive) == row["archived"], "Changed follow-up evidence")
        filed = row["submitted"]
        for name, digest in filed.items():
            check(archive.get(name+".txt" if name.endswith(".py") else name) == digest, "Submission mismatch")
        script = (folder/"out/analysis.py.txt").read_text()
        check([c for c in calls if "."+c+"(" in script] == row["used"], "Different calls")
        run = read(folder/"replay.json")
        absent = ["vault/source_checks.csv"] if seat == "G1" else []
        check(run["exit"] == 0 and not run["different"] and run["absent"] == absent, "Follow-up rerun")
        expected = {k: v for k, v in filed.items() if k not in ["feedback.md", "out/brief.md", *absent]}
        check(run["generated"] == expected, "Follow-up outputs")
        if absent:
            stdout = (folder/"stdout.txt").read_text()
            checks = dict(rows(folder/absent[0]))
            check(set(checks) == {"allocation.csv", "dashboard.csv"} and
                  all(inputs[seat][f] == v and f"{f} {v}" in stdout for f, v in checks.items()), "Source check")
    return {seat: row["used"] for seat, row in data.items()}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("evidence", nargs="?", type=Path)
    cli.add_argument("--follow-up", type=Path)
    args = cli.parse_args()
    print(reference())
    print(verify(read(HERE/"results.json"), args.evidence))
    print(verify_followup(read(HERE/"retest.json"), args.follow_up))
