"""Preview companion to v0.3.0.dev4. Compare a delivery with a separately pinned handoff.

Use the original export when creating a receipt. Keep the printed receipt digest
outside the handoff. A comparison cannot replace replay of the archived analysis.
"""
import argparse
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path

import pandas as pd

from ds_workbench import compare_registered_exports, review_registered_experiment
from ds_workbench.cli import INPUT_ERRORS, _load, _read_json
from ds_workbench.core.protocol import canonical, check_protocol, is_digest, review_digest

SCHEMA = "ds_workbench.handoff.v1"


def _hash(value):
    return sha256(canonical(value).encode("ascii")).hexdigest()


def _decimal(token):
    # Decimal.normalize() can round to the active context. Strip insignificant
    # zeros explicitly, preserving all digits from the validated CSV token.
    value = Decimal(token.strip())
    if not value:
        return [0, "0", 0]
    sign, digits, exponent = value.as_tuple()
    coefficient = "".join(map(str, digits))
    trimmed = coefficient.rstrip("0")
    return [sign, trimmed, exponent + len(coefficient) - len(trimmed)]


def fingerprint(export, assignments, report, pin, *, issuing):
    """Use the same strict CSV parser, plan checks and numeric rules as ds-review."""
    plan = report["protocol"]
    check_protocol(plan, pin)
    if report["protocol_sha256"] != pin or report["review_sha256"] != review_digest(report):
        raise ValueError("Report integrity check failed")
    log = _load(assignments, plan, log=True)
    data = _load(export, plan, raw=True)
    # Both fingerprints assume that the full unit-to-arm mapping is unchanged.
    # Require reconciliation even when only one of the two exports is available.
    compare_registered_exports(data, data, assignments=log, protocol=plan, protocol_sha256=pin)
    metric = plan["outcome"]
    if issuing:
        # Replay against the same in-memory export before writing any receipt.
        numeric = data.copy()
        numeric[metric] = pd.to_numeric(data[metric], errors="raise")
        rerun = review_registered_experiment(numeric, assignments=log, protocol=plan,
                                             protocol_sha256=pin, snapshot=report["parameters"]["snapshot"])
        if canonical(rerun) != canonical(report):
            raise ValueError("Original report did not reproduce")
    units = data[plan["unit"]].tolist()
    pairs = sorted((unit, _decimal(value)) for unit, value in zip(units, data[metric]))
    return dict(schema=SCHEMA, protocol_sha256=pin, review_sha256=report["review_sha256"],
                order_sha256=_hash(units), outcomes_sha256=_hash(pairs))


def compare(receipt, receipt_pin, candidate):
    if (not is_digest(receipt_pin) or _hash(receipt) != receipt_pin or receipt.keys() != candidate.keys()
            or any(receipt[k] != candidate[k] for k in ("schema", "protocol_sha256", "review_sha256"))
            or not all(is_digest(receipt[k]) for k in ("order_sha256", "outcomes_sha256"))):
        raise ValueError("Receipt does not match the retained digest, report or protocol")
    order = candidate["order_sha256"] != receipt["order_sha256"]
    values = candidate["outcomes_sha256"] != receipt["outcomes_sha256"]
    status = "values_and_order" if values and order else "values" if values else "order" if order else "same"
    return dict(status=status, outcomes_changed=values, order_changed=order,
                summary="Input comparison only. Replay the original report separately. "
                        "A difference cannot establish the count, identities or cause.")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("create", "compare"))
    parser.add_argument("export", type=Path)
    parser.add_argument("--assignments", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--protocol-sha256", required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--receipt-sha256", help="Digest retained separately at creation. Required to compare.")
    args = parser.parse_args(argv)
    issuing = args.action == "create"
    if issuing == (args.receipt_sha256 is not None):
        parser.error("Provide --receipt-sha256 only for compare, where it is required.")
    try:
        candidate = fingerprint(args.export, args.assignments, _read_json(args.report),
                                args.protocol_sha256, issuing=issuing)
        if issuing:
            with args.receipt.open("x", encoding="utf-8") as file:
                file.write(json.dumps(candidate, indent=2, sort_keys=True) + "\n")
            print(_hash(candidate))
            return 0
        result = compare(_read_json(args.receipt), args.receipt_sha256, candidate)
    except INPUT_ERRORS:
        print(json.dumps({"status": "invalid", "summary": "Check the pins, files and registered roster. "
                          "Creation requires an exact replay and a new receipt path."}))
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0 if result["status"] == "same" else 3


if __name__ == "__main__":
    raise SystemExit(main())
