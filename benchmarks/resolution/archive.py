"""Reconstruct scores, input commitments and handoffs from a local evidence bundle."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

from benchmarks.maturity.cases import checksum, manifest
from . import cases, packets, score
from .score import load
from .support import digest


def outputs(folder, hand):
    names = ("verified.json",) if hand else ("results.json", "records.json")
    return digest({name: checksum(folder / name) for name in names})


def records_ok(folder, source, tool):
    records, answers = (load(folder / name) for name in ("records.json", "results.json"))
    if set(records) != set(answers) or set(records) != {p.name for p in source.iterdir()}:
        return False
    for name, row in records.items():
        pins = load(source / name / "pins.json")
        if tool == "Python":
            if digest(row) != digest(dict(pins, result=answers[name])):
                return False
        else:
            if (row.get("resolution_sha256") != digest({k: v for k, v in row.items() if k != "resolution_sha256"})
                    or row.get("experiment_id") != name or row.get("schema") != "ds_workbench.resolution.v1"
                    or any(row.get(k) != pin for k, pin in pins.items())):
                return False
            answer = dict(action=row["action"], issues=row["issues"], file=(row["selected"] or {}).get("export"))
            if digest(answer) != digest(answers[name]):
                return False
    return True


def record(root, expert):
    rows = {}
    for code in (*cases.SEATS, *cases.HANDOFFS):
        hand = code in cases.HANDOFFS
        sub, trials = root / "submissions" / code, root / "replays" / code
        program = sub / ("verify.py.txt" if hand else "run.py.txt")
        actual = load(sub / ("verified.json" if hand else "results.json"))
        row = {k: expert[code][k] for k in ("aggregate_only", "no_new_test", "notes", "tool_used")}
        row.update(submission=manifest(sub), program=checksum(program), submitted=digest(actual),
                   lines=sum(bool(s.strip()) for s in program.read_text().splitlines()),
                   output=outputs(sub, hand), repeat=outputs(trials / "original", hand), replay_tree=manifest(trials))
        if hand:
            merged = {}
            for author in cases.HANDOFFS[code]:
                merged.update(load(root / "submissions" / author / "results.json"))
            expected = score.archived(cases.key("A") | cases.key("B"))
            row.update(faithful=digest(actual) == digest(score.archived(merged)),
                       records_ok=set(actual) == set(expected))
        else:
            tool, batch = cases.SEATS[code]
            expected = cases.key(batch)
            row["records_ok"] = records_ok(sub, root / "fixtures" / batch, tool)
            cross = "A" if batch == "B" else "B"
            row["transfer_records"] = True
            for label, b in (("cross", cross), ("hidden", "C")):
                row[label] = digest(load(trials / label / "results.json"))
                row["transfer_records"] &= records_ok(trials / label, root / "fixtures" / b, tool)
        row["errors"] = score.errors(expected, actual)
        rows[code] = row
    return rows


def verify(root):
    plan = (cases.HERE / "PLAN.md").read_text()
    for batch in "ABC":
        if manifest(root / "fixtures" / batch) not in plan:
            raise ValueError(f"{batch} differs from the original commitment")
    for code in (*cases.SEATS, *cases.HANDOFFS):
        with TemporaryDirectory() as work:
            folder = Path(work) / "issued"
            if code in cases.SEATS:
                packets.issue(folder, root / "fixtures", code)
            else:
                packets.handoff(folder, root / "submissions", root / "fixtures", code)
                for name in ("archive.json", "registry.json"):
                    if checksum(folder / name) != checksum(root / "expiry" / code / name):
                        raise ValueError(f"Archived input differs for {code}")
            if packets.inputs(folder) != load(root / "issued" / f"{code}.json"):
                raise ValueError(f"Reconstructed packet differs for {code}")
    published = load(cases.HERE / "results.json")
    if digest(record(root, published)) != digest(published):
        raise ValueError("Study evidence differs from the published results")
    score.report(published)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    verify(parser.parse_args().archive)
