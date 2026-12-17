"""Counterexamples where a superficially valid report can mislead a reviewer."""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from ds_workbench import (WorkflowSession, protocol_digest, register_experiment, review_experiment,
                          review_registered_experiment)
from ds_workbench.core.protocol import review_digest
from ds_workbench.cli import main
from ds_workbench.core.decision import decision_readiness, roi
from ds_workbench.core.leakage import leakage_profile
from ds_workbench.core.readiness import assess
from skills import data_quality, leakage_detector
from tests.conftest import text_reply, tool_reply

PARAMS = dict(unit="id", treatment="arm", outcome="conversion", treated_value="B",
              expected_treated_share=.5, expected_units=200, outcome_type="binary")
CLEAN = {"findings": [], "overall_score": 100}


def roster():
    return pd.DataFrame({"id": [f"{i:04d}" for i in range(200)], "arm": ["A", "B"] * 100,
                         "conversion": np.tile([0, 1, 0, 1, 0, 1, 1, 0], 25)})


def registered(frame, session):
    log = roster()[["id", "arm"]]
    plan = register_experiment(log, experiment_id="checkout", assignment_snapshot="log-v1",
                               outcome_window="one visit", **PARAMS)
    digest = protocol_digest(plan)
    session.confirm_spec(protocol_sha256=digest)
    return review_registered_experiment(frame, assignments=log, protocol=plan, protocol_sha256=digest,
                                        snapshot="conversions-v1", session=session)


def case():
    path = Path(__file__).parents[1] / "benchmarks/answer_keys/decision/decision_synthesis_ab_clean_roi.json"
    return json.loads(path.read_text())["input"]


def test_exact_replay_cli_and_input_contract(tmp_path, capsys):
    frame = roster()
    csv, report, html = [tmp_path / name for name in ("test.csv", "test.json", "test.html")]
    frame.to_csv(csv, index=False)
    args = [str(csv), "--json", str(report), "--html", str(html), "--snapshot", "<script>unsafe</script>"]
    for k, v in PARAMS.items():
        args.extend(["--" + k.replace("_", "-"), str(v)])
    assert main(args) == 0
    assert "B minus A" in html.read_text() and "<script>" not in html.read_text()
    assert "Newcombe-Wilson" in html.read_text() and "Fisher exact" in html.read_text()
    assert json.loads(report.read_text())["estimate"]["effect"] == .5
    with pytest.raises(SystemExit, match="2"):
        main(args)
    check = [str(csv), "--check", str(report)]
    assert main(check) == 0
    frame.loc[0, "conversion"] = 1
    frame.to_csv(csv, index=False)
    assert main(check) == 3
    assert "differs" in capsys.readouterr().err
    frame.loc[1, "conversion"] = 3
    frame.to_csv(csv, index=False)
    with pytest.raises(SystemExit, match="2"):
        main([str(csv), *args[5:]])
    frame = roster().iloc[2:]
    frame.to_csv(csv, index=False)
    assert main([str(csv), *args[5:]]) == 1
    assert "roster_size" in capsys.readouterr().out


def test_explicit_type_and_binary_disagreement():
    f = roster()
    assert "error" in review_experiment(f.assign(conversion=0), **dict(PARAMS, outcome_type="continuous"))
    assert review_experiment(f.assign(conversion=0), **PARAMS)["estimate"]["p_value"] == 1
    assert "error" in review_experiment(f.assign(conversion=2), **PARAMS)
    r = review_experiment(f.iloc[:20].assign(conversion=[0, 1] * 4 + [0, 0] * 6),
                          **dict(PARAMS, expected_units=20, minimum_effect=.01))
    assert r["estimate"]["p_value"] > .05 and r["estimate"]["ci_low"] > 0
    assert r["verdict"] == "caution" and "practical_effect" not in r


def test_live_session_is_bound_to_the_table_and_supersedes_failures(fake_api):
    s = WorkflowSession(persist=False)
    s.set_spec(case()["state"]["spec"])
    frame = roster()
    r = registered(frame, s)
    s.register("data_quality", CLEAN)
    r["estimate"]["effect"] = 700  # modifying a returned dict cannot mutate recorded evidence
    assert s.decide({"cost": 30, "value_per_outcome_unit": 2})["roi"]["units"] == 100
    assert s.decision["estimate"]["effect"] == .5 and not fake_api.calls
    before = s.revision
    frame.loc[0, "conversion"] = 1
    assert s.decide()["status"] == "insufficient_evidence" and s.revision > before
    assert not s.has_run("causal_inference") and not s.has_run("data_quality")
    registered(frame, s)
    s.register("data_quality", CLEAN)
    assert s.decide(case()["inputs"])["status"] == "supported"
    fake_api.responder = lambda kw: tool_reply(kw["model"], "report_data_quality", {}) if kw.get("tools") else text_reply(kw["model"])
    assert "error" in data_quality.assess(frame, session=s)
    assert s.decision is None and s.digest()["failed"][0]["skill"] == "data_quality"
    assert s.decide(case()["inputs"])["roi"] is None
    s.set_spec(case()["state"]["spec"])
    assert s.analysis_table is None and s.decision is None and not s.has_run("causal_inference")


def test_declared_checks_and_selection_are_independent_of_plan_views():
    s = WorkflowSession(persist=False, required_checks=["join_auditor"])
    s.set_spec(case()["state"]["spec"])
    current = list(s.required_checks)
    s.plan()
    assert current == s.required_checks == ["join_auditor", "data_quality", "causal_inference"]
    s.set_scout({"candidates": []})
    s.select_tables(["sandbox.a"])
    assert "data_verification" in s.required_checks
    s.register("data_verification", {"verdict": "verified", "findings": []})
    s.bind_frame(roster())
    s.register("data_quality", {"findings": [{"severity": "critical"}]})
    assert s.next()["kind"] == "fix" and s.next()["step"] == "dq"
    s.select_tables(["sandbox.b"])
    assert not s.has_run("data_verification") and s.analysis_table is None
    s.method_override = "did"
    assert "treated_group" in s.plan()["contract"].values()


@pytest.mark.parametrize("kind", ["optimization", "descriptive", "diagnostic", "predictive"])
def test_scoped_conclusions_do_not_follow_from_completed_checks(kind):
    inp = case()
    inp["state"]["spec"]["questions"][0]["type"] = kind
    inp["state"]["results"]["leakage_detector"] = {"verdict": "clean", "findings": []}
    d = decision_readiness(**inp)
    assert d["status"] == "insufficient_evidence" and d["roi"] is None


@pytest.mark.parametrize("invalid", [{"se": -1}, {"ci_low": .2}, {"effect": np.nan},
                                     {"p_value": None}, {"p_value": .9}, {"method": "speculative"}])
def test_bad_intervals_and_contradictions_are_never_decision_evidence(invalid):
    inp = case()
    review = inp["state"]["results"]["causal_inference"]
    review["estimate"].update(invalid)
    if np.isfinite(review.get("estimate", {}).get("effect", 0)):
        review["review_sha256"] = review_digest(review)
    d = decision_readiness(**inp)
    assert d["status"] == "insufficient_evidence" and d["estimate"] is None and d["roi"] is None
    json.dumps(d, allow_nan=False)


def test_return_preserves_interval_order_and_precision():
    est = dict(effect=1., ci_low=.999999, ci_high=1.1)
    args = dict(units=1, cost=1, roi_threshold=0)
    assert roi(est, args)["clears_threshold"] == "uncertain"
    neg = roi(est, dict(args, value_per_outcome_unit=-10))
    assert neg["roi_low"] < neg["roi"] < neg["roi_high"]
    for bad in (dict(cost=-1), dict(cost=np.nan), dict(units=0), dict(units=2.2)):
        assert roi(est, dict(args, **bad)) is None


def test_large_sample_bool_string_and_cross_fitted_categories():
    rng = np.random.default_rng(42)
    frame = pd.DataFrame({"id": range(55123), "y": ["yes"] * 123 + ["no"] * 55000})
    sampled, _ = leakage_detector._maybe_sample(frame, "y")
    pd.testing.assert_frame_equal(sampled, leakage_detector._maybe_sample(frame, "y")[0])
    assert len(sampled) == 50000 and sampled.id.is_unique and sampled.y.nunique() == 2
    sampled["leak"] = sampled.y.eq("yes").astype("boolean")
    assert leakage_profile(sampled, "y")["features"]["leak"]["single_feature_auc"] == 1.
    labels = rng.integers(0, 2, size=3000)
    null = pd.DataFrame({"cat": rng.integers(0, 50, size=3000).astype(str), "y": labels})
    feature = leakage_profile(null, "y")["features"]["cat"]
    assert .4 < feature["single_feature_auc"] < .6 and "out-of-sample" in feature["auc_method"]


def test_prompts_exclude_individual_labels_and_empty_columns_block(fake_api):
    from skills import eda, feature_engineering
    frame = roster()
    frame["email"] = [f"private{i}@example.invalid" for i in range(len(frame))]
    fake_api.responder = lambda kw: (tool_reply(kw["model"], kw["tools"][0]["name"], {"findings": [], "summary": "ok"})
                                    if kw.get("tools") else text_reply(kw["model"]))
    dq = data_quality.assess(frame.assign(empty=np.nan))
    assert assess({"data_quality": dq})["status"] == "blocked"
    for fn, args in [(leakage_detector.check, ("conversion",)), (eda.analyze, ()),
                     (feature_engineering.suggest, ("conversion",))]:
        n = len(fake_api.calls)
        fn(frame, *args)
        assert len(fake_api.calls) > n
    assert "@example.invalid" not in json.dumps(fake_api.calls, default=str)
    assert assess({"data_quality": {}, "leakage_detector": {"verdict": "clean"}})["status"] == "incomplete"


def test_simulation_or_a_different_dataset_cannot_replace_failed_evidence():
    from components.dq_gate import find_dq_run
    from skills import notebook_generator
    from workbench.callbacks.session_sync import store_to_session
    from workbench.session_panels import latest_results
    store = {"session": {"active": True, "id": "test", "datasets": ["a", "b"]},
             "data_quality": [{"status": "complete", "label": "a", "result": CLEAN},
                              {"status": "error", "label": "a", "error": "failed"},
                              {"status": "complete", "label": "b", "result": CLEAN},
                              {"status": "complete", "label": "[Agent] a", "result": CLEAN}],
             "leakage_detector": [{"status": "complete", "label": "b → y", "result": {"verdict": "clean"}},
                                  {"status": "complete", "label": "b → y", "result": {"error": "failed"}}]}
    assert find_dq_run("a", store) is None
    assert assess(latest_results(store))["status"] == "incomplete"
    persisted = store_to_session(store)
    assert persisted["results"] == latest_results(store) and len(persisted["runs"]) == 5
    exported = notebook_generator.generate(store)["notebook_json"]
    assert "Incomplete check" in exported and "Clean (risk" not in exported and "[Agent]" not in exported


def test_error_payloads_fail_every_benchmark():
    from benchmarks.runner import _get_benchmarks
    from benchmarks.scoring import score
    for bm in _get_benchmarks():
        result = score({"error": "declined"}, bm["dataset"], bm["benchmark"])
        assert not result.passed and result.overall == 0


def test_dashboard_failure_charts_and_matching_context(monkeypatch):
    from components.dq_gate import dq_gate_banner
    from workbench.callbacks.dq import wb_run_dq
    from workbench.callbacks.ld import wb_run_ld, wb_render_ld
    from workbench.renderers.eda import _eda_build_chart
    from workbench.session_panels import latest_results
    monkeypatch.setattr(data_quality, "assess", lambda *a, **k: {"error": "quality unavailable"})
    monkeypatch.setattr(leakage_detector, "check", lambda *a, **k: {"error": "scan unavailable"})
    store = wb_run_dq(1, "ecommerce", {})
    store = wb_run_ld(1, "ecommerce", "converted", store)
    assert store["data_quality"][0]["status"] == store["leakage_detector"][0]["status"] == "error"
    assert "Data quality OK" not in str(dq_gate_banner("ecommerce", store, "test"))
    assert "No leakage detected" not in str(wb_render_ld(store))
    assert assess(latest_results(store))["status"] == "incomplete"
    frame = pd.DataFrame({"region": ["A", "A", "A", "B"], "revenue": [1, 1, 1, 100]})
    graph = _eda_build_chart(dict(chart_type="bar", x_column="region", y_column="revenue"), frame)
    assert list(graph.figure.data[0].y) == [1, 100]


def test_benchmark_pass_requires_the_scientific_answer():
    from benchmarks.scoring import score
    from benchmarks.report import _score_bar
    for bad in (dict(effect=500, se=.1), dict(effect=0, se=np.inf), dict(effect=1.5, se=0)):
        r = score(dict(estimate=bad, verdict="valid", findings=[]), "ab_test_clean", "causal_inference")
        assert not r.passed and "FAIL" in _score_bar(r.overall, passed=r.passed)
    invented = {"column": "invented", "issue_type": "null_rate", "severity": "critical"}
    assert not score(dict(overall_score=99, findings=[invented]), "sales_clean", "data_quality").passed


def test_local_dataset_typo_cannot_return_an_unrelated_table():
    import databricks_client as dc
    with pytest.raises(ValueError, match="Unknown sample"):
        dc.get_table_sample("does_not_exist")
    assert len(dc.get_table_sample("sales_clean", 2)) == 2


def test_design_edits_invalidate_the_visible_conclusion():
    s = WorkflowSession(persist=False)
    s.set_spec(case()["state"]["spec"])
    registered(roster(), s)
    s.register("data_quality", CLEAN)
    assert s.decide(case()["inputs"])["status"] == "supported"
    s.spec["questions"][0]["outcome_concept"] = "unmeasured outcome"
    assert s.decision is None
    assert s.decide(case()["inputs"])["status"] == "insufficient_evidence"


def test_y_copy_cannot_pass_on_a_clean_model_reply(fake_api):
    fake_api.responder = lambda kw: (
        tool_reply(kw["model"], "report_leakage", dict(verdict="clean", risk_level="none", summary="ok", findings=[]))
        if kw.get("tools") else text_reply(kw["model"]))
    frame = roster()
    frame["proxy"] = frame.conversion.astype(bool)
    report = leakage_detector.check(frame, "conversion")
    assert report["verdict"] == "suspicious"
    assert any(f["column"] == "proxy" for f in report["findings"])


def test_cli_rejects_misaligned_csv_fields(tmp_path):
    csv = tmp_path / "broken.csv"
    csv.write_text("id,arm,conversion\n1,A,0\n2,B,1,1\n")
    args = [str(csv)]
    for k, v in PARAMS.items():
        args.extend(["--" + k.replace("_", "-"), str(v)])
    with pytest.raises(SystemExit, match="2"):
        main(args)
