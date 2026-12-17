"""Regression cases built independently of model replies and benchmark scores."""
import json
from math import comb

import numpy as np
import pandas as pd
import pytest
from scipy import stats

from ds_workbench import review_experiment
from ds_workbench.core import causal_stats as cs
from skills.causal_inference import compute_did_evidence, compute_evidence, _final_estimate


def test_null_inference_invariant_to_units_and_matches_independent_qr():
    rejected = 0
    for seed in range(500):
        rng = np.random.default_rng(seed)
        t = np.tile([0, 1], 500)
        x = rng.normal(size=1000)
        y = x + rng.normal(size=1000)
        a = cs.ols_effect(y, t, x[:, None])
        b = cs.ols_effect(y, t, x[:, None] * 1e8)
        q, _ = np.linalg.qr(np.column_stack([np.ones(len(t)), x]))
        tr, yr = t - q @ (q.T @ t), y - q @ (q.T @ y)
        effect = tr @ yr / (tr @ tr)
        se = np.sqrt(np.sum((tr * (yr - effect * tr)) ** 2) * len(t) / (len(t) - 3)) / (tr @ tr)
        assert [a["se"], b["se"]] == pytest.approx([se, se], abs=1e-12)
        assert a["p_value"] == pytest.approx(b["p_value"], abs=1e-12)
        rejected += a["p_value"] < .05
    assert 10 <= rejected <= 42


def test_binary_zero_and_rare_outcomes():
    t = np.repeat([0, 1], 50)
    est = cs.diff_in_means(np.zeros(100), t)
    assert est["p_value"] == 1 and est["ci_low"] < 0 < est["ci_high"]
    # Exact null mass for independent Binomial(50, .01) arms. Counts above 8
    # are bounded by their full probability mass, even if every test rejects.
    mass = [comb(50, k) * .01**k * .99**(50-k) for k in range(9)]
    size = 1 - sum(mass)**2
    for i, p in enumerate(mass):
        for j, q in enumerate(mass):
            y = np.tile(np.arange(50), 2) < np.repeat([i, j], 50)
            if cs.diff_in_means(y, t)["p_value"] < .05:
                size += p * q
    assert size <= .05


def test_rank_and_support():
    t = np.tile([0, 1], 50)
    with pytest.raises(ValueError, match="rank"):
        cs.ols_effect(np.arange(100), t, t[:, None])
    with pytest.raises(ValueError, match="two independent"):
        cs.diff_in_means(np.array([1., 2., 3.]), np.array([0, 0, 1]))
    assert np.isinf(cs.smd(t, t))
    df = pd.DataFrame({"u": np.repeat(np.arange(200), 2), "p": np.tile([0, 1], 200)})
    df["g"] = df.u >= 100
    df["y"] = 10 + df.g * 10 + df.p + np.random.default_rng(42).normal(size=len(df))
    assert "unavailable" in compute_did_evidence(df, "y", "g", "p", 1, "u")["pre_trend_test"]
    with pytest.raises(ValueError, match="both periods"):
        compute_did_evidence(df[~df.g | (df.p == 1)], "y", "g", "p", 1, "u")


def test_no_fallback_or_prefix_matching():
    rng = np.random.default_rng(4)
    z = rng.normal(size=2000)
    df = pd.DataFrame({"t": z + rng.normal(size=len(z)) > 0, "y": 3*z + rng.normal(size=len(z)),
                       "visits_pre": z, "visits": rng.normal(size=len(z))})
    ev = compute_evidence(df, "t", "y", randomized=False)
    assert abs(_final_estimate(ev, "regression_adjustment", ["visits"])["effect"]) < .1
    with pytest.raises(ValueError, match="unavailable"):
        _final_estimate(ev, "cuped", [])


def test_offline_review_direction_attrition_and_allocation(fake_api):
    df = pd.DataFrame({"unit": range(200), "arm": ["offer", "standard"]*100,
                       "y": np.random.default_rng(42).normal(size=200) + np.tile([2., 0.], 100)})
    args = dict(unit="unit", treatment="arm", outcome="y", treated_value="offer", expected_treated_share=.5, outcome_type="continuous")
    r = review_experiment(df, minimum_effect=.2, **args)
    assert r["verdict"] == "valid" and r["practical_effect"] == "clears"
    reference = stats.ttest_ind(df.y[::2], df.y[1::2], equal_var=False)
    assert r["estimate"]["p_value"] == pytest.approx(reference.pvalue)
    assert r["estimate"]["ci_low"] == pytest.approx(reference.confidence_interval().low)
    assert "offer" in r._repr_html_() and "standard" in r._repr_html_()
    assert "unit" in json.dumps(r, allow_nan=False)
    assert "error" in review_experiment(pd.concat([df, df]), **args)
    df.loc[[0, 1], "y"] = np.nan
    r = review_experiment(df, **args)
    assert r["evidence"]["missing_by_arm"] == {"treated": 1, "control": 1}
    assert r["verdict"] == "not_identified" and "estimate" not in r
    r = review_experiment(df.dropna(), **{**args, "expected_treated_share": .9})
    assert r["verdict"] == "not_identified" and "estimate" not in r
    assert not fake_api.calls


def test_published_notebook_runs_without_a_provider(fake_api, tmp_path):
    from pathlib import Path
    example = Path(__file__).parents[1] / "examples/experiment_review.ipynb"
    env = {}
    for cell in json.loads(example.read_text())["cells"]:
        if cell["cell_type"] == "code":
            exec(compile("".join(cell["source"]), str(example), "exec"), env)
    assert env["review"]["practical_effect"] == "uncertain" and env["review"]["estimate"]["ci_low"] > 0
    assert env["blocked"]["verdict"] == "not_identified" and not fake_api.calls
    # The notebook and CLI must reproduce the same full report for this example.
    from ds_workbench.cli import main
    for name in ("log", "frame"):
        env[name].to_csv(tmp_path / f"{name}.csv", index=False)
    (tmp_path / "saved.json").write_text(json.dumps(env["review"], allow_nan=False))
    (tmp_path / "receipt.json").write_text(json.dumps(env["receipt"], allow_nan=False))
    assert main([str(tmp_path / "frame.csv"), "--assignments", str(tmp_path / "log.csv"),
                 "--protocol-sha256", env["pinned"], "--report", str(tmp_path / "saved.json"),
                 "--compare-receipt", str(tmp_path / "receipt.json"), "--receipt-sha256", env["receipt_pin"]]) == 0
    assert main([str(tmp_path / "frame.csv"), "--assignments", str(tmp_path / "log.csv"),
                 "--protocol-sha256", env["pinned"], "--check", str(tmp_path / "saved.json")]) == 0
