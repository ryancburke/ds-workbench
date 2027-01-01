"""One readiness policy (ds_workbench.core.readiness), used by preflight, sessions and the
Workbench: a missing or failed check never counts as passed."""
import pandas as pd
import pytest

from ds_workbench.core.readiness import assess, mandatory_for
from skills import preflight, team_sessions
from skills.session import WorkflowSession, build_digest

DQ_CLEAN = {"overall_score": 92, "findings": [{"severity": "info", "column": "x", "description": "minor"}]}
DQ_WARN = {"overall_score": 80, "findings": [{"severity": "warning", "column": "email", "description": "6% nulls"}]}
DQ_CRIT = {"overall_score": 40, "findings": [{"severity": "critical", "column": "amount", "description": "40% null"}]}
LD_CLEAN = {"verdict": "clean", "findings": []}
LD_LEAK = {"verdict": "leakage_detected", "findings": [{"severity": "critical", "column": "score_v2",
                                                         "evidence": "AUC 1.0", "recommendation": "drop"}]}
FAILED = {"error": "claude-opus-5-5 declined the request (cyber): test"}


# ── The three cases that used to return "ready" from preflight ───────────────

def test_preflight_with_leakage_never_run_is_incomplete():
    r = preflight.check(DQ_CLEAN)
    assert r["verdict"] == "incomplete" and r["missing"] == ["leakage_detector"]


def test_preflight_with_a_failed_leakage_check_is_incomplete_and_shows_the_error():
    r = preflight.check(DQ_CLEAN, FAILED)
    assert r["verdict"] == "incomplete"
    assert r["failed"] == [{"skill": "leakage_detector", "error": FAILED["error"]}]
    assert not r["leakage_available"]


def test_preflight_with_a_failed_dq_check_is_incomplete():
    r = preflight.check(FAILED, LD_CLEAN)
    assert r["verdict"] == "incomplete" and r["failed"][0]["skill"] == "data_quality"
    assert not any("Data quality" in c for c in r["cleared"])     # never narrated as clean


@pytest.mark.parametrize("join,expected", [
    (None, "incomplete"),
    ({"error": "could not check keys"}, "incomplete"),
    ({"overall_verdict": "dangerous"}, "blocked"),
    ({"overall_verdict": "review_needed"}, "caution"),
    ({"overall_verdict": "safe"}, "ready_for_review"),
])
def test_session_preflight_includes_declared_checks(join, expected):
    session = WorkflowSession(persist=False, required_checks=["join_auditor"])
    session.register("data_quality", DQ_CLEAN)
    session.register("leakage_detector", LD_CLEAN)
    if join is not None:
        session.register("join_auditor", join)
    result, digest = preflight.check(session=session), session.digest()
    assert result["verdict"] == digest["overall_verdict"] == expected
    for key in ("missing", "failed"):
        assert result[key] == digest[key]
    for key in ("blockers", "cautions"):
        assert [x["source"] for x in result[key]] == [x["source"] for x in digest[key]]
    if expected == "ready_for_review":
        assert any("Join" in item for item in result["cleared"])


def test_session_preflight_keeps_training_checks_and_other_current_results():
    session = WorkflowSession(persist=False, required_checks=["join_auditor"])
    session.register("join_auditor", {"overall_verdict": "safe"})
    assert preflight.check(session=session)["missing"] == ["data_quality", "leakage_detector"]
    session.register("model_selector", FAILED)
    result = preflight.check(DQ_CLEAN, LD_CLEAN, session=session)
    assert result["verdict"] == "incomplete" and result["failed"][0]["skill"] == "model_selector"
    assert not session.has_run("data_quality") and not session.has_run("leakage_detector")


def test_session_preflight_refreshes_even_when_both_training_inputs_are_explicit():
    frame = pd.DataFrame({"id": [1, 2]})
    session = WorkflowSession(persist=False, required_checks=["join_auditor"])
    session.bind_frame(frame)
    session.register("join_auditor", {"overall_verdict": "safe"})
    frame.loc[0, "id"] = 2
    result = preflight.check(DQ_CLEAN, LD_CLEAN, session=session)
    assert result["verdict"] == "incomplete" and result["missing"] == ["join_auditor"]
    assert not session.has_run("join_auditor")


def test_session_preflight_uses_current_confirmations_unless_overridden():
    session = WorkflowSession(persist=False, datasets=["customers"], prediction_point="signup")
    session.register("data_quality", DQ_CLEAN)
    session.register("leakage_detector", dict(LD_LEAK, dataset="customers", prediction_point="signup"))
    session.confirm_available("score_v2", note="Recorded at signup")
    assert preflight.check(session=session)["verdict"] == "ready_for_review"
    assert preflight.check(session=session, confirmations=[])["verdict"] == "blocked"
    assert preflight.check(FAILED, session=session)["verdict"] == "incomplete"
    assert session.digest()["overall_verdict"] == "ready_for_review"


# ── Each rule ────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("results,expected", [
    ({"data_quality": DQ_CLEAN}, "incomplete"),                                   # mandatory missing
    ({"data_quality": DQ_CLEAN, "leakage_detector": FAILED}, "incomplete"),       # mandatory failed
    ({"data_quality": DQ_CLEAN, "leakage_detector": LD_CLEAN,
      "model_selector": FAILED}, "incomplete"),                                   # any check failed
    ({"data_quality": DQ_CRIT, "leakage_detector": LD_CLEAN}, "blocked"),         # critical findings
    ({"data_quality": DQ_CLEAN, "leakage_detector": LD_LEAK}, "blocked"),
    ({"data_quality": DQ_WARN, "leakage_detector": LD_CLEAN}, "caution"),         # warnings
    ({"data_quality": DQ_CLEAN, "leakage_detector": LD_CLEAN}, "ready_for_review"),
    ({}, "incomplete"),
])
def test_policy(results, expected):
    assert assess(results)["status"] == expected


def test_a_known_blocker_outranks_a_missing_check_but_both_are_reported():
    r = assess({"data_quality": DQ_CRIT})
    assert r["status"] == "blocked" and r["missing"] == ["leakage_detector"]


def test_skill_level_verdicts_count():
    assert assess({"data_quality": DQ_CLEAN, "leakage_detector": {"verdict": "suspicious", "findings": []}})["status"] == "caution"
    assert assess({"data_quality": DQ_CLEAN, "leakage_detector": LD_CLEAN,
                   "model_selector": {"data_readiness": "insufficient"}})["status"] == "blocked"


def test_causal_work_has_its_own_mandatory_checks():
    causal = {"verdict": "valid", "findings": []}
    assert mandatory_for({"causal_inference": causal}) == ("data_quality", "causal_inference")
    assert assess({"data_quality": DQ_CLEAN, "causal_inference": causal})["status"] == "ready_for_review"
    assert assess({"data_quality": DQ_CLEAN, "causal_inference": {"verdict": "not_identified", "findings": []}})["status"] == "blocked"


# ── Every consumer agrees ────────────────────────────────────────────────────

CASES = [
    {"data_quality": DQ_CLEAN},
    {"data_quality": DQ_CLEAN, "leakage_detector": FAILED},
    {"data_quality": FAILED, "leakage_detector": LD_CLEAN},
    {"data_quality": DQ_CRIT, "leakage_detector": LD_CLEAN},
    {"data_quality": DQ_WARN, "leakage_detector": LD_CLEAN},
    {"data_quality": DQ_CLEAN, "leakage_detector": LD_CLEAN},
]


@pytest.mark.parametrize("results", CASES)
def test_preflight_sessions_workbench_and_digest_agree(results):
    import app  # noqa: F401
    from workbench.session_panels import _readiness_strip, latest_results

    expected = assess(results)["status"]
    assert preflight.check(results.get("data_quality"), results.get("leakage_detector"))["verdict"] == expected
    assert team_sessions.summarize_session({"results": results, "runs": []})["verdict"] == expected
    assert build_digest(results)["overall_verdict"] == expected

    # Workbench: the same results as runs in the store (a failed run stored as status "error")
    store = {skill: [{"id": f"{skill}_1", "status": "error", "error": r["error"]} if r.get("error")
                     else {"id": f"{skill}_1", "status": "complete", "result": r}]
             for skill, r in results.items()}
    assert assess(latest_results(store))["status"] == expected
    label = {"blocked": "BLOCKED", "incomplete": "INCOMPLETE", "caution": "CAUTION",
             "ready_for_review": "READY FOR REVIEW"}[expected]
    assert label in str(_readiness_strip(store).to_plotly_json())


def test_digest_never_lists_a_failed_check_as_cleared():
    d = build_digest({"data_quality": FAILED, "leakage_detector": LD_CLEAN})
    assert not any(c["skill"] == "data_quality" for c in d["cleared"])
    assert d["failed"][0]["skill"] == "data_quality" and "Re-run" in d["next_step"]


def test_renderers_never_default_an_unknown_verdict_to_ready():
    from skills.result import SkillResult
    html = SkillResult({"blockers": [], "cautions": [], "cleared": []}, skill="preflight")._repr_html_()
    assert "READY" not in html and "INCOMPLETE" in html


# ── Fail closed: missing/unrecognised verdicts and unknown severities ────────

def test_leakage_result_with_no_verdict_is_failed_not_clean():
    r = assess({"data_quality": DQ_CLEAN, "leakage_detector": {"findings": []}})
    assert r["status"] == "incomplete"
    assert r["failed"] == [{"skill": "leakage_detector", "error": "unrecognised verdict: verdict=None"}]


def test_leakage_result_with_an_unknown_verdict_is_failed():
    r = assess({"data_quality": DQ_CLEAN, "leakage_detector": {"verdict": "looks_fine", "findings": []}})
    assert r["status"] == "incomplete"
    assert r["failed"][0]["error"] == "unrecognised verdict: verdict='looks_fine'"


def test_finding_with_unknown_severity_is_a_caution_not_ignored():
    dq = {"overall_score": 90, "findings": [{"severity": "high", "column": "amount", "description": "odd values"}]}
    r = assess({"data_quality": dq, "leakage_detector": LD_CLEAN})
    assert r["status"] == "caution"
    assert r["cautions"][0]["issue"] == "unrecognised severity 'high': odd values"
    no_severity = {"overall_score": 90, "findings": [{"column": "x", "description": "?"}]}
    assert assess({"data_quality": no_severity, "leakage_detector": LD_CLEAN})["status"] == "caution"


@pytest.mark.parametrize("skill,key", [
    ("leakage_detector", "verdict"), ("join_auditor", "overall_verdict"), ("model_selector", "data_readiness"),
    ("causal_inference", "verdict"), ("experiment_tracker", "verdict"),
])
def test_every_verdict_field_fails_closed(skill, key):
    from ds_workbench.core.readiness import VERDICT_RULES, check_state
    assert check_state(skill, {"findings": []})["state"] == "failed"
    assert check_state(skill, {key: "something_new", "findings": []})["state"] == "failed"
    clean_value = next(iter(VERDICT_RULES[skill][3]))
    assert check_state(skill, {key: clean_value, "findings": []})["state"] == "clean"


def test_benign_severities_stay_clean():
    from ds_workbench.core.readiness import check_state
    findings = [{"severity": s, "description": s} for s in ("info", "suggestion", "positive", "note")]
    assert check_state("data_quality", {"findings": findings})["state"] == "clean"


def test_a_malformed_verdict_still_surfaces_known_blockers():
    leak = {"verdict": None, "findings": [{"severity": "critical", "column": "score_v2", "evidence": "AUC 1.0"}]}
    r = assess({"data_quality": DQ_CLEAN, "leakage_detector": leak})
    assert r["status"] == "blocked" and r["failed"][0]["skill"] == "leakage_detector"
