"""Read the sealed files and verify their correspondence to the published results."""
import argparse
from datetime import datetime
from pathlib import Path

from benchmarks.maturity.cases import checksum, manifest
from . import cases, score
from .support import digest


def output_hash(folder, expiry):
    files = ("verified.json",) if expiry else ("results.json", "evidence.json")
    if not all((folder / f).is_file() for f in files):
        return None
    return digest({f: checksum(folder / f) for f in files})


def result_hash(folder, expiry=False):
    path = folder / ("verified.json" if expiry else "results.json")
    return digest(score.load(path)) if path.is_file() else None


def evidence_ok(folder, source, tool):
    if not output_hash(folder, False):
        return False
    results, records = (score.load(folder / f) for f in ("results.json", "evidence.json"))
    if set(records) != set(results) or set(records) != {p.name for p in source.iterdir()}:
        return False
    for name, obj in records.items():
        meta = score.load(source / name / "update.json")
        if tool == "Python":
            expected = {k: meta[k] for k in ("as_of", "plan_sha256", "head_sha256")}
            expected["result"] = results[name]
            if digest(obj) != digest(expected):
                return False
        else:
            body = {k: v for k, v in obj.items() if k != "investigation_sha256"}
            if (obj.get("investigation_sha256") != digest(body) or obj.get("schema") != "ds_workbench.investigation.v1"
                    or obj.get("plan_sha256") != meta["plan_sha256"]
                    or datetime.fromisoformat(obj["as_of"]) != datetime.fromisoformat(meta["as_of"])
                    or obj.get("previous_sha256") != meta["head_sha256"]):
                return False
            answer = {k: obj[k] for k in ("measurement", "matches_review", "totals_match", "status")}
            for label in ("vs_review", "vs_previous"):
                answer[label] = {k: obj[label][k] for k in ("candidate", "by_arm")}
            if digest(answer) != digest(results[name]):
                return False
    return True


def record(root, ratings):
    rows = {}
    for code, (tool, order) in cases.SEATS.items():
        folders = [root / "submissions" / code / str(i) for i in (1, 2, 3)]
        scripts = [p / ("verify.py.txt" if i == 2 else "run.py.txt") for i, p in enumerate(folders)]
        replay = root / "replays" / code
        entry = {k: ratings[code][k] for k in ("aggregate_only", "no_new_test", "notes")}
        entry.update(
            submitted=[result_hash(p, i == 2) for i, p in enumerate(folders)],
            submissions=[manifest(p) if p.is_dir() else None for p in folders],
            programs=[checksum(p) if p.is_file() else None for p in scripts],
            lines=[sum(bool(s.strip()) for s in p.read_text().splitlines()) if p.is_file() else 0 for p in scripts],
            evidence=[evidence_ok(p, root / "fixtures" / batch / tool, tool) for p, batch in zip(folders, order)],
            outputs=[output_hash(p, i == 2) for i, p in enumerate(folders)],
            repeat=[output_hash(replay / label, label == "expiry") for label in ("first", "second", "expiry")],
            **{label: result_hash(replay / label) for label in ("cross", "hidden1", "hidden2")})
        rows[code] = entry
    return rows


def verify(root):
    plan = (cases.HERE / "PLAN.md").read_text()
    for batch in cases.WINDOWS:
        if manifest(root / "fixtures" / batch) not in plan:
            raise ValueError(f"{batch} differs from the original case manifest")
    data = score.load(cases.HERE / "results.json")
    if digest(record(root, data)) != digest(data):
        raise ValueError("Archived evidence differs from the published comparison")
    score.report(data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    verify(parser.parse_args().archive)
