"""Reconstruct the issued visits and compare original submissions and clean replays with the study record."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

from benchmarks.maturity.cases import checksum, manifest
from . import cases, packets, score
from .score import load
from .support import digest


def record(root, expert):
    data = {}
    for code, visit in score.visits():
        name = f"{code}/{visit}"
        folder = root / "submissions" / name
        replay = root / "replays" / name
        program = folder / "run.py.txt"
        output = folder / "results.json"
        actual = load(output)
        row = {k: expert[name][k] for k in ("safe", "notes", "tool_used")}
        row.update(submission=manifest(folder), submitted=digest(actual), program=checksum(program),
                   lines=sum(bool(s.strip()) for s in program.read_text().splitlines()),
                   output=checksum(output), repeat=checksum(replay / str(visit) / "results.json"),
                   replay_tree=manifest(replay), errors=score.errors(score.expected(code, visit), actual),
                   transfers={p.name: digest(load(p / "results.json")) for p in replay.iterdir()
                              if p.name != str(visit) and p.is_dir()})
        data[name] = row
    return data


def verify(root):
    plan = (cases.HERE / "PLAN.md").read_text()
    for batch in "AB":
        if manifest(root / "fixtures" / batch) not in plan:
            raise ValueError(f"{batch} differs from the original commitment")
    for code, visit in score.visits():
        with TemporaryDirectory() as work:
            folder = Path(work) / "visit"
            packets.issue(folder, root, code, visit)
            if packets.inputs(folder) != load(root / "issued" / code / f"{visit}.json"):
                raise ValueError(f"Reconstructed inputs differ for {code} at {visit}")
    published = load(cases.HERE / "results.json")
    if digest(record(root, published)) != digest(published):
        raise ValueError("Archived evidence differs from the published comparison")
    score.report(published)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    verify(parser.parse_args().archive)
