"""A versioned design and assignment commitment for one fixed-horizon review.

Only the analyst's external record can establish when the protocol was fixed
and who controlled the assignment log. No raw unit identifiers leave this module.
"""
from __future__ import annotations

from decimal import Context, Decimal, InvalidOperation, localcontext
import hashlib
import json
import math
from numbers import Integral, Real
import re

import numpy as np
import pandas as pd

from .causal_stats import _arm_summary
from .experiment import frame_digest, review

SCHEMA = "ds_workbench.fixed_horizon.v1"


class AssignmentError(ValueError):
    """Rejected assignment input. Diagnostics contain source and aggregate counts only.

    Only a verified log permits comparing a delivery to the registered population.
    A missing count means unavailable, never zero.
    """

    def __init__(self, message, *, source, **counts):
        super().__init__(message)
        self.diagnostics = dict(source=source, **counts)

    def as_invalid(self):
        """Return the same non-comparison envelope used by the command line."""
        return dict(status="invalid", summary=str(self), diagnostics=self.diagnostics)


def canonical(value):
    """Stable JSON for finite, typed values. Format changes require a new schema."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _digest(value):
    return hashlib.sha256(canonical(value).encode("ascii")).hexdigest()


def protocol_digest(protocol):
    """Save this SHA-256 separately before inspecting outcomes."""
    return _digest(protocol)


def review_digest(report):
    """Content address of a report, excluding the address itself."""
    return _digest({k: v for k, v in report.items() if k != "review_sha256"})


def is_digest(value):
    return isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value) is not None


def _text(value):
    if not isinstance(value, str) or not value or value.strip() != value or "\x00" in value:
        raise ValueError("Use non-empty text without surrounding whitespace or null bytes.")
    return value


def _label(value, *, unit=False):
    if isinstance(value, np.generic):
        value = value.item()
    if isinstance(value, str):
        return _text(value)
    if type(value) is int or (not unit and type(value) is bool):
        return value
    raise ValueError("Use complete text or integer IDs and complete text, integer or boolean arm labels.")


_SOURCES = {"assignment_log": "Independent assignment log", "original": "Original export",
            "delivery": "Delivery",
            "replacement": "Replacement export", "export": "Analysis export",
            "review_export": "Proposed review export", "previous_export": "Proposed previous export"}


def _assignment_counts(log, table, conflicts=()):
    # If two distinct labels appear for an assigned ID, at least one must be wrong.
    # Count that unit once, regardless of which copy occurred first.
    wrong = sum(key in conflicts or type(table[key]) is not type(arm) or table[key] != arm
                for key, arm in log.items() if key in table)
    return dict(missing_units=len(log.keys() - table.keys()), unexpected_units=len(table.keys() - log.keys()),
                wrong_arm=wrong)


def _assignment_error(source, *, log, table, repeats=0, extra=0, conflicts=()):
    def count(n, name):
        return f"{n:,} {name}{'' if n == 1 else 's'}"

    counts = dict(duplicate_units=repeats, duplicate_rows=extra, conflicting_arms=len(conflicts))
    parts = [f"{_SOURCES[source]} rejected."]
    if repeats:
        parts.append(f"{count(repeats, 'duplicate ID')}, {count(extra, 'extra row')} beyond the first per ID, "
                     f"{count(len(conflicts), 'ID')} with conflicting arm labels.")
    if log is None:
        parts.append("Retrieve the original independent assignment log before checking any export.")
    else:
        counts.update(_assignment_counts(log, table, conflicts))
        scope = "supplied ledger" if source == "delivery" else "verified log"
        parts.append(f"Against the {scope}, {count(counts['missing_units'], 'missing unit')}, "
                     f"{count(counts['unexpected_units'], 'unexpected unit')} and "
                     f"{count(counts['wrong_arm'], 'assigned unit')} with at least one wrong arm label.")
        if repeats:
            parts.append("Check the join and request one row per assigned unit. Do not select a copy.")
        else:
            parts.append("Check membership and the arm mapping. Request a corrected export.")
    return AssignmentError(" ".join(parts), source=source, **counts)


def _mapping(frame, unit, treatment, *, source, roster=None):
    """Scan all rows before rejecting duplicates. Never return a deduplicated mapping."""
    def invalid(reason):
        return AssignmentError(f"{_SOURCES[source]} rejected. {reason}", source=source)

    if not isinstance(frame, pd.DataFrame) or not frame.columns.is_unique:
        raise invalid("Use a DataFrame with unique column names.")
    if unit not in frame or treatment not in frame or unit == treatment:
        raise invalid("Supply distinct, present unit and treatment columns.")
    if source == "assignment_log" and len(frame.columns) != 2:
        raise invalid("The independent log must contain only the unit and treatment columns.")
    mapping = {}
    repeated, conflicts = set(), set()
    kinds = None
    for key, arm in frame[[unit, treatment]].itertuples(index=False, name=None):
        try:
            key, arm = _label(key, unit=True), _label(arm)
        except ValueError:
            raise invalid("Check for missing, padded or invalid IDs and arm labels.") from None
        pair = type(key), type(arm)
        if kinds is not None and pair != kinds:
            raise invalid("Use a single ID type and a single assignment label type.")
        kinds = pair
        if key in mapping:
            repeated.add(key)
            if arm != mapping[key]:
                conflicts.add(key)
        else:
            mapping[key] = arm
    if repeated:
        raise _assignment_error(source, log=roster, table=mapping, repeats=len(repeated),
                                extra=len(frame) - len(mapping), conflicts=conflicts)
    return mapping


def _log_digest(mapping):
    # Reject mixed key types first. Sorting makes row and index order irrelevant.
    return _digest(sorted(mapping.items()))


def _validate(plan):
    fields = {"schema", "experiment_id", "assignment_snapshot", "outcome_window", "unit", "treatment",
              "outcome", "treated_value", "control_value", "expected_treated_share", "expected_units",
              "outcome_type", "minimum_effect", "assignments_sha256"}
    if not isinstance(plan, dict) or set(plan) != fields or plan["schema"] != SCHEMA:
        raise ValueError("Incomplete or unsupported fixed-horizon protocol.")
    for key in ("experiment_id", "assignment_snapshot", "outcome_window", "unit", "treatment", "outcome"):
        _text(plan[key])
    if len({plan["unit"], plan["treatment"], plan["outcome"]}) != 3:
        raise ValueError("Specify distinct unit, treatment and outcome columns.")
    if plan["outcome_type"] not in ("continuous", "binary"):
        raise ValueError("Choose a continuous or binary outcome.")
    treated, control = _label(plan["treated_value"]), _label(plan["control_value"])
    if type(treated) is not type(control) or treated == control:
        raise ValueError("Choose two distinct arm labels of the same type.")
    n, share, target = (plan[k] for k in ("expected_units", "expected_treated_share", "minimum_effect"))
    if type(n) is not int or n < 4 or type(share) is not float or not 0 < share < 1:
        raise ValueError("Specify at least four units and a planned treatment share between zero and one.")
    if target is not None and (type(target) is not float or not math.isfinite(target) or target <= 0):
        raise ValueError("Specify a positive finite minimum increase or omit it.")
    if not is_digest(plan["assignments_sha256"]):
        raise ValueError("Invalid assignment commitment.")


def register_experiment(assignments, *, experiment_id, assignment_snapshot, outcome_window, unit, treatment,
                        treated_value, outcome, outcome_type, expected_treated_share, expected_units,
                        minimum_effect=None):
    """Bind the prespecified design to a closed assignment log before seeing outcomes.

    Supply only the unit and arm columns. Keep the protocol and its digest in an
    independently controlled record. This local function does not timestamp or save it.
    """
    if not isinstance(expected_units, Integral) or isinstance(expected_units, bool):
        raise ValueError("Expected units must be an integer.")
    numeric = [expected_treated_share]
    if minimum_effect is not None:
        numeric.append(minimum_effect)
    if any(isinstance(v, bool) or not isinstance(v, Real) for v in numeric):
        raise ValueError("Supply numeric design parameters.")
    log = _mapping(assignments, _text(unit), _text(treatment), source="assignment_log")
    if len(log) != expected_units:
        raise ValueError("The independent log differs from the declared roster size.")
    treated = _label(treated_value)
    labels = set(log.values())
    if len(labels) != 2 or treated not in labels or type(treated) is not type(next(iter(labels))):
        raise ValueError("The assignment log must contain both arms, including the specified treated label.")
    count = sum(arm == treated for arm in log.values())
    if min(count, len(log) - count) < 2:
        raise ValueError("At least two independent assignments per arm are required.")
    plan = dict(schema=SCHEMA, experiment_id=experiment_id, assignment_snapshot=assignment_snapshot,
                outcome_window=outcome_window, unit=unit, treatment=treatment, outcome=outcome,
                treated_value=treated, control_value=next(iter(labels - {treated})),
                expected_treated_share=float(expected_treated_share), expected_units=int(expected_units),
                outcome_type=outcome_type, minimum_effect=None if minimum_effect is None else float(minimum_effect),
                assignments_sha256=_log_digest(log))
    _validate(plan)
    return plan


def check_protocol(protocol, protocol_sha256):
    if not is_digest(protocol_sha256) or protocol_digest(protocol) != protocol_sha256:
        raise ValueError("Protocol differs from the independently recorded SHA-256. Restore the original protocol.")
    _validate(protocol)


def _parameters(plan, snapshot):
    keys = ("unit", "treatment", "outcome", "treated_value", "outcome_type",
            "expected_treated_share", "expected_units", "minimum_effect")
    return {**{k: plan[k] for k in keys}, "snapshot": _text(snapshot)}


def _expected(plan):
    return {"log_sha256": plan["assignments_sha256"], "table_assignments_sha256": plan["assignments_sha256"],
            "missing_units": 0, "unexpected_units": 0, "wrong_arm": 0}


def _outcome_value(value, binary):
    # Compare decimal exports before floating-point conversion can hide small edits.
    if isinstance(value, np.generic):
        value = value.item()
    if type(value) is bool and binary:
        value = int(value)
    if type(value) not in (str, int, float, Decimal):
        raise ValueError("Missing or non-numeric outcome.")
    token = str(value).strip()
    if not re.fullmatch(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?", token):
        raise ValueError("Missing or non-numeric outcome.")
    try:
        number = Decimal(token)
    except InvalidOperation:
        raise ValueError("Invalid decimal outcome.") from None
    if not number.is_finite() or not math.isfinite(float(number)) or (number and not float(number)):
        raise ValueError("Outcome outside the supported numeric range.")
    if binary and number not in (0, 1):
        raise ValueError("Binary outcomes must be 0 or 1.")
    return number


def _check_labels(plan, log):
    labels = {canonical(value) for value in set(log.values())}
    if labels != {canonical(plan[k]) for k in ("treated_value", "control_value")}:
        raise ValueError("Arm labels conflict with the registered design.")


def _verified_log(assignments, protocol, protocol_sha256):
    check_protocol(protocol, protocol_sha256)
    log = _mapping(assignments, protocol["unit"], protocol["treatment"], source="assignment_log")
    if len(log) != protocol["expected_units"] or _log_digest(log) != protocol["assignments_sha256"]:
        raise AssignmentError("Assignment log differs from the frozen roster. Retrieve the registered log. "
                              "No export was compared.", source="assignment_log")
    _check_labels(protocol, log)
    return log


def _registered_outcomes(sources, assignments, protocol, protocol_sha256):
    log = _verified_log(assignments, protocol, protocol_sha256)
    unit, arm, outcome = (protocol[k] for k in ("unit", "treatment", "outcome"))

    def read(source, frame):
        table = _mapping(frame, unit, arm, source=source, roster=log)
        if _log_digest(table) != protocol["assignments_sha256"]:
            raise _assignment_error(source, log=log, table=table)
        if outcome not in frame:
            raise ValueError("Missing primary outcome column.")
        binary = protocol["outcome_type"] == "binary"
        return {key: _outcome_value(v, binary) for key, v in zip(table, frame[outcome])}

    return [read(source, frame) for source, frame in sources]


def _receipt_decimal(value):
    # Decimal.normalize rounds to context precision. Retain all significant digits.
    if not value:
        return [0, "0", 0]
    sign, digits, exponent = value.as_tuple()
    coefficient = "".join(map(str, digits))
    trimmed = coefficient.rstrip("0")
    return [sign, trimmed, exponent + len(coefficient) - len(trimmed)]


def _fingerprints(frame, assignments, protocol, protocol_sha256):
    values, = _registered_outcomes([("replacement", frame)], assignments, protocol, protocol_sha256)
    return _value_fingerprints(values)


def _value_fingerprints(values):
    """Keep row order separate from each unit's exact numeric value."""
    by_unit = sorted((unit, _receipt_decimal(value)) for unit, value in values.items())
    return dict(order_sha256=_digest(list(values)), outcomes_sha256=_digest(by_unit))


def handoff_receipt(report):
    """Export the portable v1 receipt already committed by a complete registered review."""
    data = report.get("handoff") if isinstance(report, dict) else None
    if (not isinstance(data, dict) or data.get("status") != "issued"
            or not matches_registration(report, report.get("protocol_sha256"))
            or report["evidence"].get("missing_by_arm") != {"treated": 0, "control": 0}
            or not all(is_digest(data.get(k)) for k in ("order_sha256", "outcomes_sha256"))):
        raise ValueError("This report has no intact embedded receipt. Check the original review.")
    return dict(schema="ds_workbench.handoff.v1", protocol_sha256=report["protocol_sha256"],
                review_sha256=report["review_sha256"], order_sha256=data["order_sha256"],
                outcomes_sha256=data["outcomes_sha256"])


def receipt_digest(receipt):
    """Pin an issued report or detached receipt independently, before any replacement."""
    if isinstance(receipt, dict) and "handoff" in receipt:
        receipt = handoff_receipt(receipt)
    fields = {"protocol_sha256", "review_sha256", "order_sha256", "outcomes_sha256"}
    if (not isinstance(receipt, dict) or receipt.keys() != fields | {"schema"}
            or receipt["schema"] != "ds_workbench.handoff.v1" or not all(is_digest(receipt[k]) for k in fields)):
        raise ValueError("Incomplete or unsupported handoff receipt.")
    return _digest(receipt)


def _verified_receipt(report, protocol_sha256, receipt_sha256, receipt):
    if not isinstance(report, dict) or not matches_registration(report, protocol_sha256):
        raise ValueError("Supply the unmodified registered report and its independent protocol digest.")
    if receipt is None:
        receipt = handoff_receipt(report)
    if (not isinstance(receipt, dict) or "handoff" in receipt
            or not is_digest(receipt_sha256) or receipt_digest(receipt) != receipt_sha256):
        raise ValueError("Receipt differs from the independently retained digest.")
    if (receipt["protocol_sha256"] != protocol_sha256 or receipt["review_sha256"] != report["review_sha256"]
            or ("handoff" in report and receipt != handoff_receipt(report))):
        raise ValueError("Receipt belongs to another review or protocol.")
    return receipt


def verify_handoff_receipt(*, assignments, report, protocol_sha256, receipt_sha256, receipt=None):
    """Verify both pins, the report, receipt and roster without any outcome export.

    Returns None on success. Raises ValueError on failure. No comparison, replay or
    statistical approval is implied. A later comparison rechecks all shared inputs.
    """
    _verified_receipt(report, protocol_sha256, receipt_sha256, receipt)
    _verified_log(assignments, report["protocol"], protocol_sha256)


def verify_registered_export(original, *, assignments, protocol, protocol_sha256):
    """Check the pinned plan, roster, original assignments and outcome format before a batch.

    Returns None on success. Raises ValueError on failure. The plan pin cannot
    authenticate original outcome values. Each later comparison repeats these checks.
    """
    _registered_outcomes([("original", original)], assignments, protocol, protocol_sha256)


def compare_handoff_receipt(current, *, assignments, report, protocol_sha256, receipt_sha256, receipt=None):
    """Check a replacement against independently pinned evidence without estimating or replaying.

    The report supplies the original protocol. Use the complete assignment log and a
    digest recorded at issuance. A changed outcome fingerprint has no recoverable edit count.
    AssignmentError.diagnostics identifies the rejected source and any measurable roster defects.
    Other invalid evidence raises ValueError. Neither failure compares outcomes.
    """
    receipt = _verified_receipt(report, protocol_sha256, receipt_sha256, receipt)
    candidate = _fingerprints(current, assignments, report["protocol"], protocol_sha256)
    order = candidate["order_sha256"] != receipt["order_sha256"]
    values = candidate["outcomes_sha256"] != receipt["outcomes_sha256"]
    status = "values_and_order" if values and order else "values" if values else "order" if order else "same"
    if values:
        advice = "Primary outcomes differ by assignment. Set this file aside and investigate."
    elif order:
        advice = "All primary outcomes match by assignment. Only row order differs among checked inputs."
    else:
        advice = "All checked assignments, primary outcomes and row positions match."
    # Keep comparison machine-readable and do not echo user-supplied notes or estimates.
    override = report.get("override") is not None
    held = report.get("verdict") != "valid" or override
    if held:
        advice += " The original decision remains on hold."
    if override:
        advice += " An analyst declared an override. Review it separately."
    return dict(status=status, outcomes_changed=values, order_changed=order,
                original_hold=held, override_declared=override,
                summary=f"{advice} Input comparison only. This cannot replay a lost archive "
                        "or identify the count, identities or cause of a change.")


def _delta_summary(pairs):
    """Report second minus first without losing exact CSV decimals to the ambient precision."""
    left, right = zip(*pairs)
    nonzero = [x for x in (*left, *right) if x]
    places = max((max(0, -x.as_tuple().exponent) for x in nonzero), default=0)
    integer = max((max(1, x.adjusted()+1) for x in nonzero), default=1)
    # A subtraction adds at most one place and summing n terms adds at most len(str(n)).
    with localcontext(Context(prec=integer + places + len(str(len(pairs))) + 1)):
        differences = [(b or Decimal(0)) - (a or Decimal(0)) for a, b in pairs]
        return dict(signed_change=format(sum(differences), "f"),
                    absolute_change=format(sum(map(abs, differences)), "f"),
                    same_distribution=sorted(left) == sorted(right))


def compare_registered_exports(original, current, *, assignments, protocol, protocol_sha256,
                               by_arm=False, summarize_deltas=False):
    """Compare two complete exports against a pinned roster without estimating an effect.

    Return aggregate differences only. Opt in to counts by assigned arm with by_arm=True.
    summarize_deltas=True adds exact decimal sums of signed and absolute changes
    by arm and checks each arm's multiset. Consider disclosure before displaying.
    Invalid inputs raise ValueError. Row order is
    tracked separately from changes in outcome by unit. Use strings for exact CSV
    decimals. AssignmentError.diagnostics identifies the first rejected source and any
    measurable roster defects. Neither a matching export nor this diagnostic approves a saved report.
    """
    if type(by_arm) is not bool or type(summarize_deltas) is not bool:
        raise ValueError("Choose True or False for by_arm and summarize_deltas.")
    before, after = _registered_outcomes([("original", original), ("replacement", current)],
                                         assignments, protocol, protocol_sha256)
    changed = sum(before[key] != after[key] for key in before)
    moved = sum(a != b for a, b in zip(before, after))
    status = "changed" if changed else "reordered" if moved else "same"
    advice = {
        "changed": "Set aside the saved result and reconcile the changed outcomes.",
        "reordered": "Only row order differs. Preserve the old report and verify a new snapshot.",
        "same": "Analysis values and order match. Verify any saved report separately with --check.",
    }
    result = dict(status=status, n=len(before), changed_outcomes=changed, moved_units=moved,
                  protocol_sha256=protocol_sha256, summary=advice[status])
    if by_arm or summarize_deltas:
        # Membership was verified above. Use assigned labels and the exact decimal comparisons.
        counts = {protocol[k]: dict(arm=protocol[k], n=0, changed_outcomes=0)
                  for k in ("control_value", "treated_value")}
        values = {arm: [] for arm in counts}
        for key, arm in assignments[[protocol["unit"], protocol["treatment"]]].itertuples(index=False, name=None):
            row = counts[arm]
            row["n"] += 1
            row["changed_outcomes"] += before[key] != after[key]
            if summarize_deltas:
                values[arm].append((before[key], after[key]))
        if summarize_deltas:
            for arm, pairs in values.items():
                counts[arm].update(_delta_summary(pairs))
        result["by_arm"] = list(counts.values())
    return result


def review_registered(df, *, assignments, protocol, protocol_sha256, snapshot):
    """Never pass outcomes to an estimator until both sources match the commitment."""
    check_protocol(protocol, protocol_sha256)
    params = _parameters(protocol, snapshot)
    unit, arm, outcome = (params[k] for k in ("unit", "treatment", "outcome"))
    log = _mapping(assignments, unit, arm, source="assignment_log")
    log_sha = _log_digest(log)
    source_changed = log_sha != protocol["assignments_sha256"] or len(log) != protocol["expected_units"]
    if not source_changed:
        _check_labels(protocol, log)
    table = _mapping(df, unit, arm, source="export", roster=None if source_changed else log)
    if outcome not in df:
        raise ValueError("The registered primary outcome is absent.")
    # Registered reviews retain observed table-to-table counts even on a log hold.
    # They say nothing about the frozen population unless the log is authenticated.
    audit = dict(log_sha256=log_sha, table_assignments_sha256=_log_digest(table),
                 **_assignment_counts(log, table))
    if source_changed:
        audit["counts_scope"] = "supplied_tables_only"
    if audit == _expected(protocol):
        result = review(df, **params)
        result["evidence"]["assignment_status"] = "reconciled"
        if result["verdict"] == "valid" and protocol["outcome_type"] == "continuous":
            # Two observations could be reconstructed from their mean and variance.
            groups = {role: df.loc[df[arm] == protocol[role + "_value"], outcome]
                      for role in ("control", "treated")}
            if min(map(len, groups.values())) > 2:
                result["arm_summaries"] = {role: _arm_summary(series.to_numpy(dtype=float))
                                           for role, series in groups.items()}
    else:
        if source_changed:
            why = ("The supplied log differs from the registered assignment fingerprint. "
                   "Reconciliation counts describe only the two supplied tables.")
            action = ("Retrieve the original independent assignment log and verify its version. "
                      "Reconcile the analysis export against that log before retrying.")
        else:
            why = (f"The analysis export has {audit['missing_units']:,} missing units, "
                   f"{audit['unexpected_units']:,} unexpected units and {audit['wrong_arm']:,} "
                   "units in the wrong arm.")
            action = ("Keep the verified assignment log unchanged. Trace the export join and variant mapping, "
                      "then obtain a corrected export covering every assigned unit.")
        finding = dict(check="assignment_log_changed" if source_changed else "assignment_mismatch",
                       severity="critical", column=unit, evidence=why, recommendation=action)
        evidence = dict(assignment_status="mismatch", n=len(df), expected_units=protocol["expected_units"],
                        contrast={k: str(protocol[k + "_value"]) for k in ("control", "treated")},
                        unit_col=unit, treatment_col=arm, outcome_col=outcome, snapshot=snapshot,
                        data_digest=frame_digest(df[[unit, arm, outcome]]))
        result = dict(review_method="fixed_horizon_v1", design="randomized_experiment",
                      identification_strategy="randomization", verdict="not_identified", evidence=evidence,
                      summary="Effect withheld before estimation.", findings=[finding], next_steps=[action],
                      assumptions=["The independent assignment log must be complete and unchanged."])
    result["evidence"]["reconciliation"] = audit
    result.update(parameters=params, protocol=dict(protocol), protocol_sha256=protocol_sha256)
    return result


def matches_registration(result, pinned_digest):
    """Check the persisted structure against the protocol approved for this question."""
    try:
        plan, ev = result["protocol"], result["evidence"]
        check_protocol(plan, pinned_digest)
        params = _parameters(plan, ev["snapshot"])
        return (result["protocol_sha256"] == pinned_digest
                and result["review_sha256"] == review_digest(result)
                and canonical(result["parameters"]) == canonical(params)
                and ev["assignment_status"] == "reconciled"
                and canonical(ev["reconciliation"]) == canonical(_expected(plan))
                and is_digest(ev["data_digest"])
                and ev["n"] == ev["expected_units"] == plan["expected_units"]
                and ev["minimum_effect"] == plan["minimum_effect"]
                and ev["sample_ratio"]["expected_treated_share"] == plan["expected_treated_share"]
                and ev["outcome_type"] == plan["outcome_type"]
                and all(ev[k + "_col"] == plan[k] for k in ("unit", "treatment", "outcome"))
                and all(ev["contrast"][k] == str(plan[k + "_value"]) for k in ("control", "treated")))
    except (KeyError, TypeError, ValueError, OverflowError):
        return False
