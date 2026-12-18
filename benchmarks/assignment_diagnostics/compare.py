"""Measure the installed wheel alone on the frozen packets. Does not read submissions."""
import argparse
import json
from pathlib import Path

import pandas as pd

from ds_workbench import __version__, compare_handoff_receipt, compare_registered_exports


def check(packet):
    def read(path):
        return pd.read_csv(path, dtype="string", keep_default_na=False)

    shared = dict(assignments=read(packet / "roster.csv"),
                  protocol_sha256=(packet / "plan.pin").read_text().strip())
    archive = (packet / "original.csv").exists()
    if archive:
        original = read(packet / "original.csv")
        shared.update(protocol=json.loads((packet / "plan.json").read_text()))
    else:
        shared.update(report=json.loads((packet / "evidence.json").read_text()),
                      receipt_sha256=(packet / "receipt.pin").read_text().strip())

    results = {}
    for path in sorted((packet / "feeds").glob("*.csv")):
        current = read(path)
        try:
            if archive:
                result = compare_registered_exports(original, current, **shared)
                order, values = bool(result["moved_units"]), bool(result["changed_outcomes"])
            else:
                result = compare_handoff_receipt(current, **shared)
                order, values = result["order_changed"], result["outcomes_changed"]
        except ValueError as exc:
            fields = dict(getattr(exc, "diagnostics", {}))
            if fields and fields.pop("source") != "replacement":
                raise
            results[path.name] = dict(status="reject", **fields)
        else:
            results[path.name] = dict(status=("same", "order", "values", "both")[order + 2 * values])
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("batches", type=Path)
    root = parser.parse_args().batches
    print(__version__)
    for split in ("visible", "heldout"):
        key = json.loads((root / split / "key.json").read_text())
        for setting, expected in key.items():
            observed = check(root / split / setting / "Workbench")
            if observed.keys() != expected.keys():
                raise ValueError("Missing or unexpected delivery")
            decisions = sum(observed[k]["status"] == v["status"] for k, v in expected.items())
            exact = sum(json.dumps(observed[k], sort_keys=True) == json.dumps(v, sort_keys=True)
                        for k, v in expected.items() if v["status"] == "reject")
            print(split, setting, decisions, "correct decisions,", exact, "exact diagnoses")
