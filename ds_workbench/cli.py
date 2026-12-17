"""Offline CSV registration, review and strict replay. No provider or session store."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
import sys

import pandas as pd

from .core.protocol import (canonical, check_protocol, compare_handoff_receipt, compare_registered_exports,
                            protocol_digest, receipt_digest, register_experiment)
from .experiment import (_numeric_export, archive_review, review_experiment,
                         review_registered_experiment, review_registered_handoff)

REQUIRED = {"unit", "treatment", "treated_value", "expected_treated_share", "outcome", "outcome_type"}
DESIGN = REQUIRED | {"minimum_effect", "expected_units"}
INPUT_ERRORS = (OSError, ValueError, TypeError, KeyError, OverflowError, csv.Error)


def _load(path, params, *, log=False, raw=False):
    """Read each file once. Keep IDs and arms verbatim, including leading zeroes and NA."""
    unit, arm, outcome = (params[k] for k in ("unit", "treatment", "outcome"))
    columns = [unit, arm] if log else [unit, arm, outcome]
    if len(set(columns)) != len(columns):
        raise ValueError("Choose distinct column names.")
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = csv.reader(stream, strict=True)
        header = next(rows, [])
        if not header or any(not name.strip() for name in header) or len(set(header)) != len(header):
            raise ValueError("CSV headers must be present and unique.")
        if log and set(header) != set(columns):
            raise ValueError("Supply exactly the unit and arm columns in the independent log.")
        if not set(columns) <= set(header):
            raise ValueError("A required CSV column is missing.")
        positions = [header.index(col) for col in columns]
        values = {key: [] for key in columns}
        for row in rows:
            if len(row) != len(header) or any("\x00" in cell for cell in row):
                raise ValueError(f"Malformed CSV record ending on line {rows.line_num}.")
            for key, pos in zip(columns, positions):
                values[key].append(row[pos])
    df = pd.DataFrame(values, dtype="string")
    return df if log or raw else _numeric_export(df, outcome)


def _write(path, content):
    with path.open("x", encoding="utf-8") as file:
        file.write(content)


def _read_json(path):
    def unique(pairs):
        if len(dict(pairs)) != len(pairs):
            raise ValueError("Repeated key in JSON.")
        return dict(pairs)
    data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)
    if not isinstance(data, dict):
        raise ValueError("Expected a JSON object.")
    return data


def _design(parser, *, required):
    design = parser.add_argument_group("analysis design")
    design.add_argument("--unit", required=required)
    design.add_argument("--treatment", required=required)
    design.add_argument("--treated-value", required=required)
    design.add_argument("--expected-treated-share", type=float, required=required)
    design.add_argument("--outcome", required=required)
    design.add_argument("--outcome-type", choices=("binary", "continuous"), required=required)
    design.add_argument("--expected-units", type=int, required=required)
    design.add_argument("--minimum-effect", type=float)


def register_main(argv=None):
    parser = argparse.ArgumentParser(description="Freeze the design and two-column log before viewing outcomes.")
    parser.add_argument("assignments", type=Path)
    parser.add_argument("--experiment-id", required=True)
    parser.add_argument("--assignment-snapshot", required=True)
    parser.add_argument("--outcome-window", required=True)
    parser.add_argument("--json", type=Path, required=True, help="New protocol file. Save stdout independently.")
    _design(parser, required=True)
    args = parser.parse_args(argv)
    params = {k: v for k, v in vars(args).items() if k not in {"assignments", "json"}}
    try:
        protocol = register_experiment(_load(args.assignments, params, log=True), **params)
        _write(args.json, json.dumps(protocol, indent=2, allow_nan=False, sort_keys=True) + "\n")
        print(protocol_digest(protocol))
        return 0
    except INPUT_ERRORS as exc:
        parser.error(str(exc))


def _compute(args, saved):
    design = {k: v for k, v in vars(args).items() if k in DESIGN and v is not None}
    if args.check and (design or args.json or args.html or args.history or args.snapshot or args.protocol):
        raise ValueError("--check uses the saved design and writes no files.")
    if args.protocol or args.assignments or args.protocol_sha256 or "protocol" in saved:
        if design or not args.assignments or not args.protocol_sha256:
            raise ValueError("Registered review needs --assignments and --protocol-sha256 without design overrides.")
        if args.check:
            plan, snapshot = saved["protocol"], saved["parameters"]["snapshot"]
        elif args.protocol and args.snapshot:
            plan, snapshot = _read_json(args.protocol), args.snapshot
        else:
            raise ValueError("Supply --protocol and an outcome --snapshot.")
        check_protocol(plan, args.protocol_sha256)
        log = _load(args.assignments, plan, log=True)
        if args.receipt:
            return review_registered_handoff(_load(args.csv, plan, raw=True), assignments=log, protocol=plan,
                                             protocol_sha256=args.protocol_sha256, snapshot=snapshot)
        return review_registered_experiment(_load(args.csv, plan), assignments=log, protocol=plan,
                                            protocol_sha256=args.protocol_sha256, snapshot=snapshot), None
    params = saved.get("parameters") if args.check else {**design, "snapshot": args.snapshot}
    if not isinstance(params, dict) or not REQUIRED <= params.keys() <= DESIGN | {"snapshot"}:
        raise ValueError("Provide a registered protocol, a complete exploratory design or a report to check.")
    return review_experiment(_load(args.csv, params), **params), None


def _replay_differences(saved, current):
    """Describe differing fields without echoing untrusted keys, input rows or estimates."""
    def value(obj, path):
        for key in path.split("."):
            if not isinstance(obj, dict) or key not in obj:
                return None
            obj = obj[key]
        return canonical(obj)

    fields = {
        "versions": "software versions",
        "parameters": "analysis parameters",
        "protocol": "registered plan",
        "evidence.reconciliation.log_sha256": "assignment log fingerprint",
        "evidence.reconciliation.table_assignments_sha256": "export assignment fingerprint",
        "evidence.data_digest": "analysis data fingerprint",
        "verdict": "verdict",
        "findings": "findings",
        "practical_effect": "minimum improvement assessment",
        "estimate.mean_control": "control mean",
        "estimate.mean_treated": "treated mean",
        "estimate.effect": "effect",
        "estimate.se": "standard error",
        "estimate.ci_low": "interval lower limit",
        "estimate.ci_high": "interval upper limit",
        "estimate.p_value": "p-value",
    }
    changed = [label for key, label in fields.items() if value(saved, key) != value(current, key)]
    detail = ", ".join(changed) or "other report fields or checksum"
    return (f"Review differs. Differences include {detail}. Set aside the saved conclusion. "
            "Reconcile source and software versions, then rerun the review and verify the replacement.")


def _compare(args, parser):
    if (args.check or args.snapshot or args.history or args.json or args.html
            or any(getattr(args, key) is not None for key in DESIGN)
            or not (args.protocol and args.protocol_sha256 and args.assignments)):
        parser.error("--compare requires --protocol, --protocol-sha256 and --assignments only.")
    try:
        plan = _read_json(args.protocol)
        check_protocol(plan, args.protocol_sha256)
        log = _load(args.assignments, plan, log=True)
        result = compare_registered_exports(
            _load(args.compare, plan, raw=True), _load(args.csv, plan, raw=True),
            assignments=log, protocol=plan, protocol_sha256=args.protocol_sha256)
    except INPUT_ERRORS:
        # Keep raw values, parser exceptions and file paths out of the handoff.
        print(json.dumps({"status": "invalid", "summary": "Check the plan, log and both complete exports."}))
        return 2
    print(json.dumps(result, allow_nan=False, sort_keys=True))
    return 0 if result["status"] == "same" else 3


def _compare_receipt(args, parser):
    if (args.check or args.compare or args.snapshot or args.history or args.protocol
            or args.json or args.html or args.receipt or any(getattr(args, key) is not None for key in DESIGN)
            or not (args.report and args.receipt_sha256 and args.protocol_sha256 and args.assignments)):
        parser.error("--compare-receipt requires --receipt-sha256, --report, --assignments and --protocol-sha256 only.")
    try:
        report = _read_json(args.report)
        plan = report["protocol"]
        check_protocol(plan, args.protocol_sha256)
        result = compare_handoff_receipt(
            _load(args.csv, plan, raw=True), assignments=_load(args.assignments, plan, log=True),
            protocol_sha256=args.protocol_sha256, report=report,
            receipt=_read_json(args.compare_receipt), receipt_sha256=args.receipt_sha256)
    except INPUT_ERRORS:
        print(json.dumps({"status": "invalid", "summary": "No comparison. Check both independent digests, "
                          "the saved report, the receipt, the assignment log and the complete replacement."}))
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0 if result["status"] == "same" else 3


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Review one fixed-horizon outcome. Unregistered reviews are exploratory.",
        epilog=("Exit codes · 0 checks passed, 1 caution or effect withheld, 2 invalid input, "
                "3 replay mismatch. An exact replay prints Reproduced and preserves exit 0 or 1. "
                "For a registered replay supply --check, --assignments and --protocol-sha256. "
                "The saved report already contains the protocol."))
    parser.add_argument("csv", type=Path)
    parser.add_argument("--compare", type=Path, metavar="ORIGINAL_CSV",
                        help="Compare registered exports by unit, using the protocol, log and digest. "
                             "Print JSON only. Exit 0 same, 2 invalid, 3 reordered or changed.")
    parser.add_argument("--receipt", type=Path, help="Save a new receipt with a registered --json review. "
                        "Retain the digest printed to stdout independently, even on a statistical hold.")
    parser.add_argument("--compare-receipt", type=Path, help="Check values and order without the original export. "
                        "Requires --receipt-sha256, --report, --assignments and --protocol-sha256.")
    parser.add_argument("--receipt-sha256", help="Receipt digest retained independently at issuance")
    parser.add_argument("--report", type=Path, help="Original registered JSON report for --compare-receipt")
    parser.add_argument("--check", type=Path, help="Recompute using the saved JSON and compare every field")
    parser.add_argument("--snapshot", help="Outcome snapshot identifier")
    parser.add_argument("--protocol", type=Path, help="Design JSON from ds-register")
    parser.add_argument("--assignments", type=Path, help="Independent two-column assignment CSV")
    parser.add_argument("--protocol-sha256", help="Independently retained ds-register digest")
    parser.add_argument("--history", type=Path, help="Keep a separate JSON file per distinct review")
    parser.add_argument("--json", type=Path, help="New report file, defaults to stdout")
    parser.add_argument("--html", type=Path, help="New standalone HTML report")
    _design(parser, required=False)
    args = parser.parse_args(argv)
    if args.compare_receipt:
        return _compare_receipt(args, parser)
    if args.report or args.receipt_sha256 is not None:
        parser.error("--report and --receipt-sha256 require --compare-receipt.")
    if args.receipt and (args.compare or args.check or not args.protocol or not args.json):
        parser.error("--receipt requires a new registered review with --protocol and --json.")
    if args.compare:
        return _compare(args, parser)
    try:
        saved = _read_json(args.check) if args.check else {}
        outputs = [p for p in (args.json, args.html, args.receipt) if p]
        if len(set(p.resolve() for p in outputs)) != len(outputs) or any(p.exists() for p in outputs):
            parser.error("Choose distinct new paths for reports. Existing files are preserved.")
        report, receipt = _compute(args, saved)
        if "error" in report:
            parser.error(report["error"])
        if args.check:
            if canonical(report) != canonical(saved):
                print(_replay_differences(saved, report), file=sys.stderr)
                return 3
            print(f"Reproduced {report['verdict']} · {report['review_sha256']}")
            if report["verdict"] != "valid":
                print("Replay matched. Exit 1 preserves the original review status.", file=sys.stderr)
            print(report["summary"], file=sys.stderr)
        else:
            encoded = json.dumps(report, indent=2, allow_nan=False, sort_keys=True)
            if args.history:
                print(f"History entry {archive_review(report, args.history)}", file=sys.stderr)
            if args.json:
                _write(args.json, encoded + "\n")
            else:
                print(encoded)
            if args.receipt:
                if receipt is None:
                    print("No receipt issued. Resolve missing outcomes or assignment discrepancies.", file=sys.stderr)
                else:
                    _write(args.receipt, json.dumps(receipt, sort_keys=True, indent=2) + "\n")
                    print(receipt_digest(receipt))
                    print("Retain the printed receipt digest independently of the files.", file=sys.stderr)
            if args.html:
                _write(args.html, '<!doctype html><html lang="en"><meta charset="utf-8">'
                       '<meta name="viewport" content="width=device-width, initial-scale=1">'
                       '<title>Experiment review</title><body style="max-width:880px;margin:3% auto;padding:12px">'
                       + report._repr_html_() + '</body></html>')
        return 0 if report["verdict"] == "valid" else 1
    except INPUT_ERRORS as exc:
        parser.error("Cannot issue receipt. Check the original files, design and output paths."
                     if args.receipt else str(exc))


if __name__ == "__main__":
    sys.exit(main())
