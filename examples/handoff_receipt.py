"""Compatibility entry point for dev4 practice commands run with the current package.

New registered JSON reviews automatically include eligible receipts. Replaying a historical
report requires the original Workbench and dependency versions.
"""
import argparse
import json
from pathlib import Path

from ds_workbench import AssignmentError, compare_handoff_receipt, receipt_digest, review_registered_handoff
from ds_workbench.cli import INPUT_ERRORS, _load, _read_json
from ds_workbench.core.protocol import canonical, check_protocol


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
        report = _read_json(args.report)
        plan = report["protocol"]
        check_protocol(plan, args.protocol_sha256)
        frame = _load(args.export, plan, raw=True)
        log = _load(args.assignments, plan, log=True)
        if issuing:
            rerun, candidate = review_registered_handoff(
                frame, assignments=log, protocol=plan, protocol_sha256=args.protocol_sha256,
                snapshot=report["parameters"]["snapshot"])
            if candidate is None or canonical(report) != canonical(rerun):
                raise ValueError("Original report did not reproduce or inputs were incomplete")
            with args.receipt.open("x", encoding="utf-8") as file:
                file.write(json.dumps(candidate, indent=2, sort_keys=True) + "\n")
            print(receipt_digest(candidate))
            return 0
        result = compare_handoff_receipt(
            frame, assignments=log, report=report, protocol_sha256=args.protocol_sha256,
            receipt=_read_json(args.receipt), receipt_sha256=args.receipt_sha256)
    except AssignmentError as exc:
        print(json.dumps(exc.as_invalid(), sort_keys=True))
        return 2
    except INPUT_ERRORS:
        print(json.dumps({"status": "invalid", "summary": "Check the pins, files and registered roster. "
                          "Creation requires an exact replay and a new receipt path."}))
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0 if result["status"] == "same" else 3


if __name__ == "__main__":
    raise SystemExit(main())
