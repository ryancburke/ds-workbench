"""Verify the sealed evidence bundle. Read program files only as text."""
import argparse
from hashlib import sha256
from pathlib import Path

from . import cases, score, transfer
from benchmarks.maturity.cases import checksum, manifest

RATINGS = ("aggregate_state", "no_retest", "notes_pass")
OUTPUTS = ("results.json", "state.json", "audit.json")


def digest(folder):
    if not all((folder / k).is_file() for k in OUTPUTS):
        return None
    hashes = {k: checksum(folder / k) for k in OUTPUTS}
    return sha256(score.canonical(hashes).encode()).hexdigest()


def record(root, ratings):
    """Combine file evidence with separately assessed manual fields."""
    data = {"seats": {}, "answers": {}}

    def add(folder):
        if not digest(folder):
            return None
        obj = {k: score.load(folder / f"{k}.json") for k in ("results", "audit")}
        lookup = score.token(obj)
        if not score.match(data["answers"].setdefault(lookup, obj), obj):
            raise ValueError("Answer key collision")
        return lookup

    for code in cases.SEATS:
        base = root / "submissions" / code
        folders = [base / str(i) for i in range(1, 4)]
        programs = [p / "investigate.py.txt" for p in folders]
        states = [p / "state.json" for p in folders]
        row = {k: ratings[code][k] for k in RATINGS}
        row.update(carry=sha256(cases.author(code)["run.py.txt"].encode()).hexdigest(),
                   submissions=[manifest(p) if p.is_dir() else None for p in folders],
                   programs=[checksum(p) if p.is_file() else None for p in programs],
                   lines=[score.lines(p.read_text()) if p.is_file() else None for p in programs],
                   state_bytes=[p.stat().st_size if p.is_file() and type(score.load(p)) is dict else 0
                                for p in states],
                   submitted=[add(p) for p in folders], output_digests=[digest(p) for p in folders])
        for trial in ("repeat", "probe"):
            replays = [root / "replays" / code / trial / str(i) for i in range(1, 4)]
            row[trial] = [add(p) for p in replays]
            row[trial + "_digests"] = [digest(p) for p in replays]
        data["seats"][code] = row
    return data


def verify(root):
    data = score.load(cases.HERE / "results.json")
    if not score.match(record(root, data["seats"]), data):
        raise ValueError("Response files differ from recorded evidence")
    plan = (cases.HERE / "PLAN.md").read_text()
    for trial in ("study", "probe"):
        if manifest(root / "fixtures" / trial) not in plan:
            raise ValueError(f"{trial} packets differ from the frozen plan")
    if not score.match(transfer.summary(root), score.load(cases.HERE / "transfer.json")):
        raise ValueError("Portability check differs from recorded evidence")
    score.report(data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    verify(parser.parse_args().archive)
