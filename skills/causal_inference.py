"""
Causal Inference skill.

Estimates the effect of a binary treatment on an outcome — for randomised experiments
(A/B tests) and observational data — and says whether the estimate can be trusted.

Every number is computed in code (ds_workbench/core/causal_stats.py): sample-ratio mismatch, covariate
balance, propensity overlap, power, and effect estimates with confidence intervals. The model
reads that evidence, chooses the design and estimate, and names the threats to validity —
especially bad controls (covariates measured after treatment) and confounding. The estimate
it picks is recomputed in code, so no number in the result is model-written.

    from ds_workbench import causal_inference
    r = causal_inference.analyze(df, treatment_col="variant", outcome_col="revenue",
                                 randomized=True, pre_outcome_col="revenue_prev_30d")
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from ds_workbench.core import causal_stats as cs
from ds_workbench.core.experiment import SRM_ALPHA, contrast
from skills.api_retry import api_call, get_client, skill_entry, strict_tool, tool_input
from skills.dtypes import is_text
from skills.models import role
from skills.result import SkillResult

_CHECKS = ["sample_ratio_mismatch", "covariate_imbalance", "confounding", "bad_control",
           "low_overlap", "underpowered", "time_trend_or_novelty", "multiple_comparisons",
           "interference", "pre_trend", "anticipation", "composition_change", "staggered_adoption",
           "other"]
_ESTIMATES = ["difference_in_means", "regression_adjustment", "cuped", "inverse_propensity_weighting",
              "difference_in_differences"]

_TOOL = {
    "name": "report_causal_analysis",
    "description": "Report whether the treatment effect is identified, which estimate to trust, and the threats to validity",
    "input_schema": {
        "type": "object",
        "required": ["verdict", "design", "identification_strategy", "recommended_estimate",
                     "findings", "assumptions", "summary", "next_steps"],
        "properties": {
            "verdict": {
                "type": "string", "enum": ["valid", "caution", "not_identified"],
                "description": ("valid: the recommended estimate can be acted on; caution: usable with stated "
                                "caveats; not_identified: no estimate here can be trusted as causal"),
            },
            "design": {"type": "string", "enum": ["randomized_experiment", "observational"]},
            "identification_strategy": {
                "type": "string",
                "enum": ["randomization", "selection_on_observables", "difference_in_differences",
                         "instrumental_variables", "regression_discontinuity", "none_credible"],
            },
            "recommended_estimate": {
                "type": "object",
                "required": ["method", "exclude_covariates", "rationale"],
                "properties": {
                    "method": {"type": "string", "enum": _ESTIMATES,
                               "description": "Which of the computed estimates to report"},
                    "exclude_covariates": {
                        "type": "array", "items": {"type": "string"},
                        "description": "Covariates to leave out of adjustment, e.g. ones measured after treatment",
                    },
                    "rationale": {"type": "string"},
                },
            },
            "findings": {
                "type": "array",
                "items": {
                    "type": "object",
                    "required": ["check", "severity", "column", "evidence", "recommendation"],
                    "properties": {
                        "check": {"type": "string", "enum": _CHECKS},
                        "severity": {"type": "string", "enum": ["critical", "warning", "info"]},
                        "column": {"type": "string", "description": "Column involved, or '' if none"},
                        "evidence": {"type": "string", "description": "The computed numbers behind the finding"},
                        "recommendation": {"type": "string"},
                    },
                },
            },
            "assumptions": {"type": "array", "items": {"type": "string"},
                            "description": "Assumptions the estimate relies on, in plain language"},
            "summary": {"type": "string", "description": "2-3 sentences a stakeholder can act on"},
            "next_steps": {"type": "array", "items": {"type": "string"}},
        },
    },
}


# ── Evidence (all computed) ───────────────────────────────────────────────────

def _covariate_matrix(df: pd.DataFrame, cols: list[str]) -> tuple[np.ndarray, list[str]]:
    """Numeric covariates as-is; low-cardinality text one-hot (drop first); IDs skipped."""
    parts, names = [], []
    for c in cols:
        s = df[c]
        if pd.api.types.is_bool_dtype(s) or pd.api.types.is_numeric_dtype(s):
            parts.append(s.astype(float).fillna(s.astype(float).median()).to_numpy()[:, None]); names.append(c)
        elif is_text(s) and 1 < s.nunique() <= 20:
            dummies = pd.get_dummies(s.astype(str), prefix=c, drop_first=True).astype(float)
            parts.append(dummies.to_numpy()); names.extend([c] * dummies.shape[1])
    return (np.hstack(parts) if parts else np.empty((len(df), 0))), names


def _default_covariates(df, exclude: set[str]) -> list[str]:
    out = []
    for c in df.columns:
        if c in exclude:
            continue
        s = df[c]
        if pd.api.types.is_datetime64_any_dtype(s):
            continue
        if is_text(s) and s.nunique() > 20:   # identifiers / free text
            continue
        out.append(c)
    return out


def _fmt(est: dict) -> dict:
    # Round only for display. Near-zero intervals must survive recomputation.
    return dict(est)


def compute_evidence(df: pd.DataFrame, treatment_col: str, outcome_col: str,
                     covariates: list[str] | None = None, randomized: bool | None = None,
                     pre_outcome_col: str | None = None, expected_treated_share: float = 0.5,
                     treated_value=None) -> dict:
    """Every statistic the analysis rests on, plus the estimate functions to recompute choices."""
    for col in [treatment_col, outcome_col] + ([pre_outcome_col] if pre_outcome_col else []):
        if col not in df.columns:
            raise ValueError(f"Column '{col}' not found")
    data = df.dropna(subset=[treatment_col, outcome_col]).reset_index(drop=True)
    assigned, labels = contrast(df[treatment_col], treated_value)
    t = assigned[df[outcome_col].notna().to_numpy()]
    if treatment_col == outcome_col or pre_outcome_col in {treatment_col, outcome_col}:
        raise ValueError("Treatment, outcome and pre-treatment outcome must be distinct")
    if set(covariates or []) & {treatment_col, outcome_col}:
        raise ValueError("Treatment and outcome cannot be adjustment variables")
    y = data[outcome_col].astype(float).to_numpy()
    if covariates is None:
        covariates = _default_covariates(data, {treatment_col, outcome_col, pre_outcome_col})
    X, x_names = _covariate_matrix(data, covariates)

    ev: dict = {
        "n": int(len(data)), "dropped_missing_rows": int(len(df) - len(data)), "contrast": labels,
        "missing_by_arm": {key: int((df[outcome_col].isna().to_numpy() & (assigned == i)).sum())
                           for i, key in enumerate(("control", "treated"))},
        "treatment_col": treatment_col, "outcome_col": outcome_col,
        "design_declared": ("randomized" if randomized else "observational") if randomized is not None else "not stated",
        "outcome_binary": bool(set(np.unique(y)) <= {0.0, 1.0}),
        "covariates": covariates,
    }
    # A designed split only exists in an experiment; observational groups are whatever they are
    if randomized is False:
        ev["sample_ratio"] = {"n_treated": int(t.sum()), "n_control": int((1 - t).sum()),
                              "note": "not applicable: observational data has no designed split"}
    else:
        ev["sample_ratio"] = cs.srm(int(assigned.sum()), int((1 - assigned).sum()), expected_treated_share)

    estimates = {"difference_in_means": cs.diff_in_means(y, t)}
    if X.shape[1]:
        estimates["regression_adjustment"] = cs.ols_effect(y, t, X)
    if pre_outcome_col:
        pre = data[pre_outcome_col].astype(float).fillna(data[pre_outcome_col].median()).to_numpy()
        estimates["cuped"] = cs.cuped(y, t, pre)
    ps = None
    if X.shape[1]:
        ps = cs.propensity_scores(t, X)
        estimates["inverse_propensity_weighting"] = cs.ipw(y, t, ps)
        ev["propensity_overlap"] = cs.overlap(ps, t)
    ev["estimates"] = {k: _fmt(v) for k, v in estimates.items()}
    ev["mde_80pct_power"] = round(cs.mde(estimates["difference_in_means"]["se"]), 6)
    if randomized is not True:
        # How strong would an unmeasured confounder have to be to explain the adjusted estimate away?
        best = estimates.get("regression_adjustment") or estimates["difference_in_means"]
        ev["sensitivity_e_value"] = {"for_estimate": best["method"],
                                     **cs.e_value(best["effect"], best["ci_low"], best["ci_high"], float(y.std()))}

    # Balance, outcome correlation, and how much the adjusted estimate moves without each
    # covariate — a covariate that shifts it a lot and is imbalanced in a randomised test is
    # the signature of a bad control (measured after treatment).
    balance = []
    for c in covariates:
        Xc, _ = _covariate_matrix(data, [c])
        if not Xc.shape[1]:
            continue
        col_smd = max((abs(cs.smd(Xc[:, j], t)) for j in range(Xc.shape[1])), default=0.0)
        corr = max((abs(float(np.corrcoef(Xc[:, j], y)[0, 1])) for j in range(Xc.shape[1])
                    if Xc[:, j].std() > 0), default=0.0)
        if not np.isfinite(col_smd):
            raise ValueError(f"{c} perfectly separates the groups. Check assignment and covariate timing.")
        row = {"covariate": c, "abs_smd": round(col_smd, 3), "abs_corr_with_outcome": round(corr, 3)}
        if X.shape[1] > Xc.shape[1]:
            keep = [i for i, name in enumerate(x_names) if name != c]
            without = cs.ols_effect(y, t, X[:, keep])["effect"]
            row["adjusted_effect_without_it"] = round(without, 6)
        balance.append(row)
    ev["balance"] = sorted(balance, key=lambda r: -r["abs_smd"])

    ev["_recompute"] = {"y": y, "t": t, "X": X, "x_names": x_names, "ps": ps,
                        "pre": pre if pre_outcome_col else None, "data": data}
    return ev


def _enforce_design(out: dict) -> None:
    """A model may raise an additional concern, never waive a design failure."""
    ev = out["evidence"]
    issues = []
    ratio = ev.get("sample_ratio", {})
    if ev.get("design_declared") == "randomized" and ratio.get("p_value", 1) < SRM_ALPHA:
        issues.append(("sample_ratio_mismatch", "The assignment split requires reconciliation."))
    if ev.get("dropped_missing_rows"):
        issues.append(("attrition", "Reconcile missing outcomes by arm before causal interpretation."))
    if out.get("identification_strategy") == "none_credible":
        issues.append(("identification", "No credible identification strategy was established."))
    if ev.get("pre_trend_test", {}).get("p_value", 1) < .05:
        issues.append(("pre_trend", "The groups were diverging before the intervention. Review the design."))
    if ev.get("units_switching_group"):
        issues.append(("composition_change", "Treatment group changes within units."))
    if ev.get("design_declared") == "randomized" and out["estimate"]["method"] == "regression_adjustment":
        for row in ev["balance"]:
            if row["abs_smd"] > .5 and row["covariate"] not in out["estimate"]["excluded_covariates"]:
                issues.append(("bad_control", f"Check timing of the imbalanced adjustment variable {row['covariate']}."))
    if ev.get("design_declared") != "randomized" and "pre_trend_test" not in ev:
        issues.append(("confounding", "An adjusted association alone does not establish a causal contrast."))
    if not isinstance(out.get("findings"), list) or out.get("verdict") not in {"valid", "caution", "not_identified"}:
        raise ValueError("Incomplete causal assessment")
    for check, reason in issues:
        out["findings"].append({"severity": "critical", "check": check, "column": "",
                                "evidence": reason, "recommendation": "Reconcile the design and repeat the analysis."})
    if issues or any(f.get("severity") == "critical" for f in out["findings"]):
        out["verdict"] = "not_identified"
    elif "pre_trend_test" in ev and out["verdict"] == "valid":
        out["verdict"] = "caution"
    if out["verdict"] != "valid":
        out["summary"] = "Descriptive estimate only. Resolve the study design and diagnostics before acting."
        out["next_steps"] = [s for _, s in issues] or ["Review the design with the study owner."]


def _final_estimate(ev: dict, method: str, exclude: list[str]) -> dict:
    """Recompute the model's chosen estimate (minus excluded covariates) in code."""
    r = ev["_recompute"]
    keep = [i for i, name in enumerate(r["x_names"])
            if name not in exclude]
    X = r["X"][:, keep] if r["X"].shape[1] else r["X"]
    if set(exclude) - set(ev["covariates"]):
        raise ValueError("The chosen exclusion is not an adjustment variable")
    if method == "cuped" and r["pre"] is not None:
        est = cs.cuped(r["y"], r["t"], r["pre"])
    elif method == "regression_adjustment" and X.shape[1]:
        est = cs.ols_effect(r["y"], r["t"], X)
    elif method == "inverse_propensity_weighting" and X.shape[1]:
        est = cs.ipw(r["y"], r["t"], cs.propensity_scores(r["t"], X))
    elif method == "difference_in_means":
        est = cs.diff_in_means(r["y"], r["t"])
    else:
        raise ValueError(f"{method} is unavailable with these inputs and exclusions. Select a supported estimate.")
    out = _fmt(est)
    out["excluded_covariates"] = [c for c in exclude if c in ev["covariates"]]
    return out


# ── Skill entry point ─────────────────────────────────────────────────────────

@skill_entry("causal_inference")
def analyze(
    df: pd.DataFrame,
    treatment_col: str,
    outcome_col: str,
    covariates: list[str] | None = None,
    randomized: bool | None = None,
    pre_outcome_col: str | None = None,
    expected_treated_share: float = 0.5,
    treated_value=None,
    context: str = "",
    session=None,
) -> dict:
    """Estimate a treatment effect and judge whether it is causally credible.

    Args:
        df: One row per unit (user, account, store...).
        treatment_col: Binary treatment/variant column.
        outcome_col: Numeric or 0/1 outcome.
        covariates: Columns to check balance on and adjust for. Default: all other numeric and
            low-cardinality columns. Include only things measured before treatment.
        randomized: True for an A/B test, False for observational data, None if unsure.
        pre_outcome_col: The outcome measured before treatment, enabling CUPED.
        expected_treated_share: The designed treatment share, for the sample-ratio check.
        treated_value: Explicit treatment label. Recognised defaults are 1, True, B and promo.
        context: What decision the estimate informs.
    """
    try:
        return _analyze(df, treatment_col, outcome_col, covariates, randomized, pre_outcome_col,
                        expected_treated_share, treated_value, context, session)
    except Exception as exc:
        return SkillResult({"error": str(exc)}, skill="causal_inference")


def _analyze(df, treatment_col, outcome_col, covariates, randomized, pre_outcome_col,
             expected_treated_share, treated_value, context, session):
    if session is not None and not context:
        context = getattr(session, "context", "")
    ev = compute_evidence(df, treatment_col, outcome_col, covariates, randomized,
                          pre_outcome_col, expected_treated_share, treated_value)
    shown = {k: v for k, v in ev.items() if not k.startswith("_")}
    context_line = f"\nDecision this informs: {context}\n" if context else ""

    response = api_call(
        get_client().messages.create,
        **role("analysis"),
        max_tokens=16000,
        tools=[strict_tool(_TOOL)],
        tool_choice={"type": "auto"},
        messages=[{
            "role": "user",
            "content": f"""You are a senior data scientist reviewing a causal analysis before anyone acts on it.
Treatment: '{treatment_col}'. Outcome: '{outcome_col}'.{context_line}
Evidence (computed from the data; every number below is exact):
{json.dumps(shown, indent=1, default=str)}

Decide whether the effect of the treatment on the outcome is identified, and which computed
estimate to report. What to weigh:
- Design. In a randomised experiment, the split should match the design (sample_ratio p_value
  far below 0.01 means assignment or logging is broken, and no estimate is trustworthy until
  it's explained), and pre-treatment covariates should be balanced (abs_smd under ~0.1).
- Bad controls. A covariate affected by the treatment (measured after it, or a mediator) must
  not be adjusted for: it biases the estimate. In a randomised test, a covariate that is badly
  imbalanced, or that moves the adjusted estimate a lot when dropped
  (adjusted_effect_without_it), is a likely bad control; name it in exclude_covariates. Judge
  timing from names and context too.
- Observational data. Treated and control groups differ, so the difference in means is
  confounded unless adjusted; adjustment only removes measured confounding, so state what
  unmeasured confounders could remain. Poor propensity overlap means some units have no
  comparable counterparts.
- Precision. If the confidence interval is wide or the observed effect is below
  mde_80pct_power, say what effect the test could and could not have detected.
- Prefer CUPED or regression adjustment on pre-treatment covariates in a clean randomised test
  (same target, smaller interval); prefer regression adjustment or IPW for observational data.
- Sensitivity (observational): sensitivity_e_value is the risk ratio an unmeasured confounder
  would need with both treatment and outcome to explain the estimate away (e_value_ci: to make
  the interval include zero). Near 1 means fragile; say how plausible such a confounder is.

Your verdict and findings must agree with the evidence. Report your results by calling the
report_causal_analysis tool.""",
        }],
    )

    out = tool_input(response, _TOOL["name"])
    choice = out["recommended_estimate"]
    out["estimate"] = _final_estimate(ev, choice["method"], choice.get("exclude_covariates") or [])
    out["evidence"] = shown
    _enforce_design(out)
    result = SkillResult(out, skill="causal_inference")
    if session is not None:
        session.register("causal_inference", result)
    return result


# ── Difference-in-differences ─────────────────────────────────────────────────

_EVENT_STUDY_MAX_PERIODS = 30


@skill_entry("causal_inference")
def did(
    df: pd.DataFrame,
    outcome_col: str,
    group_col: str,
    time_col: str,
    treatment_start,
    unit_col: str | None = None,
    treated_value=None,
    context: str = "",
    session=None,
) -> dict:
    """Difference-in-differences for a change rolled out to one group at a known time.

    Args:
        df: One row per unit per period (panel) or per observation per period.
        outcome_col: Numeric outcome.
        group_col: Which group got the change (2 values).
        time_col: Period column (dates or ordered numbers).
        treatment_start: First period the change was live (same type as time_col).
        unit_col: Unit identifier (store, user...) for cluster-robust standard errors.
        treated_value: Which group_col value is the treated group.
        context: What decision the estimate informs.
    """
    try:
        return _did(df, outcome_col, group_col, time_col, treatment_start, unit_col, treated_value,
                    context, session)
    except Exception as exc:
        return SkillResult({"error": str(exc)}, skill="causal_inference")


def compute_did_evidence(df, outcome_col, group_col, time_col, treatment_start, unit_col=None,
                         treated_value=None) -> dict:
    cols = [outcome_col, group_col, time_col] + ([unit_col] if unit_col else [])
    for col in cols:
        if col not in df.columns:
            raise ValueError(f"Column '{col}' not found")
    data = df.dropna(subset=cols).reset_index(drop=True)
    if unit_col and data.duplicated([unit_col, time_col]).any():
        raise ValueError("DiD needs one observation per unit and period")
    if len(data) != len(df):
        raise ValueError("DiD has missing panel observations. Reconcile group, unit, time and outcome coverage.")
    treated, labels = contrast(data[group_col], treated_value)
    y = data[outcome_col].astype(float).to_numpy()
    time = data[time_col]
    start = pd.Timestamp(treatment_start) if pd.api.types.is_datetime64_any_dtype(time) else treatment_start
    post = (time >= start).astype(int).to_numpy()
    periods = np.sort(time.unique())
    if not (time < start).any() or not post.any():
        raise ValueError("Need periods both before and after treatment_start")
    index = {p: i + 1 for i, p in enumerate(periods)}
    time_index = time.map(index).to_numpy()
    clusters = data[unit_col].to_numpy() if unit_col else None

    ev: dict = {
        "contrast": labels, "n_rows": int(len(data)), "n_periods": int(len(periods)),
        "n_pre_periods": int(sum(1 for p in time.unique() if p < start)),
        "treatment_start": str(treatment_start),
        "n_units": int(data[unit_col].nunique()) if unit_col else None,
        "n_treated_units": int(data.loc[treated == 1, unit_col].nunique()) if unit_col else int(treated.sum()),
        "n_control_units": int(data.loc[treated == 0, unit_col].nunique()) if unit_col else int((1 - treated).sum()),
        "standard_errors": "clustered by unit" if unit_col else "heteroskedasticity-robust (no unit column)",
    }
    means = {}
    for g, gname in ((1, "treated"), (0, "control")):
        for p_, pname in ((0, "pre"), (1, "post")):
            m = (treated == g) & (post == p_)
            means[f"{gname}_{pname}"] = round(float(y[m].mean()), 6) if m.any() else None
    ev["group_means"] = means
    ev["estimates"] = {"difference_in_differences": _fmt(cs.did(y, treated, post, clusters))}
    ev["pre_trend_test"] = (cs.pre_trend(y, treated, time_index, 1 - post, clusters)
                            if ev["n_pre_periods"] >= 2 else
                            {"unavailable": "Only one pre-period. Parallel trends cannot be assessed."})
    if len(periods) <= _EVENT_STUDY_MAX_PERIODS:
        ref = min(i for p, i in index.items() if not p < start) - 1   # last pre-period
        ev["event_study"] = [
            {"period": str(periods[g["period"] - 1]), "relative_period": int(g["period"] - ref),
             "gap_vs_last_pre": round(g["gap_vs_ref"], 6), "se": round(g["se"], 6),
             "p_value": float(f"{g['p_value']:.3g}")}
            for g in cs.event_study(y, treated, time_index, ref, clusters)]
    if unit_col:
        switches = data.groupby(unit_col)[group_col].nunique()
        ev["units_switching_group"] = int((switches > 1).sum())
    ev["_recompute"] = {"y": y, "treated": treated, "post": post, "clusters": clusters}
    return ev


def _did(df, outcome_col, group_col, time_col, treatment_start, unit_col, treated_value, context, session):
    if session is not None and not context:
        context = getattr(session, "context", "")
    ev = compute_did_evidence(df, outcome_col, group_col, time_col, treatment_start, unit_col, treated_value)
    shown = {k: v for k, v in ev.items() if not k.startswith("_")}
    context_line = f"\nDecision this informs: {context}\n" if context else ""

    response = api_call(
        get_client().messages.create,
        **role("analysis"),
        max_tokens=16000,
        tools=[strict_tool(_TOOL)],
        tool_choice={"type": "auto"},
        messages=[{
            "role": "user",
            "content": f"""You are a senior data scientist reviewing a difference-in-differences analysis before anyone acts on it.
A change went live for the '{group_col}' treated group at {treatment_start}; outcome '{outcome_col}' over '{time_col}'.{context_line}
Evidence (computed from the data; every number below is exact):
{json.dumps(shown, indent=1, default=str)}

Difference-in-differences is only causal if, without the change, the treated group's outcome would
have moved in parallel with the control group's. Judge whether that holds:
- Pre-trends: in event_study, gaps before the change (relative_period < 0) should hover around
  zero; pre_trend_test.differential_slope_per_period far from zero (small p_value) means the
  groups were already diverging and the estimate mixes that trend with the effect.
- Anticipation: gaps that move just before the start suggest people reacted early.
- Composition: units switching group (units_switching_group) or entering/leaving around the
  change break the comparison.
- Inference: with few clusters (treated or control units), standard errors are unreliable;
  say so.
Use design 'observational', identification_strategy 'difference_in_differences' (or
'none_credible' if parallel trends clearly fail), and method 'difference_in_differences'.

Your verdict and findings must agree with the evidence. Report your results by calling the
report_causal_analysis tool.""",
        }],
    )
    out = tool_input(response, _TOOL["name"])
    r = ev["_recompute"]
    est = _fmt(cs.did(r["y"], r["treated"], r["post"], r["clusters"]))
    est["excluded_covariates"] = []
    out["estimate"] = est
    out["evidence"] = shown
    _enforce_design(out)
    result = SkillResult(out, skill="causal_inference")
    if session is not None:
        session.register("causal_inference", result)
    return result
