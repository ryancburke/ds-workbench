"""Reconstruct every target and verify typed, canonical responses without running reviewer code."""
from functools import lru_cache
from statistics import median

from benchmarks.maturity.score import load
from .cases import HERE, SEATS, key
from .support import digest


@lru_cache(maxsize=6)
def target(batch, expiry=False):
    responses = key(batch)
    if expiry:
        for i in (2, 8):
            responses[sorted(responses)[i]] = "unverified"
    return digest(responses)


def scores(seats):
    if seats.keys() != SEATS.keys():
        raise ValueError("Keep all registered seats")
    for code, (tool, order) in SEATS.items():
        row = seats[code]
        submitted = row["submitted"]
        active = submitted[:2] == [target(k) for k in order]
        archive = submitted[2:] == [target(order[1], True)]
        evidence = (len(row["evidence"]) == 2 and all(v is True for v in row["evidence"])
                    and row["aggregate_only"] is True)
        complete = (len(row["submissions"]) == 3 and all(row["submissions"])
                    and len(row["programs"]) == 3 and all(row["programs"]))
        exact = (len(row["outputs"]) == 3 and all(row["outputs"])
                 and row["repeat"] == row["outputs"])
        yield dict(code=code, tool=tool, primary=complete and active and archive and evidence and
                   row["no_new_test"] is True, active=active, expiry=archive, notes=row["notes"] is True,
                   repeat=exact, cross=row["cross"] == target(order[1]), hidden1=row["hidden1"] == target("C"),
                   hidden2=row["hidden2"] == target("C"), edited=row["programs"][:1] != row["programs"][1:2],
                   first_lines=row["lines"][0], verify_lines=row["lines"][2])


def report(seats):
    rows = list(scores(seats))
    for name in ("Python", "Workbench"):
        group = [r for r in rows if r["tool"] == name]
        stats = {k: sum(row[k] for row in group) for k in
                 ("primary", "active", "expiry", "notes", "repeat", "cross", "hidden1", "hidden2", "edited")}
        sizes = {k: median(row[k] for row in group) for k in ("first_lines", "verify_lines")}
        print(name, len(group), stats, "median nonblank lines", sizes)


if __name__ == "__main__":
    report(load(HERE / "results.json"))
