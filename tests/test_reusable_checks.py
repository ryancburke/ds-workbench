"""Exercise repeated checks on real pandas objects and a clean notebook namespace."""
import gc
import json
from pathlib import Path
import weakref

import numpy as np
import pandas as pd
import pytest

import ds_workbench as ds


KEYS = dict(unit="store", treatment="arm", assigned_treatment="offer")
TIME = dict(window_days=1, lag_days=2)
NOW = dict(as_of="2026-03-11T06:00:00Z", complete_through="2026-03-09T06:00:00Z")


@pytest.fixture
def feed():
    frame = pd.DataFrame(dict(store=pd.array(["003", "3", "NA", "S"], dtype="string"),
                              arm=pd.Categorical(["A", "B", "A", "B"]),
                              sales=pd.array([1, 0, 0, None], dtype="Int64")),
                         index=pd.Index([1, 2, 1, 2], name="batch"))
    ledger = frame.set_index("store")[["arm"]].rename(columns={"arm": "offer"})
    ledger["assigned_at"] = pd.Timestamp("2026-03-08T01:00-05:00")
    return frame, ledger


def test_reuse_across_frames_and_adapted_schema(feed):
    frame, ledger = feed
    check = ds.checks(**KEYS)
    result = frame.pipe(check, ledger)
    assert result.passed and not result.blockers and result.checks is check
    assert result.earliest_review_at is result.required_through is result.timing is None
    assert check.guard(frame, ledger.offer) is frame
    pd.testing.assert_frame_equal(frame.pipe(check.guard, ledger), frame)
    counts = result.table
    counts.loc["A", "missing"] = 99
    assert result.roster.missing.sum() == 0
    with pytest.raises(ValueError, match="passed"):
        bool(result)
    with pytest.raises(AttributeError):
        check.unit = "new"
    revised = check.replace(unit="site")
    assert revised(frame.set_index("store").rename_axis("site"), ledger.rename_axis("site")).passed
    assert check.unit == "store"
    assert "Timing unchecked" in str(result) and "Reuse in another notebook" in result._repr_html_()


def test_guard_checks_the_metric_only_when_requested(feed):
    frame, ledger = feed
    check = ds.checks(**KEYS)
    assert check.guard(frame, ledger) is frame
    result = check(frame, ledger)
    assert "Metric unchecked" in str(result) and "Metric unchecked" in result._repr_html_()
    with pytest.raises(ValueError, match="sales"):
        frame.pipe(check.guard, ledger, metric="sales")
    frame["sales"] = frame.sales.fillna(4)
    assert check.guard(frame, ledger, metric="sales") is frame
    totals = frame.pipe(check.guard, ledger, metric="sales").groupby("arm", observed=True).sales.sum()
    assert totals.to_dict() == {"A": 1, "B": 4}
    for metric in ("absent", "store", "arm"):
        with pytest.raises(ValueError, match=metric):
            check.guard(frame, ledger, metric=metric)


@pytest.mark.parametrize("value", [np.nan, np.inf, -np.inf, "3", True, 2j, pd.NA])
def test_metric_guard_stops_on_incomplete_nonfinite_or_nonnumeric_values(feed, value):
    frame, ledger = feed
    frame["sales"] = [1, 2, 3, value]
    with pytest.raises(ValueError, match="sales"):
        ds.checks(**KEYS).guard(frame, ledger, metric="sales")


def test_guard_checks_the_roster_and_evidence_before_a_metric(feed):
    frame, ledger = feed
    check = ds.checks(**KEYS, **TIME, required="finance")
    with pytest.raises(ValueError, match="finance missing"):
        check.guard(frame, ledger, metric="sales", **NOW)
    frame["sales"] = pd.array([1.25, 2.5, 3.75, 4], dtype="Float64")
    assert check.guard(frame, ledger, metric="sales", evidence={"finance": True}, **NOW) is frame
    frame.loc[2, "sales"] = np.inf
    with pytest.raises(ValueError, match="finite"):
        check.guard(frame, ledger, metric="sales", evidence={"finance": True}, **NOW)


def test_never_reuse_the_verdict_or_the_ledger(feed):
    frame, ledger = feed
    check = ds.checks(**KEYS)
    earlier = check(frame, ledger)
    ledger.loc["003", "offer"] = "B"
    with pytest.raises(ValueError, match="wrong labels"):
        frame.pipe(check.guard, ledger)
    frame.iloc[0, 1] = "B"
    assert check(frame, ledger).passed
    frame.iloc[0, 0] = "3"
    assert check(frame, ledger).blockers == ("missing", "repeated")
    assert earlier.passed


def test_definition_and_snapshot_do_not_retain_frames():
    def run():
        frame = pd.DataFrame(dict(store=["a", "b"], arm=["A", "B"]))
        ledger = frame.set_index("store").rename(columns={"arm": "offer"})
        return ds.checks(**KEYS)(frame, ledger), weakref.ref(frame), weakref.ref(ledger)
    result, frame, log = run()
    gc.collect()
    assert result.passed and frame() is log() is None


def test_distinct_affected_ids_and_external_policy_with_timing(feed):
    frame, ledger = feed
    frame.iloc[0, 1] = "B"
    frame.iloc[2, 0] = "003"
    frame.iloc[3, 0] = "extra"
    check = ds.checks(**KEYS, **TIME, required=["quality", "signed"])
    early = dict(as_of="2026-03-10T01:00-04:00", complete_through="2026-03-09T01:00-04:00")
    result = check(frame, ledger, **early, evidence={"quality": False})
    assert result.blockers == ("missing", "repeated", "wrong_arm", "unexpected", "both", "quality", "signed")
    assert result.roster.loc["A"].tolist() == [2, 1, 1, 1, 1, 2]
    assert result.timing.both.sum() == 4 and result.unexpected_count == result.unexpected_units == 1
    view = result._repr_html_()
    assert "Roster by assigned arm" in view and "Follow-up by assigned arm" in view
    assert result.required_through == pd.Timestamp(NOW["complete_through"])
    assert result.earliest_review_at == pd.Timestamp(NOW["as_of"])
    assert "quality failed" in repr(result) and "signed missing" in result._repr_html_()
    assert not result.explain().loc["passed", "value"]
    with pytest.raises(ValueError, match="quality failed"):
        check.guard(frame, ledger, **early, evidence={"quality": False})


def test_each_version_requires_its_own_signoff_and_cutoffs(feed):
    frame, ledger = feed
    names = ["signed"]
    check = ds.checks(**KEYS, **TIME, required=names)
    names.clear()
    approval = {"signed": np.bool_(True)}
    result = check(frame, ledger, **NOW, evidence=approval)
    approval.clear()
    assert result.passed and result.timing.covered.sum() == 4
    for value in (None, {}, {"signed": pd.NA}, {"signed": None}, {"signed": False}):
        assert check(frame, ledger, **NOW, evidence=value).blockers == ("signed",)
    with pytest.raises(ValueError, match="signed missing"):
        frame.pipe(check.guard, ledger, **NOW)
    with pytest.raises(ValueError, match="cutoffs"):
        check(frame, ledger, evidence={"signed": True})
    with pytest.raises(ValueError, match="cutoffs"):
        check(frame, ledger, as_of=NOW["as_of"])
    with pytest.raises(ValueError, match="window_days"):
        ds.checks(**KEYS)(frame, ledger, **NOW)


@pytest.mark.parametrize("bad", [{"signed": "False"}, {"signed": 1}, {"signed": float("nan")},
                                 {"typo": True}, True, ["signed"]])
def test_bad_flags_are_never_truthy(feed, bad):
    with pytest.raises(ValueError):
        ds.checks(**KEYS, required="signed")(*feed, evidence=bad)


@pytest.mark.parametrize("bad", [dict(required="missing"), dict(required=""), dict(required=["a", "a"]),
                                 dict(required="a\nb"), dict(required=None), dict(window_days=1),
                                 dict(lag_days=0), dict(window_days=True, lag_days=1)])
def test_bad_definitions(bad):
    with pytest.raises(ValueError):
        ds.checks(**KEYS, **bad)


def test_portable_definition_and_html(feed):
    frame, log = feed
    label = "a ' <img src=x> \""
    check = ds.checks(**KEYS, **TIME, required=label)
    r = check(frame, log, **NOW, evidence={label: True})
    assert r.code == check.code and all(s not in r.code for s in ("003", "True", "2026", "extract_time"))
    assert "<img" not in check._repr_html_() + r._repr_html_()
    namespace = {}
    exec(r.code, namespace)
    assert namespace["check"] == check
    assert not namespace["check"](frame, log, **NOW).passed
    namespace.update(df=frame, schedule=log, extract_time=NOW["as_of"], source_cutoff=NOW["complete_through"])
    exec(str(r.checks), namespace)
    assert namespace["result"].blockers == (label,)


def test_unreadable_timed_roster_cannot_pass(feed):
    frame, log = feed
    frame.iloc[0, 1] = None
    result = ds.checks(**KEYS, **TIME)(frame, log, **NOW)
    assert result.roster is result.unexpected_units is None
    assert not result.passed and "unreadable" in result.blockers
    assert "unavailable" in result._repr_html_() and result.timing.covered.sum() == 4


def test_existing_results_offer_reuse_without_changing_json(feed):
    roster = ds.audit_roster(*feed, **KEYS)
    timed = ds.check_delivery(*feed, **KEYS, **TIME, **NOW)
    assert roster.checks.replace(**TIME) == timed.checks
    assert roster.checks(*feed).passed and timed.checks(*feed, **NOW).passed
    assert "checks" not in json.loads(json.dumps(roster.to_dict()))
    assert "checks" not in json.loads(json.dumps(timed))


def test_walkthrough():
    notebook = Path(__file__).parents[1]/"examples"/"reusable_checks.ipynb"
    namespace = {}
    for cell in json.loads(notebook.read_text())["cells"]:
        if cell["cell_type"] == "code":
            exec("".join(cell["source"]), namespace)
    assert namespace["unlisted"].unexpected_count == 1
    assert namespace["hold"].blockers == ("owner_signoff",)
    assert namespace["current"].passed
    assert namespace["totals"].to_dict() == {"A": 920, "B": 810}


def test_pandas_walkthrough_can_reuse_guard_after_snapshot(monkeypatch, tmp_path):
    notebook = Path(__file__).parents[1] / "examples" / "pandas_checks.ipynb"
    monkeypatch.chdir(tmp_path)
    namespace = {}
    for cell in json.loads(notebook.read_text())["cells"]:
        if cell["cell_type"] == "code":
            exec(compile("".join(cell["source"]), cell["id"], "exec"), namespace)
    assert namespace["snapshot"].status == "reordered"
    incomplete = namespace["df"].copy()
    incomplete.loc[incomplete["store"] == "A01", "net_cents"] = None
    with pytest.raises(ValueError, match="net_cents"):
        namespace["weekly"](incomplete)
