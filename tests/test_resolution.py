"""A resolution can explain an existing hold. It cannot change a delivery or run another test."""
from copy import deepcopy
import json

import pytest

from ds_workbench import (AssignmentError, prepare_resolution, protocol_digest, resolve_revision,
                          verify_resolution)
from ds_workbench import follow_up
from ds_workbench.follow_up_cli import main
from examples.resolve_revision import register, run
from tests.test_revisions import advance, day, history, inspect


def prepared(restored=False, incomplete=False, **opts):
    base, args = history(**opts)
    updated = base.copy()
    updated.loc[[0, 6], "conversion"] = ["1", "0"]
    first = advance(args, base, 1)
    cp = advance(args, updated, 2, first)
    current = updated
    if restored:
        cp = advance(args, base, 3, cp)
        current = base
    finding = inspect(args, current, cp, review_export=base)
    if incomplete:
        updated.loc[0, "conversion"] = ""
    return dict(exports={"r1": base.iloc[::-1], "r2": updated}, **args, checkpoint=cp,
                checkpoint_sha256=cp["checkpoint_sha256"], investigation=finding,
                investigation_sha256=finding["investigation_sha256"], analyst="science", owner="billing",
                reviewers=["ops", "audit"], opened_at=day(4))


def decide(request, evidence, **opts):
    pins = dict(checkpoint_sha256=request["checkpoint_sha256"], request_sha256=protocol_digest(request),
                evidence_sha256=protocol_digest(evidence))
    return resolve_revision(request, evidence=evidence, **(pins | opts))


@pytest.fixture
def case():
    request = prepare_resolution(**prepared(restored=True))
    return request, register(request, "r1")


@pytest.mark.parametrize("restored,selected,share,action", [
    (True, "r1", .5, "resume_review"), (True, "r1", .1, "keep_limitations"),
    (False, "r2", .5, "replace_analysis"), (False, "r1", .5, "record_delivery"),
    (True, "r2", .5, "record_delivery")])
def test_decision_is_local_and_expires_at_next_delivery(restored, selected, share, action, monkeypatch):
    args = prepared(restored, expected_treated_share=share)
    prior = deepcopy(args["checkpoint"])
    monkeypatch.setattr(follow_up, "review_registered_experiment", lambda *a, **k: pytest.fail("New test"))
    request = prepare_resolution(**args)
    assert request["candidates"]["r1"]["outcomes_sha256"] == request["review_outcomes_sha256"]
    assert request["candidates"]["r2"]["outcomes_sha256"] != request["review_outcomes_sha256"]
    assert prior["totals_match"] and prior["status"] == "revision"
    evidence = register(request, selected)
    evidence["reviews"][0]["reason"] = "confidential-note"
    decision = decide(request, evidence)
    assert decision["status"] == "agreed" and decision["action"] == action and not decision["issues"]
    assert decision["selected"]["export"] == selected
    assert args["checkpoint"] == prior
    assert not ({"estimate", "p_value", "report"} & decision.keys())
    output = str(decision) + json.dumps([decision, request]) + decision._repr_html_()
    assert "private-" not in output and "confidential-note" not in output
    next_frame = args["exports"]["r1"]
    cp = advance({k: args[k] for k in ("assignments", "plan", "plan_sha256")}, next_frame, 21, prior)
    assert cp["status"] == "revision"
    with pytest.raises(ValueError, match="current checkpoint"):
        decide(request, evidence, checkpoint_sha256=cp["checkpoint_sha256"])


@pytest.mark.parametrize("change,issue", [
    ({"ticket": ""}, "provenance"), ({"reason": "  "}, "provenance"),
    ({"version": None}, "provenance"), ({"owner": "ops"}, "wrong_owner"),
    ({"unknown": True}, "provenance"), ({"request_sha256": "0"*64}, "stale_source"),
    ({"export": "unknown"}, "unknown_export"), ({"export": "r2"}, "wrong_mapping"),
    ({"outcomes_sha256": "0"*64}, "wrong_mapping"), ({"complete_through": day(1)}, "coverage"),
    ({"issued_at": day(2)}, "chronology"), ({"issued_at": day(22)}, "chronology"),
    ({"complete_through": day(23)}, "chronology"), ({"complete_through": "yesterday"}, "chronology")])
def test_panel_unanimity_cannot_rescue_provenance(case, change, issue):
    request, evidence = case
    source = evidence["sources"][0]
    source.update(change)
    for review in evidence["reviews"]:
        review["source_sha256"] = protocol_digest(source)
    result = decide(request, evidence)
    assert result["issues"] == [issue] and result["selected"] is None and result["action"] == "hold"


@pytest.mark.parametrize("change,issue", [
    ({"decision": "object"}, "objection"), ({"decision": "abstain"}, "abstention"),
    ({"decision": "approve"}, "review_record"), ({"reason": ""}, "review_record"),
    ({"reviewed_at": day(2)}, "chronology"), ({"reviewed_at": day(21)}, "chronology"),
    ({"reviewer": "billing"}, "unexpected_reviewer"), ({"reviewer": "science"}, "unexpected_reviewer"),
    ({"reviewer": "ops"}, "duplicate_review"), ({"source_sha256": "0"*64}, "stale_review")])
def test_every_response_must_match(case, change, issue):
    request, evidence = case
    evidence["reviews"][0].update(change)
    result = decide(request, evidence)
    assert issue in result["issues"] and result["status"] == "held" and result["selected"] is None


def test_competing_sources_incomplete_files_and_duplicate_votes(case):
    request, evidence = case
    other = register(request, "r2")["sources"][0]
    evidence["sources"].insert(0, other)
    assert decide(request, evidence)["issues"] == ["competing_sources"]
    evidence["sources"].reverse()
    assert decide(request, evidence)["selected"] is None
    evidence["sources"] = []
    assert decide(request, evidence)["issues"] == ["no_source"]
    ev = register(request, "r1")
    ev["reviews"].pop()
    assert decide(request, ev)["issues"] == ["panel_incomplete"]
    ev = register(request, "r1")
    ev["reviews"].append(dict(ev["reviews"][0], decision="object"))
    assert decide(request, ev)["issues"] == ["duplicate_review", "objection"]
    incomplete = prepare_resolution(**prepared(incomplete=True))
    assert decide(incomplete, register(incomplete, "r2"))["issues"] == ["incomplete_export"]


def test_no_forged_decisions_or_silent_carryover(case):
    request, evidence = case
    record = decide(request, evidence)
    pins = {k: record[k] for k in ("resolution_sha256", "evidence_sha256", "request_sha256", "checkpoint_sha256")}
    saved = json.loads(json.dumps(record))
    assert verify_resolution(saved, **pins) == record
    for key in pins:
        with pytest.raises(ValueError, match="pins"):
            verify_resolution(saved, **(pins | {key: "0"*64}))
    saved["selected"]["export"] = "r2"
    with pytest.raises(ValueError, match="pins"):
        verify_resolution(saved, **pins)
    saved["resolution_sha256"] = protocol_digest({k: v for k, v in saved.items() if k != "resolution_sha256"})
    with pytest.raises(ValueError, match="pins"):
        verify_resolution(saved, **pins)
    evidence["sources"][0]["ticket"] = "review-2"
    assert decide(request, evidence)["issues"] == ["stale_review"]
    with pytest.raises(ValueError, match="pinned"):
        decide(request, evidence, evidence_sha256=pins["evidence_sha256"])
    with pytest.raises(ValueError, match="pinned"):
        decide(dict(request, owner="other"), evidence)
    evidence["reviews"] = None
    with pytest.raises(ValueError, match="register"):
        decide(request, evidence)


@pytest.mark.parametrize("change", [
    {"analyst": "billing"}, {"reviewers": ["audit"]}, {"reviewers": ["ops", "ops"]},
    {"reviewers": ["billing", "ops"]}, {"reviewers": ["science", "ops"]},
    {"owner": "Audit"}, {"opened_at": day(1)}, {"exports": {}},
    {"investigation_sha256": "0"*64}, {"checkpoint_sha256": "0"*64}])
def test_reject_unsafe_request(change):
    with pytest.raises(ValueError):
        prepare_resolution(**(prepared() | change))


def test_reject_roster_defect_and_unheld_checkpoint():
    args = prepared()
    args["exports"]["r2"].loc[0, "arm"] = "B"
    with pytest.raises(AssignmentError):
        prepare_resolution(**args)
    base, inputs = history()
    cp = advance(inputs, base, 2, advance(inputs, base, 1))
    original = inspect(inputs, base, cp)
    args.update(checkpoint=cp, checkpoint_sha256=cp["checkpoint_sha256"],
                investigation=original, investigation_sha256=original["investigation_sha256"])
    with pytest.raises(ValueError, match="held delivery"):
        prepare_resolution(**args)


def test_cli_round_trip_and_example_on_both_paths(tmp_path, monkeypatch, capsys):
    folder = tmp_path / "demo"
    run(folder)
    monkeypatch.chdir(folder)
    capsys.readouterr()

    def read(name):
        return json.loads((folder / f"{name}.json").read_bytes())

    for label, scenario, code in [("adjusted", "dissent", 1), ("restored", "restoration", 0)]:
        pins = read(scenario + "-pins")
        prep = ["prepare-resolution", "--assignments", "log.csv", "--plan", "plan.json",
                "--plan-sha256", pins["plan_sha256"], "--checkpoint", label+".json",
                "--checkpoint-sha256", pins["checkpoint_sha256"], "--investigation", label+"-investigation.json",
                "--investigation-sha256", pins["investigation_sha256"], "--owner", "billing", "--analyst", "science",
                "--opened-at", "2026-03-20T15:00:00+01:00", "--reviewer", "audit", "--reviewer", "operations",
                "--export", "ledger", "first.csv", "--export", "adjustment", "adjusted.csv",
                "--json", label+"-cli.json"]
        assert main(prep + ["--export", "ledger", "adjusted.csv"]) == 2
        assert "invalid" in capsys.readouterr().out
        assert main(prep) == 0 and capsys.readouterr().out.strip() == pins["request_sha256"]
        args = ["--checkpoint-sha256", pins["checkpoint_sha256"], "--request-sha256", pins["request_sha256"],
                "--evidence-sha256", pins["evidence_sha256"]]
        cmd = ["resolve", label+"-cli.json", "--evidence", scenario+"-evidence.json", *args,
               "--json", scenario+"-result.json", "--html", scenario+"-result.html"]
        assert main(cmd) == code and capsys.readouterr().out.strip() == pins["resolution_sha256"]
        assert main(cmd) == 2 and "invalid" in capsys.readouterr().out
        assert read(scenario+"-result") == read(scenario)
        assert "History unchanged" in (folder / (scenario+"-result.html")).read_text()
        expired = tmp_path / label
        expired.mkdir()
        monkeypatch.chdir(expired)
        saved = expired / "decision.json"
        saved.write_bytes((folder / (scenario+"-result.json")).read_bytes())
        check = ["verify-resolution", "decision.json", *args, "--resolution-sha256", pins["resolution_sha256"]]
        assert main(check) == 0 and "Verified saved" in capsys.readouterr().out
        saved.write_text(json.dumps(dict(read(scenario), action="approve")))
        assert main(check) == 2 and "invalid" in capsys.readouterr().out
        monkeypatch.chdir(folder)
    with pytest.raises(FileExistsError):
        run(folder)


def test_one_dissent_blocks_a_majority_and_a_later_revision_invalidates_all_votes():
    request = prepare_resolution(**(prepared(restored=True) | {"reviewers": ["one", "two", "three"]}))
    evidence = register(request, "r1")
    evidence["reviews"].append(dict(evidence["reviews"][0], reviewer="two", decision="object"))
    assert decide(request, evidence)["issues"] == ["objection"]
    evidence["reviews"][-1]["decision"] = "accept"
    assert decide(request, evidence)["action"] == "resume_review"
    evidence["sources"][0]["version"] = "updated"
    assert decide(request, evidence)["issues"] == ["stale_review"]
