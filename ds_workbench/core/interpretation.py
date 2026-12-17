"""What a fixed-horizon result permits, kept distinct from file integrity and session readiness."""


def analyst_override(value):
    """Record a departure, never an estimator parameter or permission to release a hold."""
    if value is None:
        return None
    if not isinstance(value, dict) or set(value) != {"action", "reason"}:
        raise ValueError("An override needs both action and reason, with no design changes.")
    for item in value.values():
        if not isinstance(item, str) or not item.strip() or len(item) > 500 or not item.isprintable():
            raise ValueError("Use 1 to 500 printable characters per override field. Omit sensitive data.")
    return {k: v.strip() for k, v in value.items()}


def explain(report, override):
    """Derive human and machine guidance once for the CLI, notebook and saved report."""
    ev = report["evidence"]
    limits = []
    if report["verdict"] == "not_identified":
        use = "withheld"
    elif report["verdict"] == "caution":
        use = "caution"
        limits.append("The interval and the exact test give different signals. Do not claim a direction.")
    elif override:
        use = "override_review"
    elif "protocol" not in report:
        use = "exploratory"
    else:
        use = "review_only"
    if ev["assignment_status"] == "unverified":
        limits.append("Assignments are unverified. This review is exploratory only.")
    elif ev["assignment_status"] == "reconciled":
        limits.append("Roster agreement cannot establish when the plan was set or whether assignment was random.")
    missing = ev.get("missing_by_arm")
    if missing and sum(missing.values()):
        limits.append(f"Missing outcomes · treated {missing['treated']:,}, control {missing['control']:,}. "
                      "Dropping rows changes the population. Counting blanks as zero requires evidence.")
    if "estimate" in report:
        if ev["minimum_effect"] is None:
            limits.append("No minimum improvement was specified. Statistical direction alone cannot establish value.")
        info = ev.get("continuous_support", {})
        if info and (info["absolute_pooled_skewness"] >= 1 or info["pooled_mode_count"] * 2 > ev["n"]):
            concentration = (f"One value occurs {info['pooled_mode_count']:,} times in {ev['n']:,} rows. "
                             if info["pooled_mode_count"] * 2 > ev["n"] else "")
            limits.append(concentration + f"Absolute pooled skewness is {info['absolute_pooled_skewness']:.3g}. "
                          "The Welch interval is approximate. Inspect extreme outcomes before acting.")
        change = ev.get("one_event_sensitivity")
        if change:
            direction = "fewer" if change["event_delta"] < 0 else "additional"
            outcome = {"clears": "clear the target", "below": "fall below the target",
                       "uncertain": "leave the target unresolved"}[change["practical_effect"]]
            limits.append(f"Sensitive to one event. With one {direction} event in the {change['arm']} arm, "
                          f"the interval would {outcome} ({100*change['ci_low']:+.5g} to "
                          f"{100*change['ci_high']:+.5g} percentage points). "
                          "This is hypothetical. Verify event capture.")
    limits.append("Check independence and a single planned analysis. Clustered observations, repeated looks "
                  "and multiple comparisons need a design-specific review.")
    if override:
        limits.insert(0, "Analyst override declared. Workbench did not run or validate the alternative. "
                      "The original verdict stands. Withhold decision support and ROI.")
    report.update(decision_use=use, limitations=limits, override=override)
