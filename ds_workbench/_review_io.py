"""Strict CSV and report handling shared by command line and notebook review."""
import csv
import json

import pandas as pd

from .core.protocol import canonical
from .experiment import _numeric_export


def _load(path, params, *, log=False, raw=False, timed=False, membership_only=False):
    """Read each file once. Keep IDs and arms verbatim, including leading zeroes and NA."""
    unit, arm = params["unit"], params["treatment"]
    columns = [unit, arm] if log or membership_only else [unit, arm, params["outcome"]]
    if log and timed:
        columns.append("assigned_at")
    if len(set(columns)) != len(columns):
        raise ValueError("Choose distinct column names.")
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = csv.reader(stream, strict=True)
        header = next(rows, [])
        if not header or any(not name.strip() for name in header) or len(set(header)) != len(header):
            raise ValueError("CSV headers must be present and unique.")
        if log and set(header) != set(columns):
            if timed:
                raise ValueError("Supply exactly the unit, arm and assigned_at columns in the timed log.")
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
    return df if log or raw or membership_only else _numeric_export(df, params["outcome"])


def _read_json(path):
    return _decode_json(path.read_text(encoding="utf-8"))


def _decode_json(text):
    def unique(pairs):
        if len(dict(pairs)) != len(pairs):
            raise ValueError("Repeated key in JSON.")
        return dict(pairs)
    data = json.loads(text, object_pairs_hook=unique)
    if not isinstance(data, dict):
        raise ValueError("Expected a JSON object.")
    return data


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
        "override": "analyst override",
        "handoff.order_sha256": "unit sequence",
        "handoff.outcomes_sha256": "outcomes by unit",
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
    if current["evidence"].get("assignment_status") == "mismatch":
        # Use only the freshly computed finding, never text from the saved file.
        finding = current["findings"][0]
        return f"Review differs. Differences include {detail}. {finding['evidence']} {finding['recommendation']}"
    return (f"Review differs. Differences include {detail}. Set aside the saved conclusion. "
            "Reconcile source and software versions, then rerun the review and verify the replacement.")
