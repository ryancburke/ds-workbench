"""Frozen synthetic challenges. No imports from the product or its estimators.

The two input tables are generated separately from a deterministic randomisation.
Use scipy's unequal-variance t test for means, Wilson score limits from scipy,
and integer enumeration of the conditional null distribution for binary data.
"""
from math import comb, fsum, hypot, sqrt
from statistics import variance

import numpy as np
import pandas as pd
from scipy.stats import binomtest, ttest_1samp, ttest_ind

# Control size, treated size, distribution, scale on treated arm, additive change.
MEANS = {
    "normal_null": (100, 100, "normal", 1, 0),
    "normal_lift": (200, 200, "normal", 1, 1),
    "normal_loss": (250, 250, "normal", 1, -1),
    "unequal_variance": (100, 40, "normal", 4, 0),
    "unequal_sizes": (23, 117, "normal", 0.3, -0.5),
    "skew": (160, 160, "lognormal", 1, 0.2),
    "skew_loss": (200, 150, "lognormal", 1, -2),
    "small": (3, 5, "normal", 2, 0.3),
    "outliers": (83, 87, "standard_t", 1, 0),
    "flat_treatment": (80, 80, "normal", 0, 0.25),
}
# Control size and successes, treated size and successes.
RATES = {
    "no_events": (50, 0, 50, 0),
    "all_events": (50, 50, 50, 50),
    "rare": (120, 1, 180, 0),
    "rare_lift": (100, 0, 100, 8),
    "binary_null": (120, 30, 120, 30),
    "binary_lift": (80, 15, 80, 35),
    "binary_harm": (180, 45, 70, 5),
    "separation": (20, 0, 20, 20),
    "tiny": (2, 0, 3, 1),
    "discordance": (10, 0, 10, 4),
}
FAULTS = {
    "replacement": "assignment_mismatch",
    "swap_two": "assignment_mismatch",
    "invert": "assignment_mismatch",
    "lost": "assignment_mismatch",
    "extra": "assignment_mismatch",
    "changed_log_and_table": "assignment_log_changed",
    "missing_outcome": "missing_outcome",
    "imbalanced": "sample_ratio_mismatch",
}
CASES = [*MEANS, *RATES, *FAULTS]
ABSOLUTE_TOLERANCE = 1e-10


def experiment(name):
    """Produce the original log, the log at review, the outcome table and plan."""
    rng = np.random.default_rng(18071 + CASES.index(name))
    if name in RATES:
        n, i, m, j = RATES[name]
        a, b = np.arange(n) < i, np.arange(m) < j
    else:
        n, m, dist, scale, change = MEANS.get(name, (100, 100, "normal", 1, 1))
        if name == "imbalanced":
            n, m = 180, 20
        draw = getattr(rng, dist)
        kwargs = {"df": 3} if dist == "standard_t" else {}
        a, b = draw(size=n, **kwargs), draw(size=m, **kwargs) * scale + change
    ids = rng.permutation(n + m)
    arms = ["A"] * n + ["B"] * m
    log = pd.DataFrame({"uid": ids, "arm": arms}).sort_values("uid")
    table = pd.DataFrame({"uid": ids, "arm": arms, "metric": np.r_[a, b]})
    current = log.copy()
    if name == "replacement":
        table.loc[0, "uid"] = -1
    elif name == "swap_two":
        table.loc[[0, n], "arm"] = ["B", "A"]
    elif name in {"invert", "changed_log_and_table"}:
        table["arm"] = table.arm.map({"A": "B", "B": "A"})
        if name == "changed_log_and_table":
            current = table[["uid", "arm"]].copy()
    elif name == "lost":
        table = table.iloc[1:]
    elif name == "extra":
        table.loc[n + m] = [-1, "A", 0.]
    elif name == "missing_outcome":
        table.loc[n, "metric"] = np.nan
    plan = dict(experiment_id=name, assignment_snapshot="simulated-log-v1",
                outcome_window="first 30 days", unit="uid", treatment="arm", outcome="metric",
                treated_value="B", expected_treated_share=.5 if name == "imbalanced" else m / (n + m),
                expected_units=n + m, outcome_type="binary" if name in RATES else "continuous")
    return log, current, table, plan


def _fisher(n, i, m, j):
    # With margins fixed, every selection of i+j event positions is equiprobable.
    total = i + j
    weights = [comb(n, k) * comb(m, total - k)
               for k in range(max(0, total - m), min(total, n) + 1)]
    observed = comb(n, i) * comb(m, j)
    return sum(w for w in weights if w <= observed) / comb(n + m, total)


def answer(name, table):
    if name in FAULTS:
        return {"verdict": "not_identified", "blocker": FAULTS[name]}
    control, treated = (table.loc[table.arm == label, "metric"].astype(float).tolist() for label in "AB")
    n, m = len(control), len(treated)
    a, b = fsum(control) / n, fsum(treated) / m
    se = sqrt(variance(control) / n + variance(treated) / m)
    if name in MEANS:
        # With one arm exactly constant Welch reduces to a one-sample test.
        reference = (ttest_1samp(b - np.asarray(control), 0.) if name == "flat_treatment"
                     else ttest_ind(treated, control, equal_var=False))
        lower, upper = reference.confidence_interval()
        p = reference.pvalue
    else:
        _, i, _, j = RATES[name]
        ca = binomtest(i, n).proportion_ci(method="wilson")
        cb = binomtest(j, m).proportion_ci(method="wilson")
        lower = b - a - hypot(b - cb.low, ca.high - a)
        upper = b - a + hypot(cb.high - b, a - ca.low)
        p = _fisher(n, i, m, j)
    discordant = (lower > 0 or upper < 0) != (p < .05)
    return {"verdict": "caution" if discordant else "valid",
            "estimate": dict(effect=b - a, se=se, ci_low=lower, ci_high=upper, p_value=p)}
