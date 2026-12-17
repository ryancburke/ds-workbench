"""Default evidence, explicit departures and the boundary between identity and inference."""
from copy import deepcopy
import json

import pandas as pd
import pytest

from benchmarks.release_personas.prepare import materialize
from ds_workbench import (WorkflowSession, archive_review, compare_handoff_receipt, handoff_receipt,
                          receipt_digest, review_experiment, review_registered_experiment,
                          review_registered_handoff)
from ds_workbench.cli import main
from ds_workbench.core.protocol import review_digest
from tests.test_registered_experiment import setup_review
from tests.test_release_guards import CLEAN, PARAMS, case, roster

NOTE = {"action": "Explored buyers only", "reason": "Finance questioned zero spend."}


def test_default_review_survives_expiry_without_a_sidecar(tmp_path, monkeypatch):
    args = setup_review()
    original = roster()
    report = review_registered_experiment(original, **args)
    assert report["decision_use"] == "review_only" and report["override"] is None
    assert report["handoff"]["status"] == "issued"
    assert report["review_sha256"] == review_digest(report)
    pin = receipt_digest(report)
    other, sidecar = review_registered_handoff(original, **args)
    assert other == report and sidecar == handoff_receipt(report)
    assert receipt_digest(sidecar) == pin
    assert pin in str(report) and pin in report._repr_html_()
    assert not list(tmp_path.iterdir())
    saved = json.loads(archive_review(report, tmp_path).read_text())
    check = dict(report=saved, receipt_sha256=pin, protocol_sha256=args["protocol_sha256"],
                 assignments=args["assignments"])
    def forbidden(*args, **kwargs):
        pytest.fail("A receipt check must never estimate an effect")
    monkeypatch.setattr("ds_workbench.core.protocol.review", forbidden)
    assert compare_handoff_receipt(original, **check)["status"] == "same"
    changed = original.copy()
    assert changed.loc[0, "conversion"] != changed.loc[6, "conversion"]
    changed.loc[[0, 6], "conversion"] = changed.loc[[6, 0], "conversion"].to_numpy()
    assert changed.groupby("arm").conversion.mean().equals(original.groupby("arm").conversion.mean())
    assert compare_handoff_receipt(changed, **check)["status"] == "values"
    assert compare_handoff_receipt(changed.iloc[::-1], **check)["status"] == "values_and_order"
    assert compare_handoff_receipt(original.iloc[::-1], **check)["status"] == "order"


@pytest.mark.parametrize("damage", ["note", "status", "change", "remove", "limit", "missing_pin"])
def test_digest_binds_notes_limits_and_exact_fingerprints(damage):
    args = setup_review()
    r = review_registered_experiment(roster(), **args, override=NOTE)
    pin = receipt_digest(r)
    if damage == "note":
        r["override"]["reason"] = "New rationale"
    elif damage == "status":
        r["decision_use"] = "review_only"
    elif damage == "change":
        r["handoff"]["order_sha256"] = "0"*64
    elif damage == "remove":
        del r["handoff"]
    elif damage == "limit":
        r["limitations"] = []
    else:
        pin = None
    r["review_sha256"] = review_digest(r)
    with pytest.raises(ValueError):
        compare_handoff_receipt(roster(), assignments=args["assignments"], report=r,
                               protocol_sha256=args["protocol_sha256"], receipt_sha256=pin)


def test_disclosure_never_rescues_a_hold_or_authorises_a_session(fake_api):
    args = setup_review()
    s = WorkflowSession(persist=False)
    s.set_spec(case()["state"]["spec"])
    s.confirm_spec(protocol_sha256=args["protocol_sha256"])
    note = deepcopy(NOTE)
    original = review_registered_experiment(roster(), **args)
    r = review_registered_experiment(roster(), **args, session=s, override=note)
    note["reason"] = "Changed later"
    assert r["override"] == NOTE and r["estimate"] == original["estimate"]
    assert r["decision_use"] == "override_review" and r["verdict"] == original["verdict"]
    assert receipt_digest(r) != receipt_digest(original)
    s.register("data_quality", CLEAN)
    d = s.decide(case()["inputs"])
    assert d["status"] == "insufficient_evidence" and d["analytical"]["status"] == "blocked"
    assert d["estimate"] is d["roi"] is None and d["estimate_direction"] == "none"
    assert "override" in str(d["reasons"]).lower()
    assert not fake_api.calls
    data = roster()
    data.loc[0, "conversion"] = None
    blocked = review_registered_experiment(data, **args, override=NOTE)
    assert blocked["verdict"] == "not_identified" and "estimate" not in blocked
    assert blocked["decision_use"] == "withheld"
    assert blocked["handoff"]["status"] == "unavailable"
    for view in (str(blocked), blocked._repr_html_()):
        assert "No receipt issued" in view and "Counting blanks as zero" in view
        assert NOTE["action"] in view and NOTE["reason"] in view and "Effect withheld" in view
    for report in (blocked, review_experiment(roster(), **PARAMS)):
        with pytest.raises(ValueError):
            receipt_digest(report)


@pytest.mark.parametrize("bad", [True, {}, {"action": "change"}, dict(NOTE, reason="  "),
                                  dict(NOTE, action="first\nsecond"), dict(NOTE, reason="X"*501),
                                  dict(NOTE, minimum_effect=1)])
def test_bad_disclosures_fail_closed(bad):
    assert "error" in review_registered_experiment(roster(), **setup_review(), override=bad)
    assert "error" in review_experiment(roster(), **PARAMS, override=bad)


def test_escaped_override_and_raw_text_outcomes():
    original = roster()
    original["conversion"] = original.conversion.astype(str)
    r = review_registered_experiment(original, **setup_review(), override=dict(NOTE, action="<script>edit()</script>"))
    assert "&lt;script&gt;" in r._repr_html_() and "<script>" not in r._repr_html_()
    assert "Ready for review" not in r._repr_html_()
    original.loc[0, "conversion"] = "1.0000000000000000000000001"
    assert "error" in review_registered_experiment(original, **setup_review())


@pytest.mark.parametrize("case_id", ["C64", "L28", "P17", "A91"])
def test_cli_default_receipts_and_holds(tmp_path, capsys, case_id):
    digest = materialize(tmp_path, case_id, 402143)
    path = lambda name: str(tmp_path / f"{case_id}-{name}")
    common = [path("outcomes.csv"), "--assignments", path("assignments.csv"), "--protocol-sha256", digest]
    issue = [*common, "--protocol", path("plan.json"), "--snapshot", "day28"]
    output = str(tmp_path / "review.json")
    assert main([*issue, "--json", output]) == (0 if case_id == "P17" else 1)
    stream = capsys.readouterr()
    pin = stream.out.strip()
    r = json.loads((tmp_path / "review.json").read_text())
    assert "Decision use" in stream.err
    assert not (tmp_path / "receipt.json").exists()
    if case_id == "A91":
        assert not pin and "No receipt issued" in stream.err
        return
    assert pin == receipt_digest(r)
    assert main([*common, "--compare-receipt", output, "--receipt-sha256", pin]) == 0
    compared = json.loads(capsys.readouterr().out)
    assert compared["original_hold"] is (case_id != "P17")
    assert not compared["override_declared"] and "estimate" not in compared
    assert main(issue) == (0 if case_id == "P17" else 1)
    stream = capsys.readouterr()
    assert json.loads(stream.out) == r and pin in stream.err


def test_cli_override_custody_and_replay(tmp_path, capsys):
    digest = materialize(tmp_path, "P17", 402143)
    original = tmp_path / "P17-outcomes.csv"
    report = tmp_path / "first.json"
    shared = [str(original), "--assignments", str(tmp_path / "P17-assignments.csv"), "--protocol-sha256", digest]
    issue = [*shared, "--protocol", str(tmp_path / "P17-plan.json"), "--snapshot", "v1", "--json", str(report)]
    note = ["--override-action", NOTE["action"], "--override-reason", NOTE["reason"]]
    with pytest.raises(SystemExit):
        main([*issue, *note[:2]])
    assert not report.exists()
    assert main([*issue, *note]) == 1
    stream = capsys.readouterr()
    assert NOTE["reason"] in stream.err
    pin = stream.out.strip()
    replay = [*shared, "--check", str(report), "--receipt-sha256", pin]
    with pytest.raises(SystemExit):
        main([*replay, *note])
    capsys.readouterr()
    assert main(replay) == 1
    messages = capsys.readouterr()
    assert "Replay matched" in messages.err and "cannot verify" in messages.err
    compare = [*shared, "--compare-receipt", str(report), "--receipt-sha256", pin]
    assert main(compare) == 0
    output = capsys.readouterr()
    assert json.loads(output.out)["override_declared"] and "on hold" in output.out
    assert NOTE["action"] not in output.out
    r = json.loads(report.read_text())
    r["override"]["reason"] = "secret-tampered"
    r["review_sha256"] = review_digest(r)
    report.write_text(json.dumps(r))
    with pytest.raises(SystemExit, match="2"):
        main(replay)
    assert main(compare) == 2
    output = capsys.readouterr()
    assert json.loads(output.out)["status"] == "invalid" and "secret-tampered" not in output.err + output.out


def test_public_counts_hypothetical_does_not_replace_primary():
    data = pd.DataFrame({"arm": ["B"]*21307 + ["A"]*21306,
                         "conversion": [1]*267 + [0]*21040 + [1]*122 + [0]*21184})
    data["id"] = data.index
    r = review_experiment(data, **dict(PARAMS, expected_units=len(data), minimum_effect=.005))
    assert r["practical_effect"] == "clears" and r["decision_use"] == "exploratory"
    assert r["estimate"]["ci_low"] == pytest.approx(.00501434467148)
    change = r["evidence"]["one_event_sensitivity"]
    assert change["practical_effect"] == "uncertain"
    assert change["ci_low"] == pytest.approx(.00496958708816)
    assert change["arm"] == "treated" and change["event_delta"] == -1
    assert "hypothetical" in str(r) and "hypothetical" in r._repr_html_()
    assert data.conversion.sum() == 389
