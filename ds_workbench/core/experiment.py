"""One fixed-horizon primary outcome per independently randomised unit.

No model calls or persistence. The caller supplies the complete assignment roster,
including units with missing outcomes. The contrast is always treated minus control.
"""
from __future__ import annotations

import hashlib
import math
from numbers import Integral, Real

import numpy as np
import pandas as pd

from . import causal_stats as cs

SRM_ALPHA = 0.001  # investigation trigger, never proof that randomisation succeeded


def _practical(low, high, target):
    return "clears" if low >= target else "below" if high < target else "uncertain"


def _one_change(y, t, target, original):
    """One hypothetical event recoding, with fixed denominators. Never change the primary review."""
    nt, nc = int(t.sum()), int(len(t) - t.sum())
    a, b = int(y[t == 1].sum()), int(y[t == 0].sum())
    for arm, dt, dc in (("treated", -1, 0), ("control", 0, 1),
                        ("treated", 1, 0), ("control", 0, -1)):
        if 0 <= a + dt <= nt and 0 <= b + dc <= nc:
            low, high = cs.risk_interval(a + dt, nt, b + dc, nc)
            revised = _practical(low, high, target)
            if revised != original:
                return dict(arm=arm, event_delta=dt + dc, ci_low=low, ci_high=high, practical_effect=revised)


def _absolute_skewness(y):
    # Pooled third standardized moment. Center locally and rescale before cubing.
    shifted = y - max(float(y.min()), min(0., float(y.max())))
    scale = float(np.abs(shifted).max())
    if not scale:
        return 0.
    z = shifted / scale
    z -= z.mean()
    return float(abs((z**3).mean()) / (z**2).mean()**1.5)


def continuous_support(ratio, mode_count, absolute_skewness):
    """Conservative scope restriction for Welch inference with unequal arms.

    This diagnostic uses pooled outcomes. Reassigning arm labels with the same
    counts cannot change it. The cutoffs are product policy, not a coverage theorem.
    """
    smaller, larger = sorted((ratio["n_control"], ratio["n_treated"]))
    n = smaller + larger
    if type(mode_count) is not int or not 1 <= mode_count <= n:
        raise ValueError("Invalid pooled frequency.")
    if (type(absolute_skewness) not in (float, int) or not math.isfinite(absolute_skewness)
            or absolute_skewness < 0):
        raise ValueError("Invalid pooled skewness.")
    share = ratio["expected_treated_share"]
    unequal = larger >= 2 * smaller or share <= 1 / 3 or share >= 2 / 3
    sparse = mode_count * 2 > n and smaller * (n - mode_count) < 20 * n
    reason = None
    if unequal and sparse:
        reason = "sparse_unequal_allocation"
    elif unequal and absolute_skewness >= 1:
        reason = "skew_unequal_allocation"
    return {"pooled_mode_count": mode_count, "expected_nonmodal_in_smaller_arm": smaller * (n - mode_count) / n,
            "absolute_pooled_skewness": absolute_skewness, "unequal_allocation": unequal,
            "reason": reason, "status": "withhold" if reason else "pass"}


def frame_digest(df: pd.DataFrame) -> str:
    """Fingerprint a local snapshot, including labels, dtypes, order and index."""
    h = hashlib.sha256(repr([(c, str(t)) for c, t in zip(df.columns, df.dtypes)]).encode())
    h.update(pd.util.hash_pandas_object(df, index=True).values.tobytes())
    return h.hexdigest()


def contrast(series, treated_value=None):
    levels = series.dropna().unique().tolist()
    if len(levels) != 2:
        raise ValueError(f"Treatment column must have exactly 2 values, found {len(levels)}")
    if series.isna().any():
        raise ValueError("Missing assignment. Reconcile the randomisation roster first.")
    if treated_value is None:
        if set(levels) == {0, 1}:
            treated_value = 1
        elif set(levels) == {"A", "B"}:
            treated_value = "B"
        elif set(levels) == {"control", "promo"}:
            treated_value = "promo"
        else:
            raise ValueError("Choose treated_value explicitly to define the contrast")
    if treated_value not in levels:
        raise ValueError("treated_value is absent from the treatment column")
    control = next(x for x in levels if x != treated_value)
    treated = next(x for x in levels if x == treated_value)
    return (series == treated).to_numpy(dtype=int), {"treated": str(treated), "control": str(control)}


def review(df, *, unit, treatment, outcome, treated_value, expected_treated_share,
           outcome_type, minimum_effect=None, snapshot=None, expected_units=None):
    """Review a two-arm randomised experiment. Positive minimum_effect means higher is better."""
    if not isinstance(df, pd.DataFrame):
        raise ValueError("Provide a pandas DataFrame")
    if not all(isinstance(c, str) and c.strip() for c in (unit, treatment, outcome)):
        raise ValueError("Specify the three column names as strings")
    if outcome_type not in ("binary", "continuous"):
        raise ValueError("Specify a binary or continuous outcome_type before analysis")
    if snapshot is not None and not isinstance(snapshot, str):
        raise ValueError("Supply the snapshot identifier as text")
    if expected_units is not None and (
            isinstance(expected_units, bool) or not isinstance(expected_units, Integral) or expected_units < 4):
        raise ValueError("expected_units must be the planned integer roster size")
    if not isinstance(expected_treated_share, Real):
        raise ValueError("Supply the planned treatment share as a fraction")
    expected_treated_share = float(expected_treated_share)
    if len({unit, treatment, outcome}) != 3 or not df.columns.is_unique:
        raise ValueError("Supply distinct unit, treatment and outcome columns with unique names")
    if any(c not in df for c in (unit, treatment, outcome)):
        raise ValueError("A specified experiment column is missing from the analysis table")
    if treated_value is None:
        raise ValueError("Specify the treated_value")
    if minimum_effect is not None and (
            isinstance(minimum_effect, bool) or not isinstance(minimum_effect, Real)
            or not math.isfinite(minimum_effect) or minimum_effect <= 0):
        raise ValueError("minimum_effect must be a positive, finite increase in outcome units")
    if minimum_effect is not None:
        minimum_effect = float(minimum_effect)
    if df[unit].isna().any() or df[unit].duplicated().any() or df[unit].astype(str).str.strip().eq("").any():
        raise ValueError("Expected one row per randomised unit. Check missing or repeated unit IDs.")
    if pd.api.types.is_complex_dtype(df[outcome]) or not (
            pd.api.types.is_numeric_dtype(df[outcome]) or pd.api.types.is_bool_dtype(df[outcome])):
        raise ValueError("Supply a numeric or binary primary outcome")
    t, labels = contrast(df[treatment], treated_value)
    if any(not label.strip() for label in labels.values()) or labels["treated"] == labels["control"]:
        raise ValueError("Supply distinct, non-empty assignment labels")
    y = df[outcome].to_numpy(dtype=float, na_value=np.nan)
    if outcome_type == "binary" and not np.isin(y[~np.isnan(y)], [0, 1]).all():
        raise ValueError("Binary outcomes must be coded as 0 or 1")
    if np.isinf(y).any():
        raise ValueError("Infinite outcomes must be resolved before inference")
    ratio = cs.srm(int(t.sum()), int(len(t) - t.sum()), expected_treated_share)
    missing = {arm: int(np.sum(np.isnan(y) & (t == i))) for i, arm in enumerate(("control", "treated"))}
    ev = {"design_declared": "randomized", "n": len(t), "contrast": labels,
          "outcome_type": outcome_type, "expected_units": int(expected_units) if expected_units else None,
          "unit_col": unit, "treatment_col": treatment, "outcome_col": outcome,
          "missing_by_arm": missing, "dropped_missing_rows": 0, "sample_ratio": ratio,
          "snapshot": snapshot, "data_digest": frame_digest(df[[unit, treatment, outcome]]),
          "minimum_effect": minimum_effect, "srm_alpha": SRM_ALPHA}
    findings = []

    def block(check, column, why, action):
        findings.append(dict(check=check, severity="critical", column=column,
                             evidence=why, recommendation=action))

    if expected_units is not None and len(df) != expected_units:
        block("roster_size", unit, f"Expected {expected_units} assignments and received {len(df)}.",
              "Reconcile all randomised units with the independent assignment log.")
    if ratio["p_value"] < SRM_ALPHA:
        block("sample_ratio_mismatch", treatment, "Observed allocation conflicts with the planned split.",
              "Reconcile assignment, exclusions and logging before interpreting outcomes.")
    if sum(missing.values()):
        block("missing_outcome", outcome, f"Missing outcomes in {sum(missing.values())} assigned units.",
              "Check follow-up and missingness by arm. Retain the assignment roster.")
    if not findings and outcome_type == "continuous":
        mode_count = int(np.unique(y, return_counts=True)[1].max())
        support = continuous_support(ratio, mode_count, _absolute_skewness(y))
        ev["continuous_support"] = support
        if support["reason"] == "sparse_unequal_allocation":
            block("sparse_unequal_allocation", outcome,
                  f"One value accounts for {mode_count:,} of {len(y):,} outcomes. "
                  "With this unequal split the smaller arm has fewer than 20 expected departures "
                  "from that value. A Welch interval can be misleading.",
                  "Withhold the decision and review the sparse outcome design with a statistician.")
        elif support["reason"] == "skew_unequal_allocation":
            block("skew_unequal_allocation", outcome,
                  f"Absolute pooled skewness is {support['absolute_pooled_skewness']:.3g}. "
                  "With this unequal split a Welch interval can be misleading.",
                  "Withhold the decision and review the skewed outcome design with a statistician.")
    result = {"design": "randomized_experiment", "identification_strategy": "randomization",
              "review_method": "fixed_horizon_v1", "evidence": ev, "findings": findings,
              "assumptions": ["Independent randomised units, complete assignment roster and no interference.",
                              "One prespecified primary outcome at a fixed horizon, with complete follow-up."],
              "next_steps": [f["recommendation"] for f in findings]}
    if findings:
        message = ("Effect withheld. The outcome distribution and unequal allocation make this analysis unreliable."
                   if findings[0]["check"] in {"sparse_unequal_allocation", "skew_unequal_allocation"}
                   else "Effect withheld pending data reconciliation.")
        return {**result, "verdict": "not_identified", "summary": message}
    est = cs.diff_in_means(y, t, outcome_type=outcome_type)
    summary = ("The interval includes zero. Equivalence has not been tested."
               if est["ci_low"] <= 0 <= est["ci_high"]
               else "The interval excludes zero. Review practical importance and guardrail metrics.")
    if minimum_effect is not None:
        value = _practical(est["ci_low"], est["ci_high"], minimum_effect)
        result["practical_effect"] = value
        summary = {"clears": "The interval clears the minimum improvement.",
                   "below": "The interval lies below the minimum improvement.",
                   "uncertain": "The interval includes the minimum improvement. Practical benefit is unresolved."}[value]
    if outcome_type == "binary":
        result["assumptions"].append("The interval describes the absolute risk difference. The exact test is separate.")
        if (est["ci_low"] > 0 or est["ci_high"] < 0) != (est["p_value"] < .05):
            result.pop("practical_effect", None)
            return {**result, "verdict": "caution", "estimate": est,
                    "summary": "The interval and exact test disagree at 5%. Withhold a directional decision.",
                    "next_steps": ["Check event counts and consult the prespecified analysis plan."]}
        if minimum_effect is not None:
            change = _one_change(y, t, minimum_effect, result["practical_effect"])
            if change:
                ev["one_event_sensitivity"] = change
    return {**result, "verdict": "valid", "estimate": est, "summary": summary}
