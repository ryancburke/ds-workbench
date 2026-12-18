"""Offline notebook entry point for a prespecified, fixed-horizon A/B test."""
import json
from pathlib import Path
import platform

import numpy as np
import pandas as pd
import scipy

from . import __version__
from .core.experiment import review
from .core.interpretation import analyst_override, explain
from .core.protocol import (AssignmentError, _fingerprints, check_protocol, handoff_receipt, review_digest,
                            review_registered)
from skills.result import SkillResult


def review_experiment(df, *, unit, treatment, outcome, treated_value, expected_treated_share,
                      outcome_type, minimum_effect=None, snapshot=None, expected_units=None, session=None,
                      override=None):
    """Explore one outcome per independent randomised unit, retaining missing outcomes.

    Assignments remain unverified. For decision support use review_registered_experiment.

    Pass the planned treatment share, an explicit treated label, and outcome_type
    ("binary" for 0/1 data or "continuous"). Optionally supply expected_units from
    an independent assignment log. Effects are in
    absolute outcome units. For binary outcomes, 0.01 means one percentage point.
    Optional minimum_effect is a prespecified minimum improvement (higher is better).
    Give snapshot a non-sensitive version identifier to record alongside the digest.
    Only an explicitly provided session can persist a result.
    """
    if isinstance(treated_value, np.generic):
        treated_value = treated_value.item()

    def compute():
        if not isinstance(treated_value, (str, int, float, bool)):
            raise ValueError("Specify the treated_value as a text, numeric or boolean label")
        data = review(df, unit=unit, treatment=treatment, outcome=outcome, treated_value=treated_value,
                      expected_treated_share=expected_treated_share, outcome_type=outcome_type,
                      minimum_effect=minimum_effect, snapshot=snapshot, expected_units=expected_units)
        ev = data["evidence"]
        data["parameters"] = dict(unit=unit, treatment=treatment, outcome=outcome, treated_value=treated_value,
                                  outcome_type=outcome_type, minimum_effect=ev["minimum_effect"], snapshot=snapshot,
                                  expected_units=ev["expected_units"],
                                  expected_treated_share=ev["sample_ratio"]["expected_treated_share"])
        ev["assignment_status"] = "unverified"
        data["summary"] = "Exploratory only. Assignments unverified. " + data["summary"]
        return data

    return _run(df, session, compute, override=override)


def review_registered_experiment(df, *, assignments, protocol, protocol_sha256, snapshot, session=None,
                                 override=None):
    """Check the protocol against a trusted digest and both tables against the frozen roster.

    Supply the two-column independent log as assignments. The analysis frame
    includes the unit, arm and outcome. Snapshot identifies the outcome extract.
    Save the returned JSON and independently retain receipt_digest(report) if
    report["handoff"]["status"] is "issued". Text outcomes preserve decimal detail.
    A declared override={"action": ..., "reason": ...} records separate work
    without changing the registered inference. No files are written implicitly.
    """
    def compute():
        check_protocol(protocol, protocol_sha256)
        metric = protocol["outcome"]
        if not isinstance(df, pd.DataFrame) or metric not in df or not df.columns.is_unique:
            raise ValueError("Supply a frame with unique columns and the registered outcome.")
        raw = df.copy()
        numeric = _numeric_export(raw, metric)
        report = review_registered(numeric, assignments=assignments, protocol=protocol,
                                   protocol_sha256=protocol_sha256, snapshot=snapshot)
        if report["evidence"]["assignment_status"] != "reconciled":
            report["handoff"] = dict(status="unavailable", reason="Reconcile the assignment log and export.")
        elif numeric[metric].isna().any():
            report["handoff"] = dict(status="unavailable", reason="Resolve missing outcomes before issuance.")
        else:
            # Bind exact decimal values and sequence to the report *before* digesting it.
            report["handoff"] = dict(status="issued", **_fingerprints(raw, assignments, protocol, protocol_sha256))
        return report

    return _run(df, session, compute, assignments=assignments, override=override)


def _numeric_export(frame, metric):
    series = frame[metric]
    if pd.api.types.is_numeric_dtype(series):
        return frame
    numeric = frame.copy()
    try:
        numeric[metric] = pd.to_numeric(series.mask(series.isin(["", "NA", "NaN", "null"])), errors="raise")
    except (ValueError, TypeError):
        raise ValueError("Use numeric outcomes or explicit missing markers.") from None
    return numeric


def review_registered_handoff(df, *, assignments, protocol, protocol_sha256, snapshot, override=None):
    """Return (report, receipt) in a single review of the original export.

    Use a string outcome column for decimal precision. A statistical hold may
    have a receipt. A failed roster check or missing outcomes yield None for
    the receipt. Invalid inputs raise ValueError. Retain receipt_digest separately.
    """
    report = review_registered_experiment(df, assignments=assignments, protocol=protocol,
                                          protocol_sha256=protocol_sha256, snapshot=snapshot, override=override)
    if "error" in report:
        if "diagnostics" in report:
            raise AssignmentError(report["error"], **report["diagnostics"])
        raise ValueError(report["error"])
    return report, handoff_receipt(report) if report["handoff"]["status"] == "issued" else None


def _run(df, session, compute, *, assignments=None, override=None):
    try:
        if session is not None and isinstance(df, pd.DataFrame):
            session.bind_frame(df)
        disclosure = analyst_override(override)
        data = compute()
        if assignments is None:
            data["handoff"] = dict(status="unavailable", reason="An independent registered roster is required.")
        explain(data, disclosure)
        data["versions"] = {"ds_workbench": __version__, "python": platform.python_version(),
                            "pandas": pd.__version__, "numpy": np.__version__, "scipy": scipy.__version__}
        data["review_sha256"] = review_digest(data)
    except AssignmentError as exc:
        data = {"error": str(exc), "diagnostics": exc.diagnostics}
    except (TypeError, ValueError, KeyError, OverflowError) as exc:
        data = {"error": str(exc)}
    result = SkillResult(data, skill="causal_inference")
    if session is not None:
        session.register("causal_inference", result,
                         assignments=assignments if "error" not in result else None)
    return result


def archive_review(report, directory):
    """Write a content-addressed, replayable JSON file. Never replace a previous run."""
    if ("error" in report or report.get("review_method") != "fixed_horizon_v1"
            or report.get("review_sha256") != review_digest(report)):
        raise ValueError("A complete, unchanged experiment report is required for archiving.")
    path = Path(directory) / (report["review_sha256"] + ".json")
    path.parent.mkdir(parents=True, exist_ok=True)
    content = json.dumps(report, indent=2, allow_nan=False, sort_keys=True) + "\n"
    try:
        with path.open("x", encoding="utf-8") as file:
            file.write(content)
    except FileExistsError:
        if path.read_text(encoding="utf-8") != content:
            raise ValueError("History entry already exists with different contents.") from None
    return path
