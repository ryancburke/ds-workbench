"""
Decision readiness: is the evidence enough to support the decision the question was asked for?

Separate from analytical readiness (ds_workbench.core.readiness), which asks whether the required
checks ran and passed. Decision readiness takes that as one input and adds what a decision needs:
an identified effect, its direction and size, the decision inputs (costs, value) and the open
assumptions. The report is assembled from deterministic, cited facts.

Statuses (most to least severe):
  not_answerable         the question can't be answered as posed (from the spec)
  insufficient_evidence  analysis incomplete or blocked, or the effect isn't identified
  supported_with_caveats the evidence supports a conclusion, with named caveats
  supported              everything required ran clean, the effect is identified and the
                         decision inputs are in

An interval spanning zero does not establish equivalence.
"""
from __future__ import annotations

import math
from numbers import Real

from ds_workbench.core.causal_stats import srm
from ds_workbench.core.experiment import SRM_ALPHA, continuous_support
from ds_workbench.core.problem_spec import primary_question
from ds_workbench.core.protocol import matches_registration
from ds_workbench.core.readiness import assess

STATUSES = ("not_answerable", "insufficient_evidence", "supported_with_caveats", "supported")
STATUS_LABEL = {"not_answerable": "Not answerable as posed", "insufficient_evidence": "Insufficient evidence",
                "supported_with_caveats": "Supported, with caveats", "supported": "Supported"}
INPUT_KEYS = ("cost", "units", "value_per_outcome_unit", "roi_threshold")


def _finite(x):
    return isinstance(x, Real) and not isinstance(x, bool) and math.isfinite(x)


def _interval(est):
    if not isinstance(est, dict):
        return False
    lo, point, hi = (est.get(k) for k in ("ci_low", "effect", "ci_high"))
    return all(map(_finite, (lo, point, hi))) and lo <= point <= hi and lo < hi


def roi(effect: dict, inputs: dict) -> dict | None:
    """A fixed-price scenario. The interval propagates uncertainty in the effect alone."""
    if not inputs or not _interval(effect):
        return None
    cost, units = inputs.get("cost"), inputs.get("units")
    value, target = inputs.get("value_per_outcome_unit", 1.), inputs.get("roi_threshold")
    if not all(map(_finite, (cost, units, value))) or min(cost, units) <= 0 or not float(units).is_integer():
        return None
    if target is not None and not _finite(target):
        return None
    scale = float(units) * value
    gross = effect["effect"] * scale
    point = (gross - cost) / cost
    lo, hi = sorted((effect[k] * scale - cost) / cost for k in ("ci_low", "ci_high"))
    if not all(map(_finite, (gross, point, lo, hi))):
        return None
    out = {"roi": point, "roi_low": lo, "roi_high": hi, "incremental_value": gross,
           "cost": cost, "units": units, "value_per_outcome_unit": value,
           "assumed_value_per_unit": "value_per_outcome_unit" not in inputs}
    if target is not None:
        out["threshold"] = target
        out["clears_threshold"] = "yes" if lo >= target else "no" if hi < target else "uncertain"
    return out


def _conclusion(est: dict | None) -> str:
    if not _interval(est):
        return "none"
    # The two-sided exact test and the risk-difference interval are not inverses.
    # Require agreement before making a directional claim.
    if not _finite(est.get("p_value")) or not 0 <= est["p_value"] <= 1:
        return "none"
    excludes_zero = est["ci_low"] > 0 or est["ci_high"] < 0
    if excludes_zero != (est["p_value"] < .05):
        return "discordant"
    if excludes_zero:
        return "positive_effect" if est["ci_low"] > 0 else "negative_effect"
    return "no_detectable_effect"


def _supported_outcome(ev, ratio):
    if ev.get("outcome_type") == "binary":
        return True
    support = ev.get("continuous_support")
    if ev.get("outcome_type") != "continuous" or not isinstance(support, dict):
        return False
    try:
        return (support.get("status") == "pass"
                and support == continuous_support(ratio, support.get("pooled_mode_count"),
                                                  support.get("absolute_pooled_skewness")))
    except (TypeError, ValueError, KeyError):
        return False


def _review_complete(ci):
    ev, est = ci.get("evidence") or {}, ci.get("estimate") or {}
    ratio = ev.get("sample_ratio") or {}
    counts = [ratio.get("n_treated"), ratio.get("n_control")]
    return (ci.get("review_method") == "fixed_horizon_v1"
            and ci.get("design") == "randomized_experiment"
            and ci.get("identification_strategy") == "randomization"
            and ev.get("design_declared") == "randomized"
            and ev.get("missing_by_arm") == {"treated": 0, "control": 0}
            and all(isinstance(n, int) and n >= 2 for n in counts)
            and ev.get("n") == sum(counts)
            and ev.get("expected_units") == ev["n"]
            and _finite(ratio.get("expected_treated_share")) and 0 < ratio["expected_treated_share"] < 1
            and _finite(ratio.get("p_value")) and SRM_ALPHA <= ratio["p_value"] <= 1
            and srm(*counts, ratio["expected_treated_share"])["p_value"] >= SRM_ALPHA
            and _supported_outcome(ev, ratio)
            and est.get("method") == "difference_in_means"
            and _finite(est.get("se")) and est["se"] >= 0
            and _conclusion(est) not in ("none", "discordant"))


def _decision_estimate(ci, registered):
    # A registered result with inconsistent provenance cannot supply even a
    # descriptive estimate to the decision ledger.
    fixed_horizon = ci.get("review_method") == "fixed_horizon_v1" or "protocol" in ci
    if ci.get("error") or ci.get("override") is not None or (fixed_horizon and not registered):
        return None
    return ci.get("estimate")


def evidence_ledger(state: dict, analytical: dict, roi_out: dict | None) -> list[dict]:
    """Numbered facts the narrative may cite: what was asked, checked and estimated."""
    ev, spec = [], state.get("spec") or {}
    results = state.get("results") or {}

    def add(source, text):
        ev.append({"id": f"E{len(ev) + 1}", "source": source, "text": text})
    q = primary_question(spec)
    add("spec", f"Question ({q.get('type', '?')}): {q.get('statement', spec.get('question', ''))}; "
                f"assignment: {q.get('assignment', 'n/a')}; spec {spec.get('status', 'missing')}")
    for a in spec.get("assumptions", []):
        if a.get("must_confirm"):
            add("spec", f"Assumption to confirm: {a['statement']}")
    add("readiness", f"Analytical readiness: {analytical['status']} — {analytical['summary']}")
    ver = results.get("data_verification") or {}
    for f in ver.get("findings", []):
        if f["severity"] in ("critical", "warning"):
            add("verification", f"{f['severity']}: {f['table'].split('.')[-1]} — {f['description']}")
    dq = results.get("data_quality") or {}
    if dq and not dq.get("error"):
        add("data_quality", f"Analysis table data quality {dq.get('overall_score', '?')}/100, "
                            f"{sum(f.get('severity') == 'critical' for f in dq.get('findings', []))} critical")
    ci = results.get("causal_inference") or {}
    if ci and not ci.get("error"):
        if ci.get("override") is not None:
            add("causal", "Analyst override declared. The alternative has not been validated. "
                          "Consult the original action and reason before further use.")
        if state.get("method_override"):
            add("design", "The analyst selected the analysis method manually. Check the planned design.")
        registered = matches_registration(ci, spec.get("protocol_sha256"))
        est = _decision_estimate(ci, registered) or {}
        if _interval(est) and _finite(est.get("p_value")):
            add("causal", f"Estimate ({est.get('method')}) {est['effect']:+.5g}, "
                          f"95% interval [{est['ci_low']:+.5g}, {est['ci_high']:+.5g}], "
                          f"p={est['p_value']:.3g}. Analysis verdict {ci.get('verdict')}.")
        detail = ci.get("evidence") or {}
        if ci.get("review_method") == "fixed_horizon_v1":
            if registered:
                plan = ci["protocol"]
                add("design", f"Reconciled {detail['n']:,} assignments against {plan['assignment_snapshot']}. "
                              f"Experiment {plan['experiment_id']}, {plan['outcome_window']}. "
                              f"Protocol {ci['protocol_sha256']}. Review {ci['review_sha256']}.")
            else:
                add("design", "Assignment and protocol evidence for this question remains unverified.")
        if detail.get("data_digest") and isinstance(detail.get("contrast"), dict):
            labels = detail["contrast"]
            add("design", f"{detail.get('outcome_col', '?')} per {detail.get('unit_col', '?')}, "
                          f"{labels.get('treated', '?')} minus {labels.get('control', '?')}. "
                          f"Snapshot {detail.get('snapshot') or 'local'} ({detail['data_digest']}).")
        for f in ci.get("findings", []):
            if f.get("severity") in ("critical", "warning"):
                add("causal", f"{f['severity']}: {f.get('check', '')} — {(f.get('evidence') or f.get('description') or '')[:220]}")
    if roi_out:
        rng = (f" (interval {roi_out['roi_low']:+.0%} to {roi_out['roi_high']:+.0%})"
               if roi_out["roi_low"] is not None and roi_out["roi_high"] is not None else "")
        add("roi", f"ROI {roi_out['roi']:+.0%}{rng} on cost {roi_out['cost']:,.0f} over {roi_out['units']:,} units"
                   + (" — assumes the outcome is already value" if roi_out["assumed_value_per_unit"] else ""))
    return ev


def decision_readiness(state: dict, inputs: dict | None = None, declared: list | None = None) -> dict:
    """Decision status, conclusion, reasons and caveats, ROI and the evidence ledger."""
    spec = state.get("spec") or {}
    results = state.get("results") or {}
    q = primary_question(spec)
    inputs = {k: v for k, v in (inputs or {}).items() if k in INPUT_KEYS and v is not None}
    checks = list(dict.fromkeys([*(declared or ()), *(spec.get("required_checks") or ())]))
    if state.get("selection") and "data_verification" not in checks:
        checks.append("data_verification")
    analytical = assess(results, confirmations=state.get("confirmations"), declared=checks or None)
    reasons, caveats = [], []

    ci = results.get("causal_inference") or {}
    registered = matches_registration(ci, spec.get("protocol_sha256"))
    est = _decision_estimate(ci, registered)
    ratio = (ci.get("evidence") or {}).get("sample_ratio") or {}
    if "cost" in inputs and "units" not in inputs and ratio.get("n_treated"):
        inputs["units"] = ratio["n_treated"]

    status = "insufficient_evidence"
    roi_out = None
    answerability = spec.get("answerability") or {}
    if not spec:
        reasons.append("Frame and confirm the question before interpreting the evidence.")
    elif answerability.get("status") == "not_answerable_as_posed":
        status = "not_answerable"
        reasons.append(answerability.get("reason") or "This question cannot be answered as posed.")
    else:
        if answerability.get("status") not in {"answerable", "answerable_with_gaps"} or any(
                m.get("blocking") for m in spec.get("missing", [])):
            reasons.append("Resolve the blocking gaps in the question.")
        if spec.get("status") != "confirmed":
            reasons.append("The problem spec was never confirmed by a person.")
        if any(a.get("must_confirm") for a in spec.get("assumptions", [])):
            reasons.append("Resolve outstanding assumptions and confirm the revised specification.")
        if analytical["status"] in ("blocked", "incomplete"):
            reasons.append(f"Analytical readiness is {analytical['label'].lower()}. {analytical['summary']}")
        elif analytical["status"] == "caution":
            caveats.append("Inspect the flagged checks before acting.")
        if q.get("type") != "causal":
            reasons.append("Passing data checks alone cannot answer this type of question.")
        elif q.get("assignment") != "randomized":
            reasons.append("Without confirmed random assignment, selection and confounding remain plausible.")
        elif ci.get("override") is not None:
            reasons.append("Analyst override declared. Resolve the departure before using the review for a decision.")
        elif not registered:
            reasons.append("Confirm this question with the saved protocol SHA-256 and reconcile the independent "
                           "assignment log with review_registered_experiment().")
        elif ci.get("error") or ci.get("verdict") != "valid" or not _review_complete(ci):
            reasons.append("A complete fixed-horizon randomised review with a valid interval and consistent test is required.")
        if not reasons:
            status = "supported"
            if ci.get("practical_effect") in ("below", "uncertain"):
                caveats.append(ci["summary"])
            if "cost" in inputs and "value_per_outcome_unit" in inputs and analytical["status"] == "ready_for_review":
                roi_out = roi(est, inputs)
            if roi_out:
                if roi_out.get("clears_threshold") == "uncertain":
                    caveats.append("The return interval spans the chosen threshold.")
            elif inputs or (spec.get("decision") or {}).get("inputs_needed"):
                caveats.append("ROI needs clean checks, a positive cost, exposure count and explicit value per outcome unit.")
            if caveats:
                status = "supported_with_caveats"
    if status in ("insufficient_evidence", "not_answerable") and (inputs or (spec.get("decision") or {}).get("inputs_needed")):
        caveats.append("ROI not computed. Establish the effect and confirm costs and value first.")

    return {
        "status": status, "label": STATUS_LABEL[status],
        # The conclusion can't outrun the status: an estimate behind insufficient evidence isn't one
        "conclusion": ("none" if status == "not_answerable" else
                       "not_established" if status == "insufficient_evidence" else _conclusion(est)),
        "estimate_direction": _conclusion(est),
        "estimate": est if status.startswith("supported") else None, "roi": roi_out,
        "inputs": {k: v for k, v in inputs.items() if _finite(v)},
        "reasons": reasons, "caveats": caveats,
        "analytical": {k: analytical[k] for k in ("status", "label", "summary", "missing", "failed")},
        "evidence": evidence_ledger(state, analytical, roi_out),
    }


# ── The narrative: every claim must cite the ledger ──────────────────────────

SECTIONS = ("established", "not_established", "alternative_explanations", "assumptions_and_limitations",
            "options_and_tradeoffs", "next_steps")


def report(d: dict, state: dict) -> dict:
    """Create each statement and its ledger entry together. No free-form model text."""
    evidence = list(d["evidence"])
    narrative = {s: [] for s in SECTIONS}

    def add(section, source, text):
        item = {"id": f"E{len(evidence)+1}", "source": source, "text": text}
        evidence.append(item)
        claim = {"text": text, "cites": [item["id"]]}
        if section == "headline":
            narrative[section] = claim
        else:
            narrative[section].append(claim)

    spec = state.get("spec") or {}
    q = primary_question(spec)
    supported = d["status"].startswith("supported")
    if supported:
        label = {"positive_effect": "Positive estimated effect", "negative_effect": "Negative estimated effect",
                 "no_detectable_effect": "No detectable effect"}[d["conclusion"]]
        outcome = state["results"]["causal_inference"]["protocol"]["outcome"]
        add("headline", "conclusion", f"{label} on {outcome}.")
        for item in evidence:
            if item["source"] in ("causal", "design", "roi"):
                narrative["established"].append({"text": item["text"], "cites": [item["id"]]})
        if d["conclusion"] == "no_detectable_effect":
            add("assumptions_and_limitations", "interval",
                "The interval includes zero. Smaller effects could still matter. Equivalence has not been tested.")
        decision = (spec.get("decision") or {}).get("statement")
        if decision:
            add("options_and_tradeoffs", "option", f"Option under review — {decision}. Check guardrails before acting.")
        if d["roi"]:
            add("assumptions_and_limitations", "economics",
                "The return scenario holds exposure, cost and value per outcome fixed.")
        for assumption in state["results"]["causal_inference"].get("assumptions", []):
            add("assumptions_and_limitations", "assumption", assumption)
    else:
        add("headline", "conclusion", d["label"] + ".")
        for reason in d["reasons"]:
            add("not_established", "readiness", reason)
        if q.get("type") == "causal":
            add("next_steps", "design_review",
                "Check the comparison group and assignment records. Consider a randomised holdout test if feasible.")
        else:
            add("next_steps", "scope", "Define the evidence needed for this question and review it with an analyst.")
    for caveat in d["caveats"]:
        add("assumptions_and_limitations", "limitation", caveat)
    return {**d, "evidence": evidence, "narrative": narrative, "dropped": [], "question": spec.get("question", "")}


def validate_narrative(narrative: dict, evidence: list[dict]) -> dict:
    """Validate a saved report against the independently computed ledger."""
    facts = {e["id"]: e for e in evidence}
    dropped, out = [], {}
    for sec in (*SECTIONS, "headline"):
        kept = []
        claims = [narrative.get(sec)] if sec == "headline" else narrative.get(sec) or []
        for c in claims:
            if not isinstance(c, dict):
                continue
            cites = c.get("cites") or []
            fact = facts.get(cites[0]) if len(cites) == 1 and isinstance(cites[0], str) else None
            if (not fact or fact["text"] != c.get("text") or not fact["text"]
                    or (sec == "headline" and fact["source"] != "conclusion")
                    or (sec == "established" and fact["source"] not in {"causal", "design", "roi"})):
                dropped.append({"section": sec, "text": c.get("text", ""), "reason": f"unsupported citation {cites}"})
                continue
            kept.append({"text": fact["text"], "cites": cites})
        out[sec] = (kept[0] if kept else None) if sec == "headline" else kept
    return {"narrative": out, "dropped": dropped}
