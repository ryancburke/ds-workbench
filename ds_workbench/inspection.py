"""Read-only explanations from aggregate results. No rows, file paths or new evidence."""
from html import escape

import pandas as pd

from .core.causal_stats import _risk_limits, _welch
from .core.protocol import canonical
from .follow_up import _instant, _through, _utc


def _table(rows):
    # Object dtype keeps unknown counts distinct from zero and preserves native precision.
    return pd.DataFrame(rows, columns=["step", "value", "rule"], dtype=object).set_index("step")


def with_overlap(counts):
    """Missing IDs are disjoint from all present IDs. Affected is the union."""
    if "affected" in counts:
        counts["overlap"] = counts.missing + counts.repeated + counts.wrong_arm - counts.affected
    return counts


def _roster_steps(result):
    diagnostics = result["diagnostics"]
    assigned = result["assigned"]
    rows = [("assigned", assigned, "Distinct IDs in the independent assignment log"),
            ("rows", result["rows"], "Delivered rows, including repeats and unexpected IDs")]
    if result["distinct"] is None:
        return rows + [("affected", None, "Unreadable delivery labels. Assignment counts are unknown.")]
    missing, unexpected, extra = (diagnostics.get(k, 0) for k in ("missing_units", "unexpected_units", "duplicate_rows"))
    repeated, wrong, affected = (sum(r[k] for r in result["by_arm"]) for k in ("repeated", "wrong_arm", "affected"))
    overlap = missing + repeated + wrong - affected
    return rows + [
        ("missing", missing, "Assigned IDs absent from the delivery"),
        ("unexpected", unexpected, "Distinct IDs outside the log, excluded from arm counts"),
        ("distinct", result["distinct"], f"Assigned − missing + unexpected = {assigned} − {missing} + {unexpected}"),
        ("extra_rows", extra, "All rows beyond the first per delivered ID, including unexpected IDs"),
        ("row_balance", assigned-missing+unexpected+extra,
         f"Expected delivered rows = {assigned} − {missing} + {unexpected} + {extra}"),
        ("repeated", repeated, "Assigned IDs appearing more than once, counted once each"),
        ("wrong_arm", wrong, "Assigned IDs with any incorrect label, even on a later copy"),
        ("conflicting_arms", diagnostics.get("conflicting_arms", 0), "All delivered IDs with multiple labels"),
        ("overlap", overlap, "Assigned IDs both repeated and mislabeled. Missing IDs cannot overlap."),
        ("affected", affected, f"Union by assigned ID = {missing} + {repeated} + {wrong} − {overlap} overlapping"),
    ]


def roster(result):
    return _table(_roster_steps(result) + [
        ("unexpected_conflicts", result.unexpected_conflicts,
         "Conflicting labels outside the assignment log, excluded from the assigned-arm table"),
        ("unexpected_extra_rows", result["rows"] - sum(row["rows"] for row in result["by_arm"]) - result.unexpected_units,
         "Rows after the first per unexpected ID, excluded from the assigned-arm table"),
        ("matches", result.matches, "Every assigned ID appears once under its original arm, with no extras")])


def delivery(result):
    extract = _instant(result["as_of"])
    lag_cutoff = _utc(_through(extract, extract, result["lag_days"]))
    rows = _roster_steps(result) + [
        ("window_days", result["window_days"], "Window end = assignment time + this many 24-hour days"),
        ("as_of", result["as_of"], "Extract time. A later window end is still open."),
        ("complete_through", result["complete_through"], "Source covers ends at or before this guaranteed time"),
        ("lag_cutoff", lag_cutoff, f"Extract time − {result['lag_days']} elapsed reporting days"),
        ("mature_through", result["mature_through"], "Earlier of source coverage and lag cutoff, inclusive"),
    ]
    for name, rule in [
        ("open", "End after extract time. Count this first."),
        ("source_only", "Closed, reporting delay elapsed, source still behind"),
        ("lag_only", "Closed, source covers end, reporting delay outstanding"),
        ("both", "Closed, both source coverage and reporting delay outstanding"),
        ("covered", "Window end at or before both cutoffs"),
    ]:
        counts = [arm[name] for arm in result["by_arm"]]
        rows.append((name, sum(counts), f"{rule} · {counts[0]} + {counts[1]} by assigned arm"))
    rows.extend([
        ("waiting", result["waiting"], f"Assigned − covered = {result['assigned']} − {result['covered']}"),
        ("required_through", result["required_through"], "Latest assigned window end, including missing IDs"),
        ("earliest_review_at", result["earliest_review_at"], "Latest end + reporting lag. Also require coverage and a clean roster."),
        ("status", result["status"], "Reject roster defects first, then wait for time. Outcomes remain unchecked."),
    ])
    return _table(rows)


def snapshot(result):
    return _table([
        ("status", result.status, result["reason"] or "Compare by assigned ID before considering order"),
        ("assigned", result["assigned"], "Count checked against the protected record"),
        ("roster_matches", result.roster_matches, "Original ID and arm mapping with exactly one row per ID"),
        ("outcomes_changed", result["outcomes_changed"],
         "Compare numeric values sorted by ID. The fingerprint cannot reveal which or how many changed."),
        ("order_changed", result["order_changed"], "Compare the sequence of IDs separately"),
        ("matches", result.matches, "Only same or reordered confirms values. Unknown evidence blocks reuse."),
    ])


def _interval(report, est):
    binary = report["protocol"]["outcome_type"] == "binary"
    unit = "absolute probability" if binary else report["protocol"]["outcome"]
    rows = [("method", est["interval_method"], f"95% interval in {unit} units"),
            ("mean_treated", est["mean_treated"], "Treated arm mean"),
            ("mean_control", est["mean_control"], "Control arm mean")]
    terms = {}
    low, high = "Reported lower limit", "Reported upper limit"
    if binary and est["interval_method"] == "Newcombe-Wilson":
        ratio = report["evidence"]["sample_ratio"]
        limits = {}
        p, q = est["mean_treated"], est["mean_control"]
        endpoints = _risk_limits(p, ratio["n_treated"], q, ratio["n_control"], _steps=limits)
        if (p - q, *endpoints) != (est["effect"], est["ci_low"], est["ci_high"]):
            return rows + [("stop", "Hold", "The saved rates and counts do not reproduce the reported limits.")]
        for arm, (lower, upper) in limits.items():
            rows.extend([
                (arm+"_low", lower, f"Lower Wilson limit for the {arm} event rate"),
                (arm+"_high", upper, f"Upper Wilson limit for the {arm} event rate"),
            ])
        low = "Effect − √((treated rate − treated_low)² + (control_high − control rate)²)"
        high = "Effect + √((treated_high − treated rate)² + (control rate − control_low)²)"
    if "arm_summaries" in report and not binary:
        # Use the same operations as the estimator. Do not mix new arithmetic
        # with saved endpoints if a historical calculation cannot be reproduced.
        arms, ratio = report["arm_summaries"], report["evidence"]["sample_ratio"]
        try:
            same_n = all(arms[k]["count"] == ratio["n_"+k] for k in ("treated", "control"))
            matched = same_n and canonical(_welch(**arms, _steps=terms)) == canonical(est)
        except (ValueError, ArithmeticError, KeyError, TypeError):
            matched = False
        rows.append(("arithmetic_matches", matched,
                     "Recompute Welch from the two saved summaries. Source rows remain unchecked."))
        if not matched:
            rows.append(("stop", "Hold", "Recover the original inputs and environment before relying on this result."))
            return rows
        for arm, letter in (("treated", "a"), ("control", "b")):
            summary = arms[arm]
            rows.extend([
                (arm+"_variance", summary["sample_variance"], f"Sample variance with divisor {summary['count'] - 1}"),
                (arm+"_term", terms[arm+"_term"], f"{letter} = {arm} variance / {summary['count']}"),
                (arm+"_correction", summary["mean_correction"], "Retained rounding remainder of the arm mean"),
            ])
    rows.extend([
        ("effect", est["effect"], "Treated − control, including retained mean corrections" if terms else "Treated − control"),
        ("se", est["se"], "Square root of a + b" if terms else
         "Descriptive standard error, separate from the Wilson limits" if binary else "Reported standard error"),
    ])
    if terms:
        rows.extend([
            ("df", est["df"], "(a + b)² / (a²/(n treated − 1) + b²/(n control − 1))"),
            ("critical", terms["critical"], "97.5th percentile of Student’s t at these degrees of freedom"),
            ("margin", terms["margin"], "Critical value × standard error"),
            ("statistic", terms["statistic"], "Effect / standard error"),
        ])
    if binary:
        rows.append(("percentage_points", 100*est["effect"], "100 × absolute risk difference"))
    rows.extend([
        ("ci_low", est["ci_low"], "Effect − margin" if terms else low),
        ("ci_high", est["ci_high"], "Effect + margin" if terms else high),
        ("p_value", est["p_value"], est["test"] + (". Separate from the Newcombe interval." if binary else "")),
    ])
    target = report["protocol"]["minimum_effect"]
    if target is not None:
        rows.append(("minimum_effect", target, "Prespecified minimum increase, in original outcome units"))
    if "practical_effect" in report:
        rows.append(("practical_effect", report["practical_effect"],
                     "Clears if lower limit ≥ minimum, below if upper limit < minimum, otherwise uncertain"))
    change = report["evidence"].get("one_event_sensitivity")
    if change:
        rows.append(("one_event_sensitivity", change["practical_effect"],
                     f"Hypothetical change of {change['event_delta']:+d} event in {change['arm']}, same denominators"))
    return rows


def review(report):
    """Explain only the checks actually performed. A held report cannot gain a decision here."""
    if "error" in report:
        return _table([("stop", "No estimate", "Input validation failed. Reconcile the original inputs.")])
    ev = report["evidence"]
    rows = [("decision_use", report["decision_use"], report["summary"]),
            ("assignment_status", ev["assignment_status"], "Compare IDs and arms to the registered log")]
    if report["override"]:
        rows.append(("override", "Hold", "An analyst override was recorded. Keep the decision on hold."))
    if "sample_ratio" in ev:
        ratio = ev["sample_ratio"]
        for arm in ("treated", "control"):
            rows.append((arm, ev["contrast"][arm], f"Registered {arm} label"))
            rows.append(("n_"+arm, ratio["n_"+arm], f"Assigned to {ev['contrast'][arm]}"))
            rows.append(("missing_"+arm, ev["missing_by_arm"][arm], "Missing assigned outcomes, never imputed"))
        rows.extend([
            ("expected_share", ratio["expected_treated_share"], "Planned treated fraction"),
            ("observed_share", ratio["observed_treated_share"], "Treated count / total assigned"),
            ("allocation_p", ratio["p_value"],
             f"{ratio['test']} against planned split. Investigate below {ev['srm_alpha']}."),
        ])
    if "continuous_support" in ev:
        checks = ev["continuous_support"]
        rows.extend([
            ("unequal_allocation", checks["unequal_allocation"],
             "At least 2:1 observed or planned. Extra support checks apply."),
            ("pooled_mode_count", checks["pooled_mode_count"], "Number at the most frequent outcome"),
            ("expected_nonmodal", checks["expected_nonmodal_in_smaller_arm"],
             "Smaller arm size × share outside the pooled mode"),
            ("absolute_skewness", checks["absolute_pooled_skewness"], "Absolute standardized third central moment"),
            ("support", checks["status"],
             "With unequal allocation, hold if skewness ≥ 1 or a majority mode leaves < 20 expected departures."),
        ])
    for finding in report["findings"]:
        rows.append((finding["check"], finding["severity"], finding["evidence"] + " " + finding["recommendation"]))
    if "estimate" in report:
        rows.extend(_interval(report, report["estimate"]))
    else:
        rows.append(("stop", "No estimate", "Resolve the blocking checks before interpreting an effect."))
    return _table(rows)


def review_table(steps):
    """Keep the original decision and any hold beside the calculation, even in a compact view."""
    names = {
        "decision_use", "override", "stop", "arithmetic_matches", "treated", "control", "n_treated", "n_control",
        "method", "mean_treated", "mean_control", "treated_variance", "control_variance", "treated_term",
        "control_term", "treated_correction", "control_correction", "effect", "se", "df", "critical", "margin",
        "percentage_points", "ci_low", "ci_high", "one_event_sensitivity",
        "minimum_effect", "practical_effect",
    }
    return steps.loc[steps.index.isin(names), ["value"]].copy()


def handoff_checks(steps):
    """For a successfully reverified handoff only. The inputs are the copies taken at open."""
    matched = steps.value.get("arithmetic_matches")
    arithmetic = "Unavailable" if matched is None else "Matched" if matched else "Mismatch"
    rows = [
        ("plan", "Matched", "Registered design matches the protected plan digest"),
        ("report", "Matched", "Report contents match the review digest bound into the receipt"),
        ("receipt", "Matched", "Embedded receipt matches the independently retained digest"),
        ("ledger", "Matched", "Assigned IDs and original arms match the plan"),
        ("arithmetic", arithmetic, "Welch calculation from retained summaries when available"),
        ("source_outcomes", "Unchecked", "Opening a handoff never replays the original rows or proves follow-up"),
        ("decision_use", steps.value["decision_use"], "The original limits and any hold still apply"),
    ]
    if "stop" in steps.index:
        rows.append(("stop", steps.value["stop"], steps.loc["stop", "rule"]))
    return _table(rows)


def cost(gross, fee, net):
    rows = [("fixed_cost", fee, "Known incremental cost per assigned treated unit, deducted once")]
    for field in ("effect", "ci_low", "ci_high"):
        rows.extend([("gross_"+field, gross[field], "Original review in outcome units"),
                     ("net_"+field, net[field], f"{gross[field]:.9g} − {fee:.9g}")])
    return _table(rows + [("scope", "Separate", "The registered minimum and review are unchanged.")])


def _show(value):
    if value is None:
        return "Unknown"
    if isinstance(value, float):
        return f"{value:.9g}"
    return str(value)


def details(table, *, expanded=False):
    """Escape every field, including user-supplied labels. Preserve full precision in the DataFrame."""
    rows = "".join(
        f'<tr><th scope="row" style="text-align:left;padding:7px">{escape(str(key))}</th>'
        f'<td style="padding:7px;white-space:nowrap;font-variant-numeric:tabular-nums">{escape(_show(value))}</td>'
        f'<td style="padding:7px;min-width:12em;overflow-wrap:anywhere">{escape(rule)}</td></tr>'
        for key, value, rule in table.itertuples(name=None))
    return (f'<details {"open" if expanded else ""} style="margin-top:8px;padding:12px;background:white;'
            'border:1px solid #d5e0dc;border-radius:10px;color:#153541;font:14px/1.5 system-ui">'
            '<summary style="cursor:pointer;color:#086559;font-weight:650">How was this calculated?</summary>'
            '<div style="overflow:auto"><table style="width:100%;text-align:left;font-size:13px">'
            '<thead><tr><th>Step</th><th>Value</th><th>Rule</th></tr></thead>'
            f'<tbody>{rows}</tbody></table></div>'
            '<small>Display rounded. Use .explain() for the full values in pandas.</small></details>')
