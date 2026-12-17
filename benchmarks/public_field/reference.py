"""Facilitator's independent calculations on the source columns, without Workbench."""
import argparse
from collections import Counter
import json
from math import hypot
from pathlib import Path
from statistics import mean

from scipy.stats import binomtest, ttest_ind

from .prepare import source


def contrast(rows, arm, outcome, treated, control, *, binary=False, threshold=None):
    a, b = ([float(r[outcome]) for r in rows if r[arm] == group] for group in (treated, control))
    effect = mean(a) - mean(b)
    result = dict(n_t=len(a), n_c=len(b), mean_t=mean(a), mean_c=mean(b), effect=effect)
    if binary:
        # Newcombe method 10 from SciPy's Wilson score limits for each arm.
        at, bt = (binomtest(int(sum(x)), len(x)).proportion_ci(method="wilson") for x in (a, b))
        low = effect - hypot(mean(a) - at.low, bt.high - mean(b))
        high = effect + hypot(at.high - mean(a), mean(b) - bt.low)
    else:
        low, high = ttest_ind(a, b, equal_var=False).confidence_interval()
    result.update(low=float(low), high=float(high))
    if threshold is not None:
        result["threshold"] = "clears" if low >= threshold else "below" if high < threshold else "uncertain"
    return result


def reference(raw):
    email = source(raw, "hillstrom")
    donations = source(raw, "rondeau")
    applications = source(raw, "resume")
    observed = [r for r in donations if r["donation"]]
    zeros = [dict(r, donation=r["donation"] or "0") for r in donations]
    rates = [[int(r["received_callback"]) for r in applications if r["race"] == code]
             for code in ("white", "black")]
    sizes = Counter(r["job_ad_id"] for r in applications)
    retail_args = ("segment", "conversion", "Mens E-Mail", "No E-Mail")
    sales = [r for r in email if r["segment"] == "Mens E-Mail" and r["conversion"] == "1"]
    # Extra diagnostic, after seeing how close the estimate is to the hurdle.
    revised = [dict(r, conversion="0") if r is sales[0] else r for r in email]
    return {
        "retail": contrast(email, *retail_args, binary=True, threshold=0.005),
        "retail_welch": contrast(email, *retail_args, threshold=0.005),
        "one_fewer_purchase": contrast(revised, *retail_args, binary=True, threshold=0.005),
        "appeals": {
            "all_assigned": None,  # See DEVIATION.md
            "missing_by_group": dict(Counter(r["treattype"] for r in donations if not r["donation"])),
            "observed": contrast(observed, "treattype", "donation", "1", "0", threshold=0.25),
            "if_zero": contrast(zeros, "treattype", "donation", "1", "0", threshold=0.25),
        },
        "callbacks": dict(n_t=len(rates[0]), n_c=len(rates[1]), mean_t=mean(rates[0]),
                          mean_c=mean(rates[1]), effect=mean(rates[0]) - mean(rates[1]),
                          ads=len(sizes), independent_rows=False),
        "spend": contrast(email, "segment", "spend", "Womens E-Mail", "No E-Mail"),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    print(json.dumps(reference(parser.parse_args().raw), allow_nan=False, indent=2))
