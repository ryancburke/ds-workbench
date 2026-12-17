"""Independently frozen references, provenance failure cases and CLI replay."""
from copy import deepcopy
import json
from pathlib import Path

import pytest

from benchmarks.experiment_reference import ABSOLUTE_TOLERANCE, CASES, answer, experiment
from ds_workbench import (WorkflowSession, archive_review, protocol_digest, register_experiment,
                          review_experiment, review_registered_experiment)
from ds_workbench.cli import main, register_main
from ds_workbench.core import causal_stats
from ds_workbench.core.decision import decision_readiness
from ds_workbench.core.protocol import review_digest
from tests.test_release_guards import CLEAN, PARAMS, case, roster

FROZEN = json.loads((Path(__file__).parents[1] / "benchmarks/experiment_reference.json").read_text())


def setup_review():
    log = roster()[["id", "arm"]]
    plan = register_experiment(log, experiment_id="checkout", assignment_snapshot="randomisation-v1",
                               outcome_window="one visit", **PARAMS)
    return dict(assignments=log, protocol=plan, protocol_sha256=protocol_digest(plan), snapshot="outcomes-v1")


def reviewed_session():
    args = setup_review()
    s = WorkflowSession(persist=False)
    s.set_spec(case()["state"]["spec"])
    s.confirm_spec(protocol_sha256=args["protocol_sha256"])
    review_registered_experiment(roster(), **args, session=s)
    s.register("data_quality", CLEAN)
    assert s.decide(case()["inputs"])["status"] == "supported"
    return s, args


@pytest.mark.parametrize("name", CASES)
def test_frozen_reference(name):
    original, current, data, design = experiment(name)
    plan = register_experiment(original, **design)
    fresh = answer(name, data)
    expected = FROZEN[name]
    observed = review_registered_experiment(data, assignments=current, protocol=plan,
                                            protocol_sha256=protocol_digest(plan), snapshot="test-v1")
    if name == "unequal_sizes":
        # The frozen mathematical answer still applies. The new policy is more
        # conservative for this mixture of unequal-size, unequal-variance normals.
        assert fresh["verdict"] == expected["verdict"] == "valid"
        assert observed["verdict"] == "not_identified" and "estimate" not in observed
        assert observed["findings"][0]["check"] == "skew_unequal_allocation"
        raw = causal_stats.diff_in_means(data.metric, data.arm == "B", outcome_type="continuous")
        for key, value in expected["estimate"].items():
            assert fresh["estimate"][key] == pytest.approx(value, abs=ABSOLUTE_TOLERANCE)
            assert raw[key] == pytest.approx(value, abs=ABSOLUTE_TOLERANCE)
        return
    assert expected["verdict"] == fresh["verdict"] == observed["verdict"]
    assert "DS WORKBENCH" in observed._repr_html_()
    assert observed["review_sha256"] == review_digest(observed)
    if "blocker" in expected:
        assert expected["blocker"] == fresh["blocker"] == observed["findings"][0]["check"]
        assert "estimate" not in observed and "practical_effect" not in observed
        assert "95% interval" not in observed._repr_html_()
    else:
        for key, value in expected["estimate"].items():
            assert fresh["estimate"][key] == pytest.approx(value, abs=ABSOLUTE_TOLERANCE)
            assert observed["estimate"][key] == pytest.approx(value, abs=ABSOLUTE_TOLERANCE)


@pytest.mark.parametrize("fault", ["replacement", "swap_two", "invert", "changed_log_and_table", "lost", "extra"])
def test_failed_reconciliation_never_calls_an_estimator(fault, monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("Attempted inference before reconciliation")
    monkeypatch.setattr(causal_stats, "diff_in_means", forbidden)
    original, current, data, design = experiment(fault)
    plan = register_experiment(original, **design)
    r = review_registered_experiment(data, assignments=current, protocol=plan,
                                     protocol_sha256=protocol_digest(plan), snapshot="test")
    assert r["verdict"] == "not_identified" and r["evidence"]["assignment_status"] == "mismatch"
    audit = r["evidence"]["reconciliation"]
    if fault == "replacement":
        assert audit["missing_units"] == audit["unexpected_units"] == 1
        assert audit["wrong_arm"] == 0
    if fault in {"swap_two", "invert"}:
        assert audit["wrong_arm"] == (2 if fault == "swap_two" else len(data))
    if fault == "changed_log_and_table":
        assert audit["log_sha256"] == audit["table_assignments_sha256"] != plan["assignments_sha256"]


def test_stable_mapping_and_privacy():
    args = setup_review()
    r = review_registered_experiment(roster(), **args)
    assert r["evidence"]["assignment_status"] == "reconciled"
    args["assignments"] = args["assignments"].sample(frac=1, random_state=10).reset_index(drop=True)
    assert review_registered_experiment(roster(), **args) == r
    df = roster()
    df.loc[1, "id"] = "private-replacement"
    blocked = review_registered_experiment(df, **args)
    assert "private-replacement" not in json.dumps(blocked) + blocked._repr_html_()
    assert all(f'"{uid}"' not in json.dumps(r) for uid in df.id)
    assert "1 missing" in blocked._repr_html_()
    switched = review_registered_experiment(roster().assign(id=roster().id.astype(int)), **args)
    assert switched["verdict"] == "not_identified"


@pytest.mark.parametrize("field,value", [
    ("expected_units", 199), ("expected_treated_share", 1), ("expected_treated_share", float("nan")),
    ("outcome_type", "auto"), ("minimum_effect", 0), ("outcome_window", " "), ("treated_value", "C"),
    ("unit", "arm"), ("assignment_snapshot", ""), ("outcome", "id"),
])
def test_bad_plan_cannot_be_frozen(field, value):
    design = {**PARAMS, "experiment_id": "test", "assignment_snapshot": "log", "outcome_window": "30d"}
    with pytest.raises(ValueError):
        register_experiment(roster()[["id", "arm"]], **{**design, field: value})


@pytest.mark.parametrize("value", ["0002", " ", " padded ", None, 2, 1.0, False])
def test_invalid_identifiers_in_either_table(value):
    args = setup_review()
    df = roster().astype({"id": "object"})
    df.loc[0, "id"] = value
    assert "error" in review_registered_experiment(df, **args)
    args["assignments"] = df[["id", "arm"]]
    assert "error" in review_registered_experiment(roster(), **args)
    with pytest.raises(ValueError):
        register_experiment(args["assignments"], experiment_id="test", assignment_snapshot="v1",
                            outcome_window="30d", **PARAMS)


@pytest.mark.parametrize("edit", [
    {"minimum_effect": .1}, {"outcome": "another_metric"}, {"treated_value": "A", "control_value": "B"},
    {"outcome_window": "7d"}, {"assignment_snapshot": "v2"}, {"schema": "v2"}, {"unknown": "extra"},
])
def test_change_to_plan_is_rejected_before_review(edit):
    args = setup_review()
    args["protocol"].update(edit)
    changed = review_registered_experiment(roster(), **args)
    assert "SHA-256" in changed["error"] and "estimate" not in changed


def test_mixed_labels_extra_columns_and_invalid_snapshots_fail_closed():
    args = setup_review()
    args["snapshot"] = " "
    assert "error" in review_registered_experiment(roster(), **args)
    with pytest.raises(ValueError, match="only"):
        register_experiment(roster(), experiment_id="test", assignment_snapshot="a", outcome_window="30d", **PARAMS)
    mixed = roster()[["id", "arm"]].astype({"arm": "object"})
    mixed.loc[0, "arm"] = True
    with pytest.raises(ValueError, match="single"):
        register_experiment(mixed, experiment_id="test", assignment_snapshot="a", outcome_window="30d", **PARAMS)


def test_archive_keeps_distinct_snapshots_and_refuses_overwrite(tmp_path):
    args = setup_review()
    r = review_registered_experiment(roster(), **args)
    first = archive_review(r, tmp_path)
    assert first.stem == r["review_sha256"]
    assert first == archive_review(r, tmp_path)
    args["snapshot"] = "new-extract"
    second = archive_review(review_registered_experiment(roster(), **args), tmp_path)
    assert second != first and json.loads(first.read_text()) == r
    edited = deepcopy(r)
    edited["estimate"]["effect"] = 20
    with pytest.raises(ValueError, match="unchanged"):
        archive_review(edited, tmp_path)
    first.write_text("changed")
    with pytest.raises(ValueError, match="different"):
        archive_review(r, tmp_path)
    assert first.read_text() == "changed"


def test_exploratory_review_and_mismatched_pin_cannot_support_a_decision(fake_api):
    s, args = reviewed_session()
    s.confirm_spec(protocol_sha256="1" * 64)
    review_registered_experiment(roster(), **args, session=s)
    s.register("data_quality", CLEAN)
    assert s.decide(case()["inputs"])["status"] == "insufficient_evidence"
    r = review_experiment(roster(), **PARAMS, session=s)
    assert "unverified" in r["summary"] and "Exploratory" in r._repr_html_()
    d = s.decide(case()["inputs"])
    assert d["status"] == "insufficient_evidence" and not d["roi"] and not d["estimate"]
    assert not fake_api.calls


def test_log_change_invalidates_live_results_and_old_decision():
    s, args = reviewed_session()
    args["assignments"].loc[0, "arm"] = "B"
    assert s.decision is None and not s.has_run("causal_inference")
    assert s.decide(case()["inputs"])["roi"] is None


def test_failed_rerun_cannot_leave_a_supported_decision():
    s, args = reviewed_session()
    args["protocol"]["minimum_effect"] = .01
    r = review_registered_experiment(roster(), **args, session=s)
    assert "error" in r and s.decision is None
    d = s.decide(case()["inputs"])
    assert d["roi"] is None and d["status"] == "insufficient_evidence"


@pytest.mark.parametrize("field", ["unbound", "stale", "outcome", "counts", "log", "checksum"])
def test_decision_requires_consistent_provenance(field):
    inp = case()
    ci = inp["state"]["results"]["causal_inference"]
    if field == "unbound":
        del inp["state"]["spec"]["protocol_sha256"]
    elif field == "stale":
        ci["protocol"]["experiment_id"] = "wrong experiment"
    elif field == "outcome":
        ci["evidence"]["outcome_col"] = "unobserved"
    elif field == "counts":
        ci["evidence"]["reconciliation"]["wrong_arm"] = 2
    elif field == "log":
        ci["evidence"]["reconciliation"]["log_sha256"] = "0" * 64
    elif field == "checksum":
        ci["estimate"]["effect"] += .001
    if field != "checksum":
        ci["review_sha256"] = review_digest(ci)
    d = decision_readiness(**inp)
    assert d["status"] == "insufficient_evidence" and d["estimate"] is None and d["roi"] is None
    assert d["estimate_direction"] == "none"
    assert not any(e["text"].startswith("Estimate (") for e in d["evidence"])


def test_cli_registration_history_html_and_replay(tmp_path, capsys):
    log, data, plan, history, html = [tmp_path / n for n in ("log.csv", "data.csv", "plan.json", "history", "out.html")]
    df = roster()
    df.loc[0, "id"] = "NA"
    df[["id", "arm"]].to_csv(log, index=False)
    df.to_csv(data, index=False)
    register = [str(log), "--experiment-id", "<script>unsafe</script>", "--assignment-snapshot", "v1",
                "--outcome-window", "one visit", "--json", str(plan)]
    for k, v in PARAMS.items():
        register.extend(["--" + k.replace("_", "-"), str(v)])
    assert register_main(register) == 0
    sha = capsys.readouterr().out.strip()
    assert sha == protocol_digest(json.loads(plan.read_text()))
    with pytest.raises(SystemExit, match="2"):
        register_main(register)
    inputs = [str(data), "--assignments", str(log), "--protocol-sha256", sha]
    review = [*inputs, "--protocol", str(plan), "--snapshot", "v1", "--history", str(history)]
    assert main([*review, "--html", str(html)]) == 0
    assert sha in html.read_text() and "<script>" not in html.read_text()
    report, = history.glob("*.json")
    assert json.loads(report.read_text())["estimate"]["effect"] == .5
    replay = [*inputs, "--check", str(report)]
    assert main(replay) == 0
    for invalid in ([str(data), "--check", str(report)], [*review, "--minimum-effect", "2"],
                    [*inputs, "--snapshot", "v1"], [*replay, "--json", str(tmp_path / "copy.json")]):
        with pytest.raises(SystemExit, match="2"):
            main(invalid)
    df.arm = df.arm.map({"A": "B", "B": "A"})
    df.to_csv(data, index=False)
    assert main(replay) == 3 and main(review) == 1
    blocked, = set(history.glob("*.json")) - {report}
    assert "estimate" not in json.loads(blocked.read_text())
    assert main([*inputs, "--check", str(blocked)]) == 1
    plan.write_text(plan.read_text().replace("one visit", "two visits"))
    with pytest.raises(SystemExit, match="2"):
        main(review)
