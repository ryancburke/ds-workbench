"""Independently specified data-generating processes, exercised via the public review API."""
import json
from math import comb

import numpy as np
import pandas as pd

from ds_workbench import protocol_digest, register_experiment, review_registered_experiment


def experiment(n_control, n_treated, kind):
    n = n_control + n_treated
    log = pd.DataFrame({"unit": range(n), "arm": np.repeat(["C", "T"], [n_control, n_treated])})
    plan = register_experiment(log, experiment_id="calibration", assignment_snapshot="simulation",
                               unit="unit", treatment="arm", treated_value="T", outcome="y",
                               expected_units=n, expected_treated_share=n_treated/n,
                               outcome_type=kind, outcome_window="one period")
    pin = protocol_digest(plan)

    def simulate(y):
        return review_registered_experiment(log.assign(y=y), protocol=plan, assignments=log,
                                            protocol_sha256=pin, snapshot="simulation")
    return simulate


def metrics(report, truth):
    if "error" in report:
        if "non-zero within-arm variation" not in report["error"]:
            raise ValueError(report["error"])
        return dict(no_interval=True, misses=False, reject=False, directional=False, caution=False)
    if report["verdict"] not in ("valid", "caution"):
        raise ValueError(report["verdict"])
    est = report["estimate"]
    reject = est["p_value"] < .05
    excludes = est["ci_low"] > 0 or est["ci_high"] < 0
    return dict(no_interval=False, misses=not est["ci_low"] <= truth <= est["ci_high"], reject=reject,
                directional=reject and excludes and report["verdict"] == "valid",
                caution=report["verdict"] == "caution")


def aggregate(weighted):
    sums = {}
    mass = 0.
    for weight, row in weighted:
        mass += weight
        for k, v in row.items():
            sums[k] = sums.get(k, 0.) + float(v) * weight
    out = {k: v / mass for k, v in sums.items()}
    out["coverage_given_interval"] = 1 - sums["misses"] / (mass - sums["no_interval"])
    return out


def continuous(trials=4000):
    for i, (name, nc, nt) in enumerate([("normal", 100, 100), ("unequal", 100, 50),
                                       ("skew", 200, 200), ("sparse_balanced", 100, 100),
                                       ("sparse_unequal", 400, 50)]):
        draw = np.random.default_rng(81471 + i)
        review = experiment(nc, nt, "continuous")

        def trial():
            if name.startswith("sparse"):
                y = draw.binomial(1, .03, nc + nt) * draw.lognormal(0, .6, nc + nt)
            elif name == "skew":
                y = draw.lognormal(0, 2, nc + nt)
            else:
                y = draw.normal(size=nc + nt)
                if name == "unequal":
                    y[nc:] *= 3
            return metrics(review(y), 0)

        yield name, {"trials": trials, **aggregate((1., trial()) for _ in range(trials))}


def binary(n=25):
    review = experiment(n, n, "binary")
    reports = {(i, j): review(np.r_[np.arange(n) < i, np.arange(n) < j].astype(int))
               for i in range(n + 1) for j in range(n + 1)}

    def binom(k, p):
        return comb(n, k) * p**k * (1-p)**(n-k)

    for pc, pt in ((.01, .01), (.1, .1), (.5, .5), (.1, .3), (.8, .2)):
        values = aggregate((binom(i, pc)*binom(j, pt), metrics(r, pt-pc))
                           for (i, j), r in reports.items())
        yield f"binary_{pc}_{pt}", dict(per_arm=n, **values)


if __name__ == "__main__":
    for key, values in (*continuous(), *binary()):
        print(json.dumps({"design": key, **values}, allow_nan=False, sort_keys=True), flush=True)
