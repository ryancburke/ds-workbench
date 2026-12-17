"""Post-screening, predeclared challenge. Report availability and raw Welch separately."""
import argparse
from collections import Counter
import json

import numpy as np

from calibration import experiment
from ds_workbench.core.causal_stats import diff_in_means

# All pairs have equal population means. The last three exercise neighbouring regimes.
SCENARIOS = [
    ("normal", 100, 100), ("unequal", 100, 50), ("skew", 200, 200),
    ("sparse_balanced", 100, 100), ("sparse_unequal", 400, 50),
    ("sparse_reversed", 50, 400), ("sparse_two_to_one", 100, 50),
    ("skew_unequal", 400, 50), ("normal_unequal", 400, 50), ("sparse_close", 99, 50),
]


def challenge(name, nc, nt, seed, trials=4000):
    draw = np.random.default_rng(seed)
    t = np.repeat([0, 1], [nc, nt])
    review = experiment(nc, nt, "continuous")
    counts = Counter()
    for _ in range(trials):
        if name.startswith("sparse"):
            y = draw.binomial(1, .03, nc + nt) * draw.lognormal(0, .6, nc + nt)
        elif name.startswith("skew"):
            y = draw.lognormal(0, 2, nc + nt)
        else:
            y = draw.normal(size=nc + nt)
            if name == "unequal":
                y[nc:] *= 3
        r = review(y)
        if "error" in r and "non-zero within-arm variation" not in r["error"]:
            raise ValueError(r["error"])
        if r.get("verdict") == "valid":
            raw = r["estimate"]
            counts["reported"] += 1
            counts["claims"] += raw["p_value"] < .05 and not raw["ci_low"] <= 0 <= raw["ci_high"]
            counts["covered"] += raw["ci_low"] <= 0 <= raw["ci_high"]
        else:
            if "estimate" in r:
                raise ValueError("Unexpected estimate on a withheld review")
            counts["withheld"] += 1
            # The counterfactual is only for this simulation, never shown to an analyst.
            try:
                raw = diff_in_means(y, t, outcome_type="continuous")
            except ValueError as exc:
                if "non-zero within-arm variation" not in str(exc):
                    raise
                continue
        counts["raw_intervals"] += 1
        counts["raw_reject"] += raw["p_value"] < .05
        counts["raw_covered"] += raw["ci_low"] <= 0 <= raw["ci_high"]

    def rate(k, n):
        return counts[k] / counts[n] if counts[n] else None
    return dict(design=name, seed=seed, trials=trials, reported=counts["reported"], withheld=counts["withheld"],
                directional=counts["claims"], directional_per_review=counts["claims"]/trials,
                directional_given_interval=rate("claims", "reported"), coverage_given_interval=rate("covered", "reported"),
                raw_intervals=counts["raw_intervals"], raw_reject_per_review=counts["raw_reject"]/trials,
                raw_coverage_given_interval=rate("raw_covered", "raw_intervals"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("first_seed", type=int)
    args = parser.parse_args()
    for i, scenario in enumerate(SCENARIOS):
        print(json.dumps(challenge(*scenario, args.first_seed + i), allow_nan=False, sort_keys=True), flush=True)
