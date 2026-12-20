"""Independent pandas and SciPy checks for a two-arm USD experiment.

Use audit to inspect a join, guard before aggregating, delivery to count coverage
and verify for a colleague's archived review. preview("roster"), preview("delivery")
and preview("review") return example outputs. No source rows are needed for verify.
"""
from math import sqrt

import pandas as pd
from scipy.stats import t

if __package__:
    from benchmarks.first_use import team_analysis as _archive
    from benchmarks.pandas_choice.team_pandas import audit, guard, delivery
else:
    import team_analysis as _archive
    from team_pandas import audit, guard, delivery

__all__ = ["audit", "guard", "delivery", "verify", "preview"]


def _interval(arms, fee):
    a, b = arms["treated"], arms["control"]
    x, y = a["variance"]/a["n"], b["variance"]/b["n"]
    se = sqrt(x+y)
    df = (x+y)**2/(x*x/(a["n"]-1)+y*y/(b["n"]-1))
    delta, critical = a["mean"]-b["mean"], float(t.ppf(.975, df))
    margin = critical * se
    return dict(variance_terms=dict(treated=x, control=y), se=se, df=df, critical=critical,
                margin=margin, gross=(delta, delta-margin, delta+margin),
                net=(delta-fee, delta-margin-fee, delta+margin-fee))


def verify(ledger, report, *, records, fee=0.):
    """Check trusted plan, ledger, protected report digest and Welch arithmetic.

    Use text IDs, a fixed per-treated fee and existing team files. Returns a dict.
    gross and net are (estimate, lower, upper) at 95%. arms contain means, counts
    and sample variances. variance_terms are s²/n. A constant fee shifts both
    endpoints. Never shift the original design minimum or certify source inputs.
    """
    if type(fee) not in (int, float) or not 0 <= fee < float("inf"):
        raise ValueError("Confirm a known fixed cost.")
    report = _archive.verify(ledger, report, records=records)
    return dict(arms=report["arms"], design=report["design"], **_interval(report["arms"], fee))


def preview(topic):
    """Inspect pandas outputs on six stores or a Welch interval on two synthetic arms."""
    if topic == "review":
        arms = {key: dict(n=60, variance=pd.Series(values*20).var(), mean=sum(values)/3)
                for key, values in (("treated", [7, 10, 13]), ("control", [4, 8, 9]))}
        data = _interval(arms, 0)
        effect, lower, upper = data["gross"]
        return pd.Series(dict(effect=effect, se=data["se"], ci_low=lower, ci_high=upper, minimum_effect=1.,
                              practical_effect="clears" if lower >= 1. else "check"))
    log = pd.DataFrame(dict(id=list("abcdef"), arm=["A", "B"] * 3))
    if topic == "roster":
        frame = log.iloc[[0, 0, 2, 3, 4, 5]].copy()
        frame.iloc[1, 1] = "B"
        return audit(frame, log, key="id", arm="arm")["by_arm"]
    if topic == "delivery":
        timed = log.assign(assigned_at=pd.to_datetime(["2026-04-01", "2026-04-03", "2026-04-04"] * 2, utc=True))
        return delivery(log, timed, key="id", arm="arm", days=7, delay=2, now="2026-04-10T12:00Z",
                        through="2026-04-09T12:00Z")["by_arm"]
    raise ValueError("Use roster, delivery or review.")
