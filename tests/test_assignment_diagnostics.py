"""An invalid delivery is never a successful comparison, including in the CLI."""
import json

import pandas as pd
import pytest

from ds_workbench import (AssignmentError, compare_handoff_receipt, compare_registered_exports,
                          handoff_receipt, receipt_digest, review_registered_experiment, review_registered_handoff,
                          verify_handoff_receipt, verify_registered_export)
from ds_workbench.cli import main
from ds_workbench.core import protocol
from tests.test_registered_experiment import setup_review
from tests.test_release_guards import roster


@pytest.fixture
def receipt():
    args = setup_review()
    report = review_registered_experiment(roster(), **args)
    return dict(report=report, receipt_sha256=receipt_digest(report), assignments=args["assignments"],
                protocol_sha256=args["protocol_sha256"])


def mixed():
    # 4 missing, 1 unexpected, 3 extra rows. Total count is unchanged. The extra
    # row with a different arm must not disappear behind the original row.
    frame = roster().iloc[4:].copy()
    frame.loc[7, "arm"] = "A"
    more = frame.loc[[4, 4, 6, 8]].copy()
    more["arm"] = ["B", "A", "A", "B"]
    more["id"] = ["0004", "0004", "0006", "private-account"]
    return pd.concat([frame, more])


COUNTS = dict(missing_units=4, unexpected_units=1, duplicate_units=2, duplicate_rows=3,
              conflicting_arms=1, wrong_arm=2)


def test_verify_original_checks_each_input_and_cannot_authorize_later_changes():
    args = setup_review()
    args.pop("snapshot")
    original = roster()
    assert verify_registered_export(original, **args) is None
    with pytest.raises(ValueError):
        verify_registered_export(original, **dict(args, protocol_sha256="0" * 64))
    with pytest.raises(ValueError, match="outcome"):
        verify_registered_export(original.drop(columns=[args["protocol"]["outcome"]]), **args)
    with pytest.raises(AssignmentError) as caught:
        verify_registered_export(mixed(), **args)
    assert caught.value.diagnostics == dict(source="original", **COUNTS)
    original.loc[0, "arm"] = "B"
    with pytest.raises(AssignmentError) as changed:
        compare_registered_exports(original, roster(), **args)
    assert changed.value.diagnostics["source"] == "original"


def test_verify_receipt_needs_no_placeholder_outcomes(receipt, monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("No exported outcomes, estimation or comparison during verification")

    detached = handoff_receipt(receipt["report"])
    with monkeypatch.context() as guard:
        for name in ("_fingerprints", "_outcome_value", "review"):
            guard.setattr(protocol, name, forbidden)
        assert verify_handoff_receipt(**receipt) is None
        assert verify_handoff_receipt(receipt=detached, **receipt) is None
    other = dict(detached, outcomes_sha256="0" * 64)
    with pytest.raises(ValueError, match="another review"):
        verify_handoff_receipt(**dict(receipt, receipt=other, receipt_sha256=receipt_digest(other)))
    receipt["assignments"].loc[0, "arm"] = "B"
    for check in (verify_handoff_receipt, lambda **kw: compare_handoff_receipt(roster(), **kw)):
        with pytest.raises(AssignmentError) as caught:
            check(**receipt)
        assert caught.value.diagnostics == {"source": "assignment_log"}


@pytest.mark.parametrize("field", ["protocol_sha256", "receipt_sha256", "report"])
def test_bad_evidence_precedes_any_roster_claim(receipt, field):
    receipt[field] = dict(receipt["report"], summary="changed") if field == "report" else "0" * 64
    receipt["assignments"] = pd.concat([receipt["assignments"]] * 2)
    with pytest.raises(ValueError) as caught:
        verify_handoff_receipt(**receipt)
    assert not isinstance(caught.value, AssignmentError)


@pytest.mark.parametrize("reverse", [False, True])
def test_mixed_defects_are_complete_and_order_invariant(receipt, reverse, monkeypatch):
    frame = mixed().iloc[::-1 if reverse else 1]
    original = frame.copy()
    fail = lambda *a, **k: pytest.fail("No estimator or outcome comparison on a rejected delivery")
    monkeypatch.setattr(protocol, "review", fail)
    monkeypatch.setattr(protocol, "_outcome_value", fail)
    with pytest.raises(AssignmentError) as error:
        compare_handoff_receipt(frame, **receipt)
    assert isinstance(error.value, ValueError)
    assert error.value.diagnostics == dict(source="replacement", **COUNTS)
    assert "private-account" not in str(error.value)
    assert "1 ID with conflicting arm labels" in str(error.value)
    assert "4 missing units" in str(error.value)
    assert error.value.as_invalid().keys() == {"status", "summary", "diagnostics"}
    report = review_registered_experiment(frame, **setup_review())
    assert report["diagnostics"] == dict(source="export", **COUNTS)
    assert "estimate" not in report and "handoff" not in report
    for view in (str(report), report._repr_html_(), json.dumps(report)):
        assert "private-account" not in view and "2 duplicate IDs" in view
    assert "No effect estimated. No receipt issued." in report._repr_html_()
    assert "Try running" not in report._repr_html_()
    with pytest.raises(AssignmentError) as failure:
        review_registered_handoff(frame, **setup_review())
    assert failure.value.diagnostics == report["diagnostics"]
    pd.testing.assert_frame_equal(frame, original)


@pytest.mark.parametrize("source", ["original", "replacement"])
def test_direct_comparison_names_first_bad_export(source):
    args = setup_review()
    args.pop("snapshot")
    frames = [roster(), roster()]
    frames[int(source == "replacement")] = mixed()
    with pytest.raises(AssignmentError) as caught:
        compare_registered_exports(*frames, **args)
    assert caught.value.diagnostics == dict(source=source, **COUNTS)


def test_wrong_arm_is_counted_by_unit_not_by_row(receipt):
    frame = roster()
    frame.loc[[0, 1], "arm"] = ["B", "A"]
    with pytest.raises(AssignmentError) as error:
        compare_handoff_receipt(frame, **receipt)
    counts = dict(source="replacement", missing_units=0, unexpected_units=0, wrong_arm=2,
                  conflicting_arms=0, duplicate_units=0, duplicate_rows=0)
    assert error.value.diagnostics == counts
    repeated = pd.concat([frame, frame.iloc[:1], frame.iloc[:1]])
    with pytest.raises(AssignmentError) as error:
        compare_handoff_receipt(repeated, **receipt)
    assert error.value.diagnostics == dict(counts, duplicate_units=1, duplicate_rows=2)
    assert compare_handoff_receipt(roster(), **receipt)["status"] == "same"


def test_repeated_unexpected_id_is_not_a_wrongly_assigned_unit(receipt):
    frame = roster()
    frame.loc[[0, 1], "id"] = "outside"
    with pytest.raises(AssignmentError) as error:
        compare_handoff_receipt(frame, **receipt)
    assert error.value.diagnostics == dict(source="replacement", missing_units=2, unexpected_units=1,
                                           wrong_arm=0, conflicting_arms=1, duplicate_units=1, duplicate_rows=1)


def test_log_faults_do_not_attribute_changes_to_the_delivery(receipt):
    log = receipt["assignments"].copy()
    log.loc[0, "arm"] = "B"
    with pytest.raises(AssignmentError) as error:
        compare_handoff_receipt(mixed(), **dict(receipt, assignments=log))
    assert error.value.diagnostics == {"source": "assignment_log"}
    blocked = review_registered_experiment(roster(), **dict(setup_review(), assignments=log))
    audit = blocked["evidence"]["reconciliation"]
    assert audit["counts_scope"] == "supplied_tables_only" and audit["wrong_arm"] == 1
    assert "unverified" in blocked._repr_html_() and "estimate" not in blocked
    assert "1 assigned to a different arm" not in blocked._repr_html_()
    log.loc[2, "id"] = "0000"
    with pytest.raises(AssignmentError) as error:
        compare_handoff_receipt(mixed(), **dict(receipt, assignments=log))
    assert error.value.diagnostics == dict(source="assignment_log", duplicate_units=1,
                                           duplicate_rows=1, conflicting_arms=1)


@pytest.mark.parametrize("bad_pin", ["receipt_sha256", "protocol_sha256"])
def test_never_diagnose_before_authentication(receipt, bad_pin):
    with pytest.raises(ValueError) as error:
        compare_handoff_receipt(mixed(), **dict(receipt, **{bad_pin: "f"*64}))
    assert not isinstance(error.value, AssignmentError)


def test_malformed_input_does_not_get_partial_counts(receipt):
    frame = mixed().reset_index(drop=True)
    frame.loc[len(frame) - 1, "id"] = " private-account "
    with pytest.raises(AssignmentError) as error:
        compare_handoff_receipt(frame, **receipt)
    assert error.value.diagnostics == {"source": "replacement"}
    assert "private-account" not in str(error.value)


def test_cli_rejects_bad_exports_without_leaks_or_receipt_claims(receipt, tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    log = receipt["assignments"]
    log.to_csv("log.csv", index=False)
    roster().to_csv("old.csv", index=False)
    mixed().to_csv("bad.csv", index=False)
    (tmp_path / "saved.json").write_text(json.dumps(receipt["report"]))
    (tmp_path / "plan.json").write_text(json.dumps(receipt["report"]["protocol"]))
    base = ["--assignments", "log.csv", "--protocol-sha256", receipt["protocol_sha256"]]
    check = ["--compare-receipt", "saved.json", "--receipt-sha256", receipt["receipt_sha256"]]
    for frame, rest, source in [
        ("bad.csv", check, "replacement"),
        ("bad.csv", ["--protocol", "plan.json", "--compare", "old.csv"], "replacement"),
        ("old.csv", ["--protocol", "plan.json", "--compare", "bad.csv"], "original"),
    ]:
        assert main([frame, *base, *rest]) == 2
        output = capsys.readouterr()
        result = json.loads(output.out)
        assert not output.err and result["status"] == "invalid"
        assert set(result) == {"status", "diagnostics", "summary"}
        assert result["diagnostics"] == dict(source=source, **COUNTS)
        assert "private-account" not in output.out and "bad.csv" not in output.out
    assert main(["bad.csv", *base, *check[:-1], "0"*64]) == 2
    assert "diagnostics" not in json.loads(capsys.readouterr().out)
    with pytest.raises(SystemExit, match="2"):
        main(["bad.csv", *base, "--protocol", "plan.json", "--snapshot", "v2", "--json", "out.json"])
    assert "4 missing units" in capsys.readouterr().err and not (tmp_path / "out.json").exists()
    roster().iloc[1:].to_csv("short.csv", index=False)
    assert main(["short.csv", *base, "--check", "saved.json"]) == 3
    assert "1 missing" in capsys.readouterr().err
