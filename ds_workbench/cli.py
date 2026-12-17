"""Offline CSV review and strict replay. No provider, network or session store."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
import sys

import pandas as pd

from .experiment import review_experiment


def _load(path, params):
    unit, arm, outcome = (params[k] for k in ("unit", "treatment", "outcome"))
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = csv.reader(stream, strict=True)
        header = next(rows, [])
        for row in rows:
            if len(row) != len(header):
                raise ValueError(f"CSV record ending on line {rows.line_num} has the wrong number of fields")
    if not header or any(not name.strip() for name in header) or len(set(header)) != len(header):
        raise ValueError("CSV headers must be present and unique")
    # Keep identifiers verbatim, including leading zeroes and labels such as NA.
    df = pd.read_csv(path, usecols=[unit, arm, outcome], encoding="utf-8-sig",
                     dtype={unit: "string", arm: "string"}, keep_default_na=False,
                     na_values={outcome: ["", "NA", "NaN", "null"]}, skip_blank_lines=False)
    df[outcome] = pd.to_numeric(df[outcome], errors="raise")
    return df


def _write(path, content):
    with path.open("x", encoding="utf-8") as file:
        file.write(content)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Review one fixed-horizon outcome per independently randomised unit.")
    parser.add_argument("csv", type=Path)
    parser.add_argument("--check", type=Path, help="Recompute using the saved JSON parameters and compare every field")
    design = parser.add_argument_group("prespecified analysis")
    design.add_argument("--unit")
    design.add_argument("--treatment")
    design.add_argument("--treated-value")
    design.add_argument("--expected-treated-share", type=float)
    design.add_argument("--outcome")
    design.add_argument("--outcome-type", choices=("binary", "continuous"))
    design.add_argument("--expected-units", type=int)
    design.add_argument("--minimum-effect", type=float)
    design.add_argument("--snapshot")
    parser.add_argument("--json", type=Path, help="New report file, defaults to stdout")
    parser.add_argument("--html", type=Path, help="New standalone HTML report")
    args = parser.parse_args(argv)
    params = {k: v for k, v in vars(args).items() if k not in {"csv", "check", "json", "html"} and v is not None}
    required = {"unit", "treatment", "treated_value", "expected_treated_share", "outcome", "outcome_type"}
    allowed = required | {"minimum_effect", "snapshot", "expected_units"}
    try:
        if args.check:
            if params or args.json or args.html:
                parser.error("--check uses the saved design and writes no files")
            saved = json.loads(args.check.read_text(encoding="utf-8"))
            params = saved.get("parameters") if isinstance(saved, dict) else None
        if not isinstance(params, dict) or not required <= params.keys() <= allowed:
            parser.error("Provide the design or a complete JSON report. See --help.")
        outputs = [p for p in (args.json, args.html) if p]
        if len(set(p.resolve() for p in outputs)) != len(outputs) or any(p.exists() for p in outputs):
            parser.error("Choose distinct new paths for reports. Existing files are preserved.")
        report = review_experiment(_load(args.csv, params), **params)
        if "error" in report:
            parser.error(report["error"])
        if args.check:
            if report != saved:
                print("Review differs. Check the input snapshot, software versions and computed evidence.", file=sys.stderr)
                return 3
            print(f"Reproduced {report['verdict']} · {report['evidence']['data_digest']}")
        else:
            encoded = json.dumps(report, indent=2, allow_nan=False, sort_keys=True)
            if args.json:
                _write(args.json, encoded + "\n")
            else:
                print(encoded)
            if args.html:
                _write(args.html, '<!doctype html><html lang="en"><meta charset="utf-8">'
                       '<meta name="viewport" content="width=device-width, initial-scale=1">'
                       '<title>Experiment review</title><body style="max-width:880px;margin:3% auto;padding:12px">'
                       + report._repr_html_() + '</body></html>')
        return 0 if report["verdict"] == "valid" else 1
    except (OSError, ValueError, TypeError, KeyError, csv.Error) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    sys.exit(main())
