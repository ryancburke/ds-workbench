"""The short workflow must preserve the evidence, boundaries and errors of the registered review."""
import json
from concurrent.futures import ThreadPoolExecutor

import pandas as pd
import pytest

import ds_workbench as ds
from ds_workbench.cli import main
from tests.test_assignment_diagnostics import COUNTS, mixed
from tests.test_release_guards import PARAMS, roster

DESIGN = dict(PARAMS, experiment_id="growth", assignment_snapshot="locked", outcome_window="one visit")


@pytest.fixture
def prepared(tmp_path):
    log = roster()[["id", "arm"]]
    records, path = tmp_path / "trusted", tmp_path / "send.json"
    trial = ds.plan(log, records=records, **DESIGN)
    return trial, records, path, log


def test_reopen_after_restart_and_cli_replay(tmp_path, capsys):
    frame = roster()
    frame.loc[0, "id"] = "NA"
    frame.loc[1, "id"] = "private-0123"
    log, data = tmp_path/"ledger.csv", tmp_path/"outcomes.csv"
    records, path = tmp_path/"separate"/"design", tmp_path/"review.json"
    frame[["id", "arm"]].to_csv(log, index=False)
    frame.to_csv(data, index=False)
    ds.plan(log, records=records, **DESIGN)
    assert list(records.iterdir()) == [records/"plan.json"]
    result = ds.review(data, assignments=log, records=records, snapshot="cut")
    assert result.can_export
    result.report["verdict"] = "fabricated"
    assert result.report["verdict"] == "valid"
    assert "Handoff saved" in str(result.export(path))
    original = path.read_bytes()
    # Rerun a cell and register the same design with no changes to files.
    ds.plan(log, records=records, **DESIGN).review(data, snapshot="cut").export(path)
    assert path.read_bytes() == original
    assert json.loads(original) == result.report
    independent = json.loads((records/"plan.json").read_text())
    pin = (records/"receipt.sha256").read_text().strip()
    assert pin == ds.receipt_digest(result.report)
    assert pin not in original.decode()
    assert all("private-0123" not in p.read_text() for p in (path, *records.iterdir()))
    saved = ds.open_handoff(path, records=records, assignments=log)
    assert "No outcomes were replayed" in str(saved)
    assert saved.compare(data)["status"] == "same"
    assert "Review reproduced" in str(saved.replay(data))
    assert main([str(data), "--check", str(path), "--assignments", str(log),
                 "--protocol-sha256", independent["protocol_sha256"], "--receipt-sha256", pin]) == 0
    captured = capsys.readouterr()
    assert "Reproduced" in captured.out + captured.err


@pytest.mark.parametrize("reorder,swap,status", [
    (False, False, "same"), (False, True, "values"), (True, False, "order"), (True, True, "values_and_order")])
def test_expired_data_and_unchanged_arm_totals(prepared, reorder, swap, status):
    trial, records, path, log = prepared
    data = roster()
    trial.review(data, snapshot="v1").export(path)
    handoff = ds.open_handoff(path, assignments=log, records=records)
    if swap:
        data.loc[[0, 6], "conversion"] = [1, 0]
    if reorder:
        data = data.iloc[::-1].reset_index(drop=True)
    check = handoff.compare(data)
    assert check["status"] == status
    assert (check["outcomes_changed"], check["order_changed"]) == (swap, reorder)
    assert "No analysis was replayed" in str(check)
    assert "estimate" not in check and "effect" not in check
    assert check._repr_html_()
    if reorder or swap:
        with pytest.raises(ValueError, match="Review differs"):
            handoff.replay(data)


@pytest.mark.parametrize("change", ["receipt", "plan", "report", "assignments", "no receipt", "duplicate key"])
def test_verify_before_disclosure(prepared, change):
    trial, records, path, log = prepared
    trial.review(roster(), snapshot="s").export(path)
    if change == "receipt":
        (records/"receipt.sha256").write_text("a"*64)
    elif change == "plan":
        text = (records/"plan.json").read_text()
        (records/"plan.json").write_text(text.replace("growth", "untrusted-code"))
    elif change == "report":
        path.write_text(path.read_text().replace("growth", "untrusted-code"))
    elif change == "assignments":
        log.loc[0, "arm"] = "B"
    elif change == "no receipt":
        (records/"receipt.sha256").unlink()
    else:
        path.write_text('{"verdict":"untrusted-code",' + path.read_text()[1:])
    with pytest.raises(ValueError) as error:
        ds.open_handoff(path, assignments=log, records=records)
    assert "untrusted-code" not in str(error.value)


@pytest.mark.parametrize("kind", ["mismatch", "duplicates", "missing", "no outcome"])
def test_bad_deliveries_are_actionable_and_cannot_be_exported(prepared, kind):
    trial, records, path, log = prepared
    data = roster()
    if kind == "mismatch":
        data.loc[1, "arm"] = "A"
    elif kind == "duplicates":
        data = mixed()
    elif kind == "missing":
        data["conversion"] = data.conversion.astype(float)
        data.loc[10, "conversion"] = None
    else:
        data = log
    result = trial.review(data, snapshot="test")
    assert not result.can_export and "estimate" not in result.report
    assert "private-account" not in result._repr_html_()
    if kind == "duplicates":
        assert "duplicate" in str(result)
    with pytest.raises(ValueError, match="No handoff"):
        result.export(path)
    assert not path.exists() and not (records/"receipt.sha256").exists()


def test_override_and_hold_survive_handoff(prepared):
    trial, records, path, log = prepared
    result = trial.review(roster(), snapshot="v1", override={"action": "<script>", "reason": "demo"})
    assert "on hold" in str(result) and "<script>" not in result._repr_html_()
    result.export(path)
    saved = ds.open_handoff(path, assignments=log, records=records)
    assert "<script>" not in saved._repr_html_()
    assert "on hold" in str(saved.compare(roster()))
    assert saved.compare(roster())["override_declared"]
    assert "holds" in str(saved.replay(roster()))


def test_never_overwrite_another_plan_or_turn_a_bad_file_into_trusted_evidence(prepared):
    trial, records, path, log = prepared
    result = trial.review(roster(), snapshot="v1")
    with pytest.raises(ValueError, match="different plan"):
        ds.plan(log, records=records, **dict(DESIGN, expected_treated_share=.8))
    with pytest.raises(ValueError, match="outside"):
        result.export(records/"handoff.json")
    path.write_text("someone else's results")
    with pytest.raises(FileExistsError):
        result.export(path)
    assert not (records/"receipt.sha256").exists()
    assert path.read_text() == "someone else's results"
    (records/"receipt.sha256").symlink_to(path)
    with pytest.raises(FileExistsError):
        result.export(path.with_name("another.json"))
    assert path.read_text() == "someone else's results"


def test_competing_exports_preserve_the_first_receipt(prepared):
    trial, records, path, log = prepared
    def send(seq):
        target = path.with_name(f"send-{seq}.json")
        try:
            trial.review(roster(), snapshot=f"s{seq}").export(target)
        except FileExistsError:
            return None
        return target
    with ThreadPoolExecutor(2) as pool:
        sent = [p for p in pool.map(send, [0, 1]) if p]
    assert len(sent) == 1
    assert list(path.parent.glob("send-*.json")) == sent
    assert ds.open_handoff(sent[0], records=records, assignments=log).compare(roster())["status"] == "same"


def test_incomplete_delivery_counts_the_supplied_ledger_once(tmp_path):
    ledger = roster()[["id", "arm"]].assign(assigned_at=["2026-01-0"+str(i)+"T00:00:00Z"
                                                        for i in [1]*100 + [2]*50 + [5]*50])
    params = dict(unit="id", treatment="arm", window_days=7, lag_days=2,
                  as_of="2026-01-10T00:00:00Z", complete_through="2026-01-09T00:00:00Z")
    check = ds.check_delivery(mixed(), assignments=ledger, **params)
    assert check["status"] == "rejected" and check["diagnostics"] == dict(source="export", **COUNTS)
    assert check["covered"] == 100 and check["waiting"] == 100 and check["open"] == check["lagging"] == 50
    assert check["required_through"] == "2026-01-12T00:00:00Z"
    assert check["earliest_review_at"] == "2026-01-14T00:00:00Z"
    assert "private-account" not in str(check) + check._repr_html_()
    assert "estimate" not in check
    # Raw outcomes, even nonnumeric ones, cannot change a descriptive timing check.
    ledger.to_csv(tmp_path/"ledger.csv", index=False)
    mixed().assign(conversion="bad").to_csv(tmp_path/"data.csv", index=False)
    assert ds.check_delivery(tmp_path/"data.csv", assignments=tmp_path/"ledger.csv", **params) == check
    assert ds.check_delivery(roster(), assignments=ledger, **params)["status"] == "waiting"
    later = dict(params, as_of=check["earliest_review_at"], complete_through=check["required_through"])
    assert ds.check_delivery(roster(), assignments=ledger, **later)["status"] == "covered"
    with pytest.raises(ValueError, match="complete beyond"):
        ds.check_delivery(roster(), assignments=ledger, **dict(params, complete_through="2026-01-12T00:00:00Z"))
    with pytest.raises(ds.AssignmentError):
        ds.check_delivery(roster(), assignments=pd.concat([ledger, ledger]), **params)
