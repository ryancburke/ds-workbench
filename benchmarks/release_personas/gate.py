"""Check recorded model exercises before release. Offline. Never run model-generated code."""
import argparse
import json
import math
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from ds_workbench import __version__

from .prepare import HERE, PROBES, SLOTS, commitment, digest, prepare

ROOT = HERE.parents[1]
RECEIPT_TICKETS = {"P17", "C64", "M52", "L28"}
FIELDS = ("decision", "effect", "low", "high", "p")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read(path):
    def unique(pairs):
        require(len(dict(pairs)) == len(pairs), f"Duplicate key in {path.name}")
        return dict(pairs)

    data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)
    require(isinstance(data, dict), f"Expected an object in {path.name}")
    return data


def package_files():
    files = [ROOT / "config.py", ROOT / "databricks_client.py"]
    # pyproject includes only the top-level workbench package alongside the recursive packages.
    files.extend((ROOT / "workbench").glob("*.py"))
    for folder in ("ds_workbench", "skills"):
        files.extend(p for p in (ROOT / folder).rglob("*") if p.suffix in {".py", ".json"})
    return {p.relative_to(ROOT).as_posix(): digest(p.read_bytes()) for p in files}


def release_digest():
    files = package_files()
    for path in (ROOT / "pyproject.toml", HERE / "queue-key.json", *HERE.glob("*.py")):
        files[path.relative_to(ROOT).as_posix()] = digest(path.read_bytes())
    return commitment(files)


def is_hash(value):
    return isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value) is not None


def equivalent(value, expected, field):
    if field == "decision":
        return value == expected
    return (type(value) in (float, int) and math.isfinite(value)
            and (field != "p" or 0 <= value <= 1)
            and math.isclose(value, expected, abs_tol=0. if field == "p" else 1e-8, rel_tol=1e-8))


def differences(results, reference):
    """Report each case once, including estimates leaked on withheld decisions."""
    require(isinstance(results, dict) and results.keys() == reference.keys(), "Incomplete case set")
    errors = []
    for case, expected in reference.items():
        row = results[case]
        require(isinstance(row, dict) and isinstance(row.get("decision"), str) and row["decision"],
                f"Missing decision for {case}")
        if (row.keys() != expected.keys()
                or any(not equivalent(row[key], target, key) for key, target in expected.items())):
            errors.append(case)
    return errors


def check(record, *, tag=None, wheel=None):
    """A baseline error is evidence. Missing runs or an unresolved Workbench failure stop release."""
    require(record["version"] == __version__, "Wrong release version")
    require(tag is None or tag == f"v{__version__}", "Tag does not match the candidate version")
    require(record["source_sha256"] == release_digest(), "Product or exercise changed since testing")
    require(is_hash(record["wheel_sha256"]), "Missing tested wheel digest")
    if wheel is not None:
        require(digest(wheel.read_bytes()) == record["wheel_sha256"], "Wheel differs from the tested build")
    labels = record["models"]
    require(isinstance(labels, dict) and set(labels) == set(SLOTS)
            and all(isinstance(s, str) and s.strip() for s in labels.values())
            and len({s.strip().casefold() for s in labels.values()}) == len(SLOTS), "Two model names required")
    require(type(record["seed"]) is int, "Invalid seed")
    with TemporaryDirectory() as tmp:
        manifest = prepare(Path(tmp) / "control", record["seed"])
    require(commitment(manifest) == record["packets_sha256"], "Inputs or instructions changed")
    sessions = record["sessions"]
    require(isinstance(sessions, dict) and sessions.keys() == manifest.keys(), "Incomplete paired sessions")
    runtime = record["runtime"]
    require(isinstance(runtime, dict) and runtime.get("ds_workbench") == __version__
            and all(isinstance(runtime.get(k), str) and runtime[k] for k in ("numpy", "pandas", "python", "scipy")),
            "Missing runtime versions")
    queue = read(HERE / "queue-key.json")
    refresh = {k: {"decision": v} for k, v in PROBES.items()}
    failures = {}
    for name, row in sessions.items():
        _, job, method = name.split("-")
        require(isinstance(row, dict) and row["brief_checked"] is True and row["rerun_matches"] is True, f"Unverified session {name}")
        require(all(is_hash(row.get(k)) for k in ("brief_sha256", "script_sha256", "reruns_sha256"))
                and type(row["source_lines"]) is int and row["source_lines"] > 0, f"Missing evidence for {name}")
        if job == "refresh" and method == "workbench":
            require(row.get("direct") == PROBES, f"Missing or failed direct comparisons for {name}")
        if job == "queue" and method == "workbench":
            expected = {k for k, v in queue.items() if v["decision"] != "scope"}
            reports = row.get("replayed_reports")
            require(isinstance(reports, dict) and set(reports) == expected
                    and all(map(is_hash, reports.values())), f"Missing replay evidence for {name}")
            issued = row.get("issued_receipts")
            require(isinstance(issued, dict) and issued.keys() == RECEIPT_TICKETS
                    and all(map(is_hash, issued.values())) and len(set(issued.values())) == len(issued),
                    f"Missing or invalid prospective receipts for {name}")
        errors = differences(row["results"], queue if job == "queue" else refresh)
        if errors:
            failures[name] = errors
    require(not any(name.endswith("-workbench") for name in failures), f"Resolve Workbench failures {failures}")
    return failures


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tag", help="Proposed v-prefixed release tag")
    parser.add_argument("--wheel", type=Path, help="Require a byte match with the tested wheel")
    parser.add_argument("--record", type=Path, default=HERE / "records" / f"{__version__}.json")
    args = parser.parse_args()
    try:
        failures = check(read(args.record), tag=args.tag, wheel=args.wheel)
    except (OSError, KeyError, TypeError, ValueError, OverflowError) as exc:
        parser.error(f"Release persona check failed. {exc}")
    print(f"Verified the paired persona record for {__version__}. Baseline discrepancies {failures}")


if __name__ == "__main__":
    main()
