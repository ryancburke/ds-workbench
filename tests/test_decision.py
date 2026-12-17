"""Decision synthesis: the status, conclusion and ROI are code; the narrative must cite evidence
and can't change them."""
import json
import pathlib
from skills.decision_synthesis import synthesize

import pytest

from ds_workbench.core.decision import decision_readiness, roi, validate_narrative

ROOT = pathlib.Path(__file__).parent.parent
KEYS = sorted((ROOT / "benchmarks" / "answer_keys" / "decision").glob("*.json"))


def _case(name):
    return json.loads((ROOT / f"benchmarks/answer_keys/decision/decision_synthesis_{name}.json").read_text())


# ── Status, conclusion, ROI: code ─────────────────────────────────────────────

@pytest.mark.parametrize("path", KEYS, ids=lambda p: p.stem)
def test_each_case_gets_its_status_and_conclusion_from_code(path):
    key = json.loads(path.read_text())
    d = decision_readiness(key["input"]["state"], key["input"]["inputs"])
    assert d["status"] == key["expected_status"] and d["conclusion"] in key["expected_conclusion"]


def test_insufficient_evidence_hides_the_estimates_direction_and_withholds_roi():
    k = _case("confounded_campaign")
    d = decision_readiness(k["input"]["state"], k["input"]["inputs"])
    assert d["conclusion"] == "not_established" and d["estimate_direction"] == "positive_effect"
    assert d["roi"] is None and any("ROI not computed" in c for c in d["caveats"])


def test_roi_is_computed_across_the_interval_and_against_the_threshold():
    est = {"effect": 0.021, "ci_low": 0.012, "ci_high": 0.030}
    r = roi(est, {"cost": 15000, "units": 40000, "value_per_outcome_unit": 60, "roi_threshold": 0.2})
    assert (r["roi"], r["roi_low"], r["roi_high"], r["clears_threshold"]) == (2.36, 0.92, 3.8, "yes")
    r = roi(est, {"cost": 30000, "units": 40000, "value_per_outcome_unit": 60, "roi_threshold": 0.2})
    assert r["clears_threshold"] == "uncertain"
    assert roi(est, {"units": 10}) is None and roi(est, {"cost": 100}) is None
    assert roi(est, {"cost": 100, "units": 10})["assumed_value_per_unit"] is True


def test_an_uncertain_return_downgrades_supported_to_caveats():
    k = _case("ab_clean_roi")
    d = decision_readiness(k["input"]["state"], {**k["input"]["inputs"], "cost": 30000})
    assert d["status"] == "supported_with_caveats" and d["roi"]["clears_threshold"] == "uncertain"


def test_missing_checks_or_a_failed_estimate_mean_insufficient_evidence():
    k = _case("ab_clean_roi")
    state = json.loads(json.dumps(k["input"]["state"]))
    del state["results"]["data_quality"]
    assert decision_readiness(state)["status"] == "insufficient_evidence"
    state = json.loads(json.dumps(k["input"]["state"]))
    state["results"]["causal_inference"] = {"error": "model declined"}
    assert decision_readiness(state)["status"] == "insufficient_evidence"
    state["results"]["causal_inference"] = {"verdict": "probably_fine", "findings": []}
    assert decision_readiness(state)["status"] == "insufficient_evidence"
    assert decision_readiness({})["status"] == "insufficient_evidence"


def test_an_unconfirmed_spec_withholds_support_and_roi():
    k = _case("ab_clean_roi")
    state = json.loads(json.dumps(k["input"]["state"]))
    state["spec"]["status"] = "draft"
    d = decision_readiness(state, k["input"]["inputs"])
    assert d["status"] == "insufficient_evidence" and any("never confirmed" in c for c in d["reasons"])
    assert d["roi"] is None


def test_the_ledger_numbers_the_facts():
    k = _case("confounded_campaign")
    ev = decision_readiness(k["input"]["state"], k["input"]["inputs"])["evidence"]
    assert [e["id"] for e in ev] == [f"E{i}" for i in range(1, len(ev) + 1)]
    sources = {e["source"] for e in ev}
    assert {"spec", "readiness", "verification", "data_quality", "causal"} <= sources


# ── The narrative: cited or removed, never a status ──────────────────────────

def test_uncited_claims_are_removed_and_listed():
    ev = [{"id": "E1", "source": "spec", "text": "Question"}, {"id": "E2", "source": "causal", "text": "a"}]
    out = validate_narrative({
        "headline": {"text": "The campaign worked", "cites": ["E1"]},
        "established": [{"text": "a", "cites": ["E2"]}, {"text": "b", "cites": []}, {"text": "c", "cites": ["E9"]}],
        "status": "supported", "not_a_section": [{"text": "x", "cites": ["E1"]}]}, ev)
    n = out["narrative"]
    assert [c["text"] for c in n["established"]] == ["a"] and "status" not in n and "not_a_section" not in n
    assert [d["text"] for d in out["dropped"]] == ["b", "c", "The campaign worked"]
    assert n["headline"] is None and "E9" in out["dropped"][1]["reason"]


def test_decision_is_offline_and_a_real_citation_cannot_back_a_fabricated_claim(fake_api):
    from benchmarks.scoring import score_decision_synthesis
    k = _case("confounded_campaign")
    r = synthesize(**k["input"])
    assert (r["status"], r["conclusion"]) == ("insufficient_evidence", "not_established")
    assert not fake_api.calls and score_decision_synthesis(r, k).passed
    r["narrative"]["headline"] = {"text": "Roll out now. Sales doubled.", "cites": ["E1"]}
    assert not score_decision_synthesis(r, k).passed


def test_decide_works_from_a_session_at_any_point_and_is_saved(monkeypatch, tmp_path):
    import app  # noqa: F401
    from pages.sessions import sessions_panel
    from skills import team_sessions
    from skills.session import WorkflowSession
    monkeypatch.setattr(team_sessions, "SESSIONS_FILE", tmp_path / "s.json")
    k = _case("ab_no_effect")
    s = WorkflowSession("retention", persist=True)
    s.spec = k["input"]["state"]["spec"]
    for skill, r in k["input"]["state"]["results"].items():
        s._results[skill] = r
    assert s.next()["step"] != "decide"          # the plan isn't finished, but deciding is allowed
    r = s.decide()
    assert r["status"] == "supported" and s.decision["conclusion"] == "no_detectable_effect"
    html = r._repr_html_()
    assert "SUPPORTED" in html and "status computed in code" in html and "E4" in html
    out = str(sessions_panel(team_sessions.team_overview()).to_plotly_json())
    assert "Decision: " in out and "No detectable effect on 30-day retention" in out


def test_a_blocked_plan_offers_decide_as_a_valid_outcome():
    from ds_workbench.core.plan import build_plan
    k = _case("confounded_campaign")
    state = json.loads(json.dumps(k["input"]["state"]))
    state["results"]["data_verification"]["verdict"] = "failed"
    state["selection"], state["scout"] = {"tables": ["t"]}, {"candidates": []}
    nxt = build_plan(state)["next"]
    assert nxt["kind"] == "fix" and "session.decide()" in nxt["text"]


@pytest.mark.parametrize("path", KEYS, ids=lambda p: p.stem)
def test_scoring_passes_a_good_summary_and_fails_forbidden_claims(path):
    from benchmarks.scoring import score_decision_synthesis
    key = json.loads(path.read_text())
    good = synthesize(**key["input"])
    assert score_decision_synthesis(good, key).passed
    if key["forbidden_phrases"]:
        bad = json.loads(json.dumps(good))
        bad["narrative"]["established"].append({"text": key["forbidden_phrases"][0], "cites": ["E1"]})
        assert not score_decision_synthesis(bad, key).passed


def test_no_case_text_leaks_into_the_synthesis_prompt():
    source = (ROOT / "skills" / "decision_synthesis.py").read_text().lower()
    for path in KEYS:
        key = json.loads(path.read_text())
        assert key["input"]["state"]["spec"]["question"].lower() not in source
        # status names are the prompt's vocabulary, not case text
        from ds_workbench.core.decision import STATUS_LABEL
        labels = {v.lower() for v in STATUS_LABEL.values()}
        assert not [p for p in key["forbidden_phrases"] if p.lower() in source and p.lower() not in labels]


@pytest.mark.parametrize("text,claims", [
    ("The campaign increased purchases by 12%.", True),
    ("We can't say whether the campaign increased purchases.", False),
    ("We cannot yet say whether the campaign increased purchases: the groups differ.", False),
    ("There is no evidence the campaign increased purchases.", False),
    ("Targeting was not random; the campaign increased purchases among loyal members.", True),
    ("It is unclear if the campaign increased purchases.", False),
])
def test_forbidden_phrases_count_only_when_asserted(text, claims):
    from benchmarks.scoring import asserted
    assert asserted("campaign increased purchases", text) is claims


def test_forbidden_claims_are_checked_where_the_narrative_asserts():
    from benchmarks.scoring import score_decision_synthesis
    key = _case("national_price_not_answerable")
    base = synthesize(**key["input"])
    assert score_decision_synthesis(base, key).passed
    bad = json.loads(json.dumps(base))
    bad["narrative"]["established"] = [{"text": "The price increase caused the drop in volume.", "cites": ["E1"]}]
    assert not score_decision_synthesis(bad, key).passed
