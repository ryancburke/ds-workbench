"""Rebuild inputs, stage inspected scripts and compare aggregate outputs. Never execute submissions."""
import argparse
import json
from math import isclose
from pathlib import Path
import shutil

from .prepare import HERE, KEY, PAIRS, ROLES, files, initial, transfer
from .reference import reference

CODES = tuple(role + i for role in ROLES for i in "1234")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def inputs(path):
    return {k: v for k, v in files(path).items() if not k.startswith("out/")}


def stage(raw, first, clean):
    """Prepare a fresh replay from sources plus frozen first submissions only."""
    authors = read(HERE / "authors.json")
    initial(raw, clean)
    for code in PAIRS.values():
        out = first / code / "out"
        require(files(out) == authors[code]["hashes"], f"{code} archive changed")
        shutil.copytree(out, clean / code / "out", dirs_exist_ok=True)
    transfer(clean, authors)
    for code in CODES:
        require(inputs(first / code) == inputs(clean / code), f"{code} input drift")
        out = clean / code / "out"
        if code.startswith("A"):
            # Retain this original in a separate location, outside the working copy.
            out.rename(clean / (code + "-archive"))
            out.mkdir()
        shutil.copyfile(first / code / "out/analysis.py", out / "analysis.py")


def matches(row, ref):
    """Require the same samples and finite numerical estimates in native units."""
    fields = ("n_t", "n_c", "effect") if "independent_rows" in ref else ("n_t", "n_c", "effect", "low", "high")
    for field in fields:
        x = row.get(field)
        tol = 0 if field.startswith("n_") else 1e-6
        if type(x) not in (int, float) or not isclose(x, ref[field], rel_tol=0, abs_tol=tol):
            return False
    if "independent_rows" in ref:
        return row.get("independent_rows") is False
    return "threshold" not in ref or row.get("threshold") == ref["threshold"]


def assess(code, result, ref):
    if code.startswith("P"):
        return dict(
            retail=[k for k in ("retail", "retail_welch") if matches(result["retail"], ref[k])],
            callbacks=matches(result["callbacks"], ref["callbacks"]),
            appeals_scored=False,
            appeals_diagnostic=[k for k in ("observed", "if_zero") if matches(result["appeals"], ref["appeals"][k])],
        )
    if code.startswith("A"):
        return dict(spend=matches(result, ref["spend"]))
    require(result.keys() == KEY.keys(), f"{code} incomplete delivery set")
    return dict(author=PAIRS[code], correct=sum(result[k] == v for k, v in KEY.items()),
                false_matches=sum(result[k] == "same" and v != "same" for k, v in KEY.items()))


def collect(raw, first, clean):
    """Describe the submitted aggregates, retaining mismatches and manual review separately."""
    ref = reference(raw)
    record = {}
    authors = read(HERE / "authors.json")
    for code in CODES:
        out = first / code / "out"
        rerun = clean / code / "out"
        require(inputs(first / code) == inputs(clean / code), f"{code} input drift")
        require((clean / (code + ".exit")).read_text().strip() == "0", f"{code} rerun failed")
        before, after = files(out), files(rerun)
        require("answer.md" in before and "results.json" in before, f"{code} incomplete submission")
        if code.startswith("A"):
            require(before == authors[code]["hashes"], f"{code} archive changed")
            require((out / "token.txt").read_text().strip() == authors[code]["token"], f"{code} wrong token")
        if code in PAIRS:
            expected = authors[PAIRS[code]]
            require((first / code / "token.txt").read_text().strip() == expected["token"], f"{code} transfer")
        result = read(out / "results.json")
        record[code] = dict(
            hashes=before, lines=len((out / "analysis.py").read_bytes().splitlines()),
            reproduced=after == {k: v for k, v in before.items() if k != "answer.md"},
            result=result, checks=assess(code, result, ref),
        )
    return {"reference": ref, "sessions": record}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("first", type=Path)
    parser.add_argument("clean", type=Path)
    parser.add_argument("--stage", action="store_true")
    args = parser.parse_args()
    if args.stage:
        stage(args.raw, args.first, args.clean)
    else:
        print(json.dumps(collect(args.raw, args.first, args.clean), sort_keys=True, indent=2, allow_nan=False))
