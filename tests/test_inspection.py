"""The inspection surface must agree with the original calculations and keep holds intact."""
from copy import deepcopy
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from scipy import stats

import ds_workbench as ds
from ds_workbench import inspection
from tests.test_assignment_diagnostics import mixed
from tests.test_notebook import DESIGN, roster


def test_inspection_notebook_replays_without_inputs(tmp_path, monkeypatch):
    notebook = Path(__file__).parents[1]/"examples/inspect_checks.ipynb"
    monkeypatch.chdir(tmp_path)
    state = {}
    for cell in json.loads(notebook.read_bytes())["cells"]:
        if cell["cell_type"] == "code":
            exec(compile("".join(cell["source"]), cell["id"], "exec"), state)
    assert state["scenarios"].clears_net_floor.tolist() == [True, False]
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("topic", ["quality", "join", "leakage", "roster", "delivery", "review", "snapshot"])
def test_preview_is_live_and_writes_nothing(topic, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert "preview" in dir(ds) and "preview" in str(ds.start())
    assert topic in str(ds.preview())
    sample = ds.preview(topic)
    assert not sample.table.empty and "Synthetic" in repr(sample)
    assert "How was this calculated?" in sample._repr_html_()
    assert "<script" not in sample._repr_html_()
    compile(sample.code, "<template>", "exec")
    table = sample.explain()
    assert table.index.is_unique and list(table.columns) == ["value", "rule"]
    original = table.iloc[0, 0]
    table.iloc[0, 0] = "modified locally"
    assert sample.explain().iloc[0, 0] == original
    with pytest.raises(ValueError, match="Choose"):
        ds.preview("unknown")
    assert not list(tmp_path.iterdir())


def test_overlap_is_a_union_and_unexpected_repeats_are_not_assigned():
    frame = mixed()
    extra = frame.loc[frame.id == "private-account"].assign(arm="A")
    frame = pd.concat([frame, extra])
    audit = ds.audit_roster(frame, roster()[["id", "arm"]], unit="id", treatment="arm")
    v = audit.explain().value
    assert v.row_balance == v.rows == len(frame)
    assert v.repeated == 2 and v.extra_rows == 4 and v.conflicting_arms == 2
    assert v.overlap == 1 and v.affected == 7 and v.unexpected == 1
    assert v.affected == v.missing + v.repeated + v.wrong_arm - v.overlap
    assert audit.table.loc["A", "overlap"] == audit.table.loc["A", "conflicting_arms"] == 1
    assert audit.unexpected_conflicts == v.unexpected_conflicts == v.unexpected_extra_rows == 1
    assert audit.unexpected_units == 1
    assert audit.table.extra_rows.sum() + v.unexpected_extra_rows == v.extra_rows
    assert "overlap" not in audit.to_dict()["by_arm"][0]
    pd.testing.assert_frame_equal(
        audit.table, ds.audit_roster(frame.iloc[::-1], roster()[["id", "arm"]], unit="id", treatment="arm").table)
    assert "private-account" not in audit._repr_html_() + v.to_string()
    assert not v.matches


def test_timing_is_exclusive_under_malformed_labels_and_midnight_offsets(tmp_path):
    log = roster()[["id", "arm"]].assign(assigned_at=pd.Timestamp("2026-03-08T01:00-05:00"))
    delivery = ds.check_delivery(roster().drop(columns="arm"), log, unit="id", treatment="arm",
                                 window_days=1, lag_days=1, as_of="2026-03-10T02:00-04:00",
                                 complete_through="2026-03-09T06:00Z")
    v = delivery.explain().value
    assert v.lag_cutoff == v.mature_through == v.required_through == "2026-03-09T06:00:00Z"
    assert v.affected is None and v.covered == 200 and v.status == "rejected"
    assert "overlap" not in delivery.table and delivery.eligible_through == delivery.required_through
    assert v.open + v.both + v.source_only + v.lag_only + v.covered == v.assigned
    delivery.export(tmp_path/"delivery.json")
    assert "rule" not in (tmp_path/"delivery.json").read_text()


@pytest.mark.parametrize("override", [None, dict(reason="manual", action="internal")])
def test_verified_arithmetic_uses_exact_intermediates_and_preserves_receipt(tmp_path, override):
    log = roster()[["id", "arm"]]
    amount = np.arange(200) % 17 / 8 + (log.arm == "B").astype(float) * .125
    design = dict(DESIGN, outcome="amount", outcome_type="continuous", minimum_effect=.05)
    root, path = tmp_path/"records", tmp_path/"shared.json"
    trial = ds.plan(log, records=root, **design)
    review = trial.review(log.assign(amount=amount), snapshot="close", override=override)
    review.export(path)
    original = path.read_bytes()
    saved = ds.open_handoff(path, assignments=log, records=root)
    expected = stats.ttest_ind(amount[log.arm == "B"], amount[log.arm == "A"], equal_var=False)
    for result in (review, saved):
        v = result.explain().value
        assert v.arithmetic_matches and v.treated_term + v.control_term == pytest.approx(v.se**2)
        assert v.effect == result.report["estimate"]["effect"]
        assert v.statistic == pytest.approx(expected.statistic)
        assert v.df == pytest.approx(expected.df)
        assert v.margin == pytest.approx(v.critical*v.se)
        assert v.ci_low == pytest.approx(expected.confidence_interval().low)
        assert v.ci_high == pytest.approx(expected.confidence_interval().high)
        assert "How was this calculated?" in result._repr_html_()
        assert result.table.value.treated == "B" and result.table.value.control == "A"
        assert result.table.value.critical == v.critical
        assert result.table.value.decision_use == v.decision_use
        if override:
            assert v.override == "Hold" and v.decision_use != "review_only"
            assert result.table.value.override == "Hold"
            with pytest.raises(ValueError):
                result.after_cost(.2)
        else:
            cost = result.after_cost(.2)
            steps = cost.explain().value
            assert steps.net_ci_low == steps.gross_ci_low - .2
            assert steps.net_effect == cost["net"]["effect"]
            assert cost.table.value.net_ci_low == steps.net_ci_low
            assert "net_ci_high" in cost._repr_html_()
    assert not hasattr(review, "checks")
    scope = saved.checks.value
    assert scope.plan == scope.report == scope.receipt == scope.ledger == scope.arithmetic == "Matched"
    assert scope.source_outcomes == "Unchecked" and scope.decision_use == v.decision_use
    assert path.read_bytes() == original and saved.report == json.loads(original)
    old = deepcopy(saved.report)
    old["arm_summaries"]["control"]["count"] -= 1
    rejected = inspection.review(old)
    assert not rejected.value.arithmetic_matches and "ci_low" not in rejected.index
    assert inspection.review_table(rejected).value.stop == "Hold"
    # Corrupt the captured ledger. No success summary may survive a failed recheck.
    saved._log.iloc[0, 0] = "unknown"
    for key in ["checks", "table"]:
        with pytest.raises(ValueError):
            getattr(saved, key)


def test_binary_explanation_keeps_units_and_test_separate_and_escapes_text(tmp_path):
    df = roster().replace({"arm": {"A": "<img src=x>"}})
    log = df[["id", "arm"]]
    review = ds.plan(log, records=tmp_path/"records", **DESIGN).review(df, snapshot="close")
    table = review.explain()
    assert table.value.percentage_points == 100 * table.value.effect
    assert "Fisher" in table.loc["p_value", "rule"]
    assert table.value.method == "Newcombe-Wilson" and "critical" not in table.index
    v = table.value
    assert v.ci_low == pytest.approx(v.effect - np.hypot(v.mean_treated-v.treated_low, v.control_high-v.mean_control))
    assert v.ci_high == pytest.approx(v.effect + np.hypot(v.treated_high-v.mean_treated, v.mean_control-v.control_low))
    mismatch = review.report
    mismatch["estimate"]["ci_low"] += .01
    assert inspection.review_table(inspection.review(mismatch)).value.stop == "Hold"
    review.export(tmp_path/"binary.json")
    saved = ds.open_handoff(tmp_path/"binary.json", records=tmp_path/"records", assignments=log)
    assert saved.checks.value.arithmetic == "Unavailable"
    html = review._repr_html_()
    assert "<img src=x>" not in html and "&lt;img src=x&gt;" in html


def test_blocked_inputs_and_missing_records_have_no_invented_numbers(tmp_path):
    df = roster()
    log = df[["id", "arm"]]
    trial = ds.plan(log, records=tmp_path/"records", **DESIGN)
    for frame in (df.iloc[1:], mixed(), df.assign(conversion=np.nan)):
        review = trial.review(frame, snapshot="incomplete")
        steps = review.explain()
        assert "stop" in steps.index and "effect" not in steps.index
        assert review.table.value.stop == "No estimate"
    check = ds.verify_snapshot(df, log, record=tmp_path/"absent.json", errors="report")
    values = check.explain().value
    assert values.status == "unverified" and values.outcomes_changed is None
    assert values.order_changed is None and "Unknown" in check._repr_html_()
    assert check.table.value.outcomes_changed is None


@pytest.mark.parametrize("topic", ["roster", "delivery"])
def test_preview_matches_the_actual_result_accessor(topic):
    log = pd.DataFrame(dict(id=range(6), arm=["A", "B"] * 3))
    frame = log.iloc[[0, 0, 2, 3, 4, 5]].copy()
    frame.iloc[1, 1] = "B"
    if topic == "roster":
        result = ds.audit_roster(frame, log, unit="id", treatment="arm")
    else:
        log["assigned_at"] = pd.to_datetime(["2026-04-01", "2026-04-03", "2026-04-04"] * 2, utc=True)
        result = ds.check_delivery(frame, log, unit="id", treatment="arm", window_days=7, lag_days=2,
                                   as_of="2026-04-10T12:00Z", complete_through="2026-04-09T12:00Z")
        assert result.eligible_through == pd.Timestamp("2026-04-08T12:00Z")
        assert result.table.assigned.sum() == 6 and result.table.covered.sum() == 2
    example = ds.preview(topic)
    assert ".table" in example.code and "Repeated and wrong" in result._repr_html_()
    pd.testing.assert_frame_equal(example.table, result.table)
    detached = result.table
    detached.loc["A", "overlap"] = 0
    assert result.table.loc["A", "overlap"] == 1


def test_identical_repeated_wrong_labels_do_not_make_a_label_conflict():
    log = pd.DataFrame(dict(id=[1, 2], arm=["a", "b"]))
    frame = pd.DataFrame(dict(id=[1, 1, 1, 2], arm=["b"] * 4))
    result = ds.audit_roster(frame, log, unit="id", treatment="arm")
    assert result.table.loc["a", "overlap"] == 1
    assert result.table.loc["a", "extra_rows"] == 2
    assert not result.table.conflicting_arms.any() and result.unexpected_conflicts == 0
