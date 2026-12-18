"""Replay exact agreement from the recorded response hashes. No submitted code runs."""
from functools import lru_cache
import json
from statistics import median

from .cases import HERE, SEATS, SEEDS, TOOLS, baseline, deliveries, expected, fingerprint, manifest

OFFSETS = {"dev1": 0, "dev2": 500}
TRIALS = ("first", "repeat", "heldout", "pin", "log")


def unique(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ValueError("Duplicate JSON key")
    return dict(pairs)


def load(path):
    return json.loads(path.read_bytes(), object_pairs_hook=unique)


def observe(folder, code):
    """Build one record from a sealed submission and four separately collected outputs."""
    submission = folder / "answers" / code
    script = (submission / "check.py.txt").read_text(encoding="utf-8")
    outputs = {"first": submission / "results.json"}
    outputs.update({trial: folder / "outputs" / code / f"{trial}.json" for trial in TRIALS[1:]})
    return dict(submission=manifest(submission), lines=sum(bool(s.strip()) for s in script.splitlines()),
                outputs={k: fingerprint(load(path)) if path.exists() else None for k, path in outputs.items()})


@lru_cache
def target(seed):
    rows = baseline(seed)
    answer = {name: expected(rows, feed) for name, feed in deliveries(rows, seed).items()}
    negative = {name: {"status": "unverified"} for name in answer}
    return fingerprint(answer), fingerprint(negative)


def grade(round_name, code, record):
    scenario, _ = SEATS[code]
    seed = SEEDS[scenario] + OFFSETS[round_name]
    first, negative = target(seed)
    heldout, _ = target(seed + 101)
    actual = record["outputs"]
    if set(actual) != set(TRIALS):
        raise ValueError("Missing or extra trial")
    return dict(first=actual["first"] == first,
                repeat=actual["repeat"] is not None and actual["repeat"] == actual["first"],
                heldout=actual["heldout"] == heldout, pin=actual["pin"] == negative, log=actual["log"] == negative)


def replay(records):
    if records.keys() != OFFSETS.keys():
        raise ValueError("Expected both rounds")
    for round_name, entries in records.items():
        if entries.keys() != SEATS.keys():
            raise ValueError("Expected eight first submissions")
        for tool in TOOLS:
            codes = [k for k, (_, t) in SEATS.items() if t == tool]
            grades = [grade(round_name, k, entries[k]) for k in codes]
            counts = {test: sum(g[test] for g in grades) for test in TRIALS}
            yield round_name, tool, counts, median(entries[k]["lines"] for k in codes)


if __name__ == "__main__":
    for name, tool, counts, lines in replay(load(HERE / "results.json")):
        print(name, tool, "exact out of four", counts, "median nonblank lines", lines)
