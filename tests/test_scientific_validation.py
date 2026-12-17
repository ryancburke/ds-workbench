"""Cross-engine checks and regression cases from v0.3 validation."""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from benchmarks.validation_v03.cases import generate, fingerprint, SEEDS
from benchmarks.validation_v03.run_candidate import run
from benchmarks.validation_v03.score import score
from ds_workbench import (protocol_digest, register_experiment, review_registered_experiment,
                          WorkflowSession)
from ds_workbench.core import causal_stats
from ds_workbench.core.decision import decision_readiness
from ds_workbench.core.protocol import review_digest
from tests.test_release_guards import CLEAN, case

VALIDATION = Path(__file__).parents[1] / "benchmarks" / "validation_v03"


@pytest.mark.parametrize("batch", SEEDS)
def test_frozen_r_comparison(batch, tmp_path):
    from hashlib import sha256
    inputs, reports = tmp_path / "input", tmp_path / "reports"
    generate(inputs, SEEDS[batch])
    key = VALIDATION / (batch + ".csv")
    plan = (VALIDATION / "PLAN.md").read_text()
    assert fingerprint(inputs) in plan
    assert sha256(key.read_bytes()).hexdigest() in plan
    run(inputs, reports)
    result = score(key, reports)
    assert not result["failures"], result
    assert result["passed"] == 36


@pytest.mark.parametrize("origin", [-2**40, 2**40])
def test_welch_survives_large_common_translation(origin):
    y = np.arange(53) % 17 / 8
    t = np.arange(len(y)) % 3 == 0
    ref = causal_stats.diff_in_means(y, t, outcome_type="continuous")
    shifted = causal_stats.diff_in_means(origin + y, t, outcome_type="continuous")
    for field in ("effect", "se", "df", "ci_low", "ci_high", "p_value"):
        assert shifted[field] == pytest.approx(ref[field], abs=1e-13)


def review(y, nc, session=None, kind="continuous"):
    log = pd.DataFrame({"id": range(len(y)), "arm": np.repeat(["A", "B"], [nc, len(y)-nc])})
    plan = register_experiment(log, experiment_id="revenue", assignment_snapshot="v1",
                               outcome_window="one visit", unit="id", treatment="arm", outcome="metric",
                               outcome_type=kind, treated_value="B", expected_units=len(y),
                               minimum_effect=.01, expected_treated_share=(len(y) - nc)/len(y))
    pinned = protocol_digest(plan)
    if session is not None:
        session.confirm_spec(protocol_sha256=pinned)
    return review_registered_experiment(log.assign(metric=y), assignments=log, protocol=plan,
                                        protocol_sha256=pinned, snapshot="first", session=session)


def test_sparse_unequal_null_stops_before_estimation_and_decision(monkeypatch):
    y = np.zeros(450)
    y[:12] = np.arange(1, 13)
    # No rare observations in the smaller arm. The unrestricted test would reject.
    raw = causal_stats.diff_in_means(y, np.arange(450) >= 400, outcome_type="continuous")
    assert raw["ci_high"] < 0 and raw["p_value"] < .05

    def forbidden(*args, **kwargs):
        pytest.fail("Inference must be withheld before computing a misleading interval")

    monkeypatch.setattr(causal_stats, "diff_in_means", forbidden)
    session = WorkflowSession(persist=False)
    session.set_spec(case()["state"]["spec"])
    for yy, nc in [(y, 400), (y[::-1], 50), (100-y, 400)]:
        r = review(yy, nc, session)
        assert r["verdict"] == "not_identified" and "estimate" not in r and "practical_effect" not in r
        assert r["evidence"]["continuous_support"]["status"] == "withhold"
        assert "Effect withheld" in r._repr_html_()
        session.register("data_quality", CLEAN)
        d = session.decide(case()["inputs"])
        assert d["status"] == "insufficient_evidence" and d["roi"] is None


def test_sparse_binary_data_still_use_the_exact_test():
    y = np.zeros(450)
    y[:12] = 1
    r = review(y, 400, kind="binary")
    assert "Fisher" in r["estimate"]["test"]


def test_previous_continuous_reviews_cannot_bypass_new_safeguard():
    session = WorkflowSession(persist=False)
    session.set_spec(case()["state"]["spec"])
    review(np.arange(100) % 9, 50, session)
    session.register("data_quality", CLEAN)
    state = session._state()
    assert decision_readiness(state)["status"].startswith("supported")
    r = state["results"]["causal_inference"]
    del r["evidence"]["continuous_support"]
    r["review_sha256"] = review_digest(r)
    assert decision_readiness(state)["status"] == "insufficient_evidence"


def test_skewed_unequal_continuous_reviews_stop_even_without_ties():
    y = np.random.default_rng(4135).lognormal(0, 2, 450)
    for values, nc in [(y, 400), (-y, 50)]:
        result = review(values, nc)
        assert result["findings"][0]["check"] == "skew_unequal_allocation"
        assert result["verdict"] == "not_identified" and "estimate" not in result
        assert result["evidence"]["continuous_support"]["pooled_mode_count"] == 1
        assert "skewness" in result._repr_html_()


def test_matched_counts_and_regular_data_are_not_automatically_rejected():
    assert review(np.arange(450) % 7, 400)["verdict"] == "valid"
