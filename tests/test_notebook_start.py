"""The first cell should help without opening outcomes or weakening notebook checks."""
import json

import pandas as pd
import pytest

import ds_workbench as ds
from tests.test_assignment_diagnostics import mixed, COUNTS
from tests.test_notebook import DESIGN
from tests.test_release_guards import roster


def ledger():
    return roster()[["id", "arm"]]


def plan(work, records):
    design = {k: v for k, v in DESIGN.items() if k not in {"unit", "treatment"}}
    return work.plan(records=records, **design)


def test_landing_cell_and_snapshot_are_read_only(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert "start" in dir(ds) and "ds.start()" in ds.__doc__
    assert 'work = ds.start(' in ds.start().code
    assert "DataFrame" in ds.start()._repr_html_()
    log = ledger()
    work = ds.start(log)
    assert all(call in str(work) for call in ("work.plan(", "work.review(", "work.open_handoff("))
    for card in work._actions():
        compile(card.code, "<notebook>", "exec")
    assert "check_delivery" not in dir(work)
    assert not list(tmp_path.iterdir())
    log.loc[0, "id"] = "changed"
    trial = plan(work, "private")
    result = trial.review(roster(), snapshot="s")
    assert result.can_export
    assert result.report == ds.start(ledger()).review(roster(), records="private", snapshot="s").report
    result.export("review.json")
    with pytest.raises(ValueError):
        ds.start(log).open_handoff("review.json", records="private")
    with pytest.raises(ValueError):
        work.open_handoff("review.json", records="lost")
    assert "Review reproduced" in str(work.open_handoff("review.json", records="private").replay(roster()))


def test_binding_custom_columns_displays_no_rows_and_never_uses_order(tmp_path):
    log = ledger().rename(columns={"id": "<unit>", "arm": "group"})[["group", "<unit>"]]
    log.loc[1, "<unit>"] = "NA"
    log.loc[0, "<unit>"] = "private-unit"
    path = tmp_path / "log.csv"
    log.to_csv(path, index=False)
    with pytest.raises(ValueError, match="both log columns"):
        ds.start(path)
    work = ds.start(path, treatment="group", unit="<unit>")
    assert "private-unit" not in str(work) + work._repr_html_()
    assert "&lt;unit&gt;" in work._repr_html_() and "<unit>" not in work._repr_html_()
    trial = plan(work, tmp_path/"records")
    result = trial.review(log.assign(conversion=roster().conversion), snapshot="s")
    assert result.can_export
    assert result.report["protocol"]["treatment"] == "group"
    assert result.report["protocol"]["unit"] == "<unit>"


@pytest.mark.parametrize("kind", ["extra", "one", "bad", "duplicate", "ambiguous", "repeated", "padded"])
def test_will_not_guess_design_or_drop_extra_columns(kind, tmp_path):
    log = ledger()
    bad = {"extra": roster(), "one": log.assign(arm="B"), "bad": log.assign(assigned_at="yesterday"),
           "duplicate": log.rename(columns={"id": "arm"}), "ambiguous": log.rename(columns={"id": "variant"}),
           "repeated": pd.concat([log, log.head(2)]), "padded": log.rename(columns={"id": "user "})}[kind]
    bad.to_csv(tmp_path/"log.csv", index=False)
    for source in (bad, tmp_path/"log.csv"):
        with pytest.raises(ValueError):
            ds.start(source)
    with pytest.raises(ValueError):
        ds.start(log, treatment="wrong", unit="id")
    assert len(list(tmp_path.iterdir())) == 1


def test_timed_actions_follow_the_snapshot_and_do_not_drop_timestamps(tmp_path):
    log = ledger().assign(assigned_at="2026-03-01T00:00:00Z")
    path = tmp_path/"timed.csv"
    log.to_csv(path, index=False)
    work = ds.start(path)
    assert "check_delivery" in dir(work) and "plan" not in dir(work)
    assert "work.check_delivery(" in str(work)
    assert "work.review(" not in str(work)
    params = dict(window_days=7, lag_days=1, as_of="2026-03-09T00:00:00Z",
                  complete_through="2026-03-08T00:00:00Z")
    audit = work.check_delivery(mixed(), **params)
    assert audit == ds.check_delivery(mixed(), assignments=log, unit="id", treatment="arm", **params)
    assert audit["status"] == "rejected" and "estimate" not in audit
    assert all(audit["diagnostics"][k] == v for k, v in COUNTS.items())
    assert "delivery.export" in str(audit)
    assert work.check_delivery(roster(), **params)["status"] == "covered"


def test_changes_by_arm_are_optional_exact_and_do_not_imply_history(tmp_path):
    log = ledger()
    records, shared = tmp_path/"protected", tmp_path/"report.json"
    work = ds.start(log)
    data = log.assign(amount="1.50")
    data.loc[0, "amount"] = "1.5000000000000000000001"
    data.loc[2:17, "amount"] = "2"
    design = dict(DESIGN, outcome_type="continuous", outcome="amount")
    ds.plan(log, records=records, **design).review(data, snapshot="s").export(shared)
    saved = work.open_handoff(shared, records=records)
    other = data.copy()
    other.loc[0, "amount"] = "1.50"
    assert "by_arm" not in saved.compare_pair(data, other)
    both = saved.compare_pair(other, data.iloc[::-1], by_arm=True)
    assert both["by_arm"] == [{"arm": "A", "changed_outcomes": 1, "n": 100},
                              {"arm": "B", "changed_outcomes": 0, "n": 100}]
    assert "A 1 of 100" in both._repr_html_()
    assert "0000" not in json.dumps(both["by_arm"])
    assert saved.compare_pair(other, other, by_arm=True)["differing_from_original"] == dict(first=None, second=None)
    with pytest.raises(ValueError):
        saved.compare_pair(data, other, by_arm="false")
    with pytest.raises(ds.AssignmentError):
        saved.compare_pair(data, other.iloc[1:], by_arm=True)


def test_package_help_never_needs_assistant_extras():
    import subprocess
    import sys

    code = """
import sys
import pydoc
import ds_workbench as ds
sys.modules["dotenv"] = None
sys.modules["anthropic"] = None
sys.modules["cryptography"] = None
help_text = pydoc.render_doc(ds, renderer=pydoc.plaintext)
assert 'ds.start()' in help_text and 'check_delivery' in help_text
assert 'config' not in sys.modules and 'skills.models' not in sys.modules
assert 'causal_inference' in ds.__all__
"""
    subprocess.run([sys.executable, "-B", "-c", code], check=True)


def test_first_list_groups_expert_calls_without_changing_imports():
    import pydoc
    from ds_workbench import compare_registered_exports, register_experiment, review_update

    assert dir(ds) == ["advanced", "audit_roster", "check_delivery", "check_join", "check_leakage",
                       "check_quality", "checks", "compare_pair", "open_checks", "open_handoff",
                       "open_review", "plan", "preview", "require_roster", "review", "save_snapshot", "start", "verify_snapshot"]
    assert ds.advanced.register_experiment is register_experiment
    assert ds.advanced.review_update is review_update
    assert ds.advanced.compare_registered_exports is compare_registered_exports
    assert "register_trust" in dir(ds.advanced)
    assert "data_quality" in ds.advanced.skill_names
    assert "recalculate()" in pydoc.render_doc(ds, renderer=pydoc.plaintext)
    assert "compare_pair" in str(ds.start()) and "check_delivery" in str(ds.start())


def test_optional_redistribution_is_exact_and_preserves_original_limits(tmp_path):
    from decimal import Decimal, localcontext

    records, shared = tmp_path/"records", tmp_path/"shared.json"
    values = ledger().assign(amount=["1.0020000000000000000001", "5.2", "2.00", "6.4"]*50)
    design = dict(DESIGN, outcome_type="continuous", outcome="amount")
    trial = ds.plan(ledger(), records=records, **design)
    trial.review(values, snapshot="cut", override={"action": "check", "reason": "review"}).export(shared)
    other = values.copy()
    other.loc[[0, 2], "amount"] = values.loc[[2, 0], "amount"].tolist()
    other.loc[1, "amount"] = "5.1"
    params = dict(report=shared, assignments=ledger(), records=records)
    assert "by_arm" not in ds.compare_pair(values, other, **params)
    with localcontext() as ctx:
        ctx.prec = 3
        pair = ds.compare_pair(values, other, **params, summarize_deltas=True)
        a, b = pair["by_arm"]
        assert a["same_distribution"] and Decimal(a["signed_change"]) == 0
        assert Decimal(a["absolute_change"]) == Decimal("1.9959999999999999999998")
        assert not b["same_distribution"] and b["signed_change"] == "-0.1"
        assert b["absolute_change"] == "0.1"
        assert "on hold" in str(pair)
        assert "same distribution" in pair._repr_html_()
        assert ds.compare_pair(other, values, **params, summarize_deltas=True)["by_arm"][1]["signed_change"] == "0.1"
    with pytest.raises(ValueError):
        ds.compare_pair(values, other, **params, summarize_deltas=1)
    original_receipt = (records/"receipt.sha256").read_bytes()
    (records/"receipt.sha256").unlink()
    with pytest.raises(ValueError, match="independent receipt"):
        ds.compare_pair(other, values, **params)
    assert original_receipt and not (records/"receipt.sha256").exists()


def test_dashboard_row_count_is_not_distinct_population():
    log = ledger().assign(assigned_at="2026-03-01T00:00:00Z")
    work = ds.start(log)
    params = dict(window_days=7, lag_days=1, as_of="2026-03-09T00:00:00Z",
                  complete_through="2026-03-08T00:00:00Z")
    answer = work.check_delivery(mixed(), **params)
    assert answer["rows"] == 200 and answer["distinct"] == 197
    assert "200 rows · 197 distinct IDs · 200 assigned" in str(answer)
    assert work.check_delivery(roster(), **params)["distinct"] == 200
    invalid = work.check_delivery(pd.DataFrame({"no_id": []}), **params)
    assert invalid["distinct"] is None and "unknown" in str(invalid)


def test_known_cost_is_separate_from_threshold_and_shared_report(tmp_path):
    from benchmarks.first_use.cases import shops

    shops(tmp_path)
    work = ds.start(tmp_path/"ledger.csv")
    records, shared = tmp_path/"records", tmp_path/"review.json"
    trial = work.plan(records=records, experiment_id="shops", assignment_snapshot="S1",
                      outcome_window="21 days", outcome="margin_21d", outcome_type="continuous",
                      treated_value="priority", expected_units=1800, expected_treated_share=.5, minimum_effect=3)
    result = trial.review(tmp_path/"settled.csv", snapshot="D21")
    original = result.report
    cost = result.after_cost(1.45)
    assert cost["net"]["effect"] == pytest.approx(2.82362222)
    assert cost["net"]["ci_low"] == pytest.approx(1.23552217)
    assert cost["net"]["ci_high"] == pytest.approx(4.41172227)
    assert cost["gross_arms"]["treated"]["sample_sd"] == pytest.approx(17.851276)
    assert cost["gross_arms"]["treated"]["n"] == 900 and cost["planned_minimum"] == 3
    assert "after_cost" in str(result) and "Net" in cost._repr_html_()
    assert result.report == original
    result.export(shared)
    saved = work.open_handoff(shared, records=records)
    assert saved.after_cost(1.45) == cost and saved.report == original == json.loads(shared.read_text())
    for bad in (-1, float("inf"), float("nan"), True, "1.45", 10**400):
        with pytest.raises(ValueError):
            saved.after_cost(bad)
    held = trial.review(tmp_path/"settled.csv", snapshot="D21", override={"reason":"rerun", "action":"manual"})
    with pytest.raises(ValueError, match="without a hold"):
        held.after_cost(1.45)


def test_no_cost_adjustment_for_binary_and_order_summary_is_specific(tmp_path):
    work = ds.start(ledger())
    records, shared = tmp_path/"r", tmp_path/"send.json"
    result = plan(work, records).review(roster(), snapshot="s")
    with pytest.raises(ValueError, match="continuous"):
        result.after_cost(1)
    result.export(shared)
    pair = ds.compare_pair(roster().iloc[::-1], roster(), report=shared, assignments=ledger(), records=records)
    assert "Only row order differs" in pair["first"]["summary"]
    assert "Reconcile" not in pair["first"]["summary"]
    assert "positions match" in pair["second"]["summary"]


def test_minute_cutoffs_are_explicit_and_never_rounded():
    work = ds.start(ledger().assign(assigned_at="2026-03-01T12:00:00Z"))
    def audit(now):
        return work.check_delivery(roster(), window_days=7, lag_days=1, as_of=now,
                                   complete_through="2026-03-08T12:00Z")
    assert audit("2026-03-09T12:00Z") == audit("2026-03-09T13:00+01:00") == audit("2026-03-09T12:00:00Z")
    assert audit("2026-03-09T11:59:59.999999Z")["waiting"] == 200
    for invalid in ("2026-03-09T12:00", "2026-03-09T12:00:00.1234567Z", "2026-03-09T24:00Z"):
        with pytest.raises(ValueError):
            audit(invalid)
