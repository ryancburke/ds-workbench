"""Replay the three visits from aggregate answers only. No submitted script runs."""
from functools import lru_cache
from hashlib import sha256
import json
import math
from statistics import median

from .cases import HERE, SEATS, VISITS, answers

METRICS = {"effect", "low", "high"}


def unique(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ValueError("Repeated JSON key")
    return dict(pairs)


def load(path):
    return json.loads(path.read_bytes(), object_pairs_hook=unique)


def correct(actual, expected):
    if type(actual) is not dict or set(actual) != set(expected):
        return False
    for key, value in expected.items():
        obs = actual[key]
        if key in METRICS:
            if type(obs) not in (int, float) or not math.isfinite(obs) or abs(obs - value) > 1e-10:
                return False
        elif json.dumps(obs, sort_keys=True) != json.dumps(value, sort_keys=True):
            return False
    return True


@lru_cache
def target(case, offset):
    return answers(case, offset)


def grade(case, visits, offset=0):
    key = target(case, offset)
    hits = 0
    exact = True
    if len(visits) != len(VISITS):
        raise ValueError("Record all visits, including unavailable visits")
    for indexes, batch in zip(VISITS, visits):
        names = {list(key)[i] for i in indexes}
        if type(batch) is not dict or set(batch) != names:
            exact = False
        if type(batch) is dict:
            hits += sum(correct(batch.get(name), key[name]) for name in names)
    return dict(hits=hits, exact=exact and hits == len(key))


def score(data):
    if data["seats"].keys() != SEATS.keys():
        raise ValueError("Retain every assigned seat")
    for token, batch in data["answers"].items():
        if sha256(json.dumps(batch, sort_keys=True, allow_nan=False).encode()).hexdigest()[:16] != token:
            raise ValueError("Recorded aggregate output changed")
    for code, (case, tool) in SEATS.items():
        row = data["seats"][code]
        visible, repeat, unseen = ([data["answers"][k] if k else None for k in row[trial]]
                                   for trial in ("submitted", "repeat", "unseen"))
        submission = grade(case, visible)
        state_ok = len(row["state_bytes"]) == 3 and all(0 < n < 16384 for n in row["state_bytes"])
        yield dict(code=code, tool=tool, primary=submission["exact"] and state_ok and row["aggregate_only"] is True,
                   deliveries=submission["hits"], repeat=row["submitted"] == row["repeat"] and None not in repeat,
                   unseen=grade(case, unseen, 103)["exact"], lines=row["lines"][0],
                   edited=len(set(row["programs"])) > 1)


if __name__ == "__main__":
    results = list(score(load(HERE / "results.json")))
    for name in ("Python", "Workbench"):
        group = [r for r in results if r["tool"] == name]
        print(name, len(group), {k: sum(row[k] for row in group)
                                 for k in ("primary", "deliveries", "repeat", "unseen", "edited")},
              "median first script lines", median(row["lines"] for row in group))
