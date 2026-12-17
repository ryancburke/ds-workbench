"""Reproduce synthetic calibration checks locally, without importing any assistant."""
import json

import numpy as np
from scipy.stats import binom

from ds_workbench.core import causal_stats as stats


def continuous(trials=2000):
    # Unequal variances and arm sizes. The true difference in means is zero.
    rng = np.random.default_rng(20261217)
    arm = np.repeat([0, 1], [100, 50])
    reject = covered = 0
    for _ in range(trials):
        y = rng.normal(size=len(arm)) * (1 + 2 * arm)
        result = stats.diff_in_means(y, arm, outcome_type="continuous")
        reject += result["p_value"] < .05
        covered += result["ci_low"] <= 0 <= result["ci_high"]
    return dict(trials=trials, rejections=reject, coverage=covered / trials)


def regression(trials=500):
    arm = np.tile([0, 1], 500)
    counts = [0, 0]
    for seed in range(trials):
        rng = np.random.default_rng(seed)
        x = rng.normal(size=len(arm))
        y = x + rng.normal(size=len(arm))
        for i, scale in enumerate((1, 100_000_000)):
            result = stats.ols_effect(y, arm, x[:, None] * scale)
            counts[i] += result["p_value"] < .05
    return dict(trials=trials, rejections=counts[0], rescaled_rejections=counts[1])


def binary(n=50, risk=.01):
    # Integrate over all event-count pairs under the null. Do not equate exact
    # test size with coverage of the separate approximate interval.
    weight = binom.pmf(np.arange(n + 1), n, risk)
    arm = np.repeat([0, 1], n)
    reject = covered = 0.
    for i, p in enumerate(weight):
        for j, q in enumerate(weight):
            y = np.tile(np.arange(n), 2) < np.repeat([i, j], n)
            result = stats.diff_in_means(y, arm, outcome_type="binary")
            reject += p * q * (result["p_value"] < .05)
            covered += p * q * (result["ci_low"] <= 0 <= result["ci_high"])
    return dict(per_arm=n, risk=risk, count_pairs=len(weight) ** 2, rejection_probability=reject, coverage=covered)


if __name__ == "__main__":
    print(json.dumps({"continuous": continuous(), "regression": regression(), "binary": binary()}, indent=2))
