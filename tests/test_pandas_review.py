"""A saved review must carry the complete policy, never a previous decision."""
import json
from pathlib import Path
import shutil

import pandas as pd
import pytest

import ds_workbench as ds


def inputs():
    schedule = pd.DataFrame(dict(shop=["003", "3", "NA", "4"], offer=["A", "B", "A", "B"],
                                 assigned_at=pd.Timestamp("2026-03-01T10:00Z"))).set_index("shop")
    latest = pd.DataFrame(dict(shop=["3", "NA", "4", "003"], arm=["B", "A", "B", "A"],
                               cents=[17803, -100, 3710, 100])).set_index("shop")
    records = pd.DataFrame(dict(owner=["signed", "signed"], finance=["pending", "approved"],
                                through=pd.Timestamp("2026-03-06T10:00Z"),
                                extracted=pd.Timestamp("2026-03-07T10:00Z")), index=["latest", "draft"])
    return {"draft": latest.copy(), "latest": latest}, schedule, records


def weekly():
    check = ds.checks(unit="shop", treatment="arm", assigned_treatment="offer",
                      window_days=5, lag_days=1, required="owner")
    return check.review(approvals={"owner": "signed", "finance": "approved"}, sum_by_arm="cents")


def test_only_selected_version_supplies_totals_and_nothing_is_carried(tmp_path):
    files, log, records = inputs()
    before = weekly()(files, log, records, current="latest")
    assert before["draft"].passed and not before.passed
    assert before.blockers == ("finance",) and before.totals is None
    with pytest.raises(ValueError, match="passed"):
        bool(before)
    assert before.table["required.finance"].tolist() == [True, False]
    assert before.details.loc["draft", "required_through"] == pd.Timestamp("2026-03-06T10:00Z")
    assert before.by_arm.loc[("latest", "A"), "covered"] == 2
    path = before.review.save(tmp_path/"original.json")
    assert before.review.save(path) == path
    assert not any(token in path.read_text() for token in
                   ("2026", "17803", "pending", "draft", "latest", "003", "passed", "totals"))
    pin = before.review.sha256
    other = tmp_path/"elsewhere"
    other.mkdir()
    new_path = shutil.copyfile(path, other/"settings.json")
    path.unlink()
    portable = ds.open_review(new_path, expected_sha256=pin)
    assert portable == weekly()
    records.loc["latest", "finance"] = "approved"
    files["draft"] = files["draft"].drop(columns="cents")
    files["latest"].loc["003", "cents"] += 30
    after = portable(files, log, records, current="latest")
    assert after.passed and after.totals == {"A": 30, "B": 21513}
    assert not before.passed and before.totals is None
    after.totals["A"] = 0
    edited = after.table
    edited.loc["latest", "passed"] = False
    assert after.totals["A"] == 30 and after.passed and after.table.loc["latest", "passed"]
    assert "report.by_arm" in str(after)
    assert "Reuse without this notebook" in after._repr_html_()


def test_three_versions_changed_policy_and_schedule(tmp_path):
    files, log, records = inputs()
    records.loc["latest", "finance"] = "approved"
    records["risk"] = "clear"
    records.loc["candidate"] = records.loc["latest"]
    records.loc["candidate", "risk"] = "Clear"
    files["candidate"] = files["latest"].copy()
    new = weekly().replace(approvals={"risk": "clear"}, window_days=6, lag_days=0,
                           extracted="now", through="cutoff", unit="site")
    assert new.checks.required == ("owner", "finance", "risk")
    assert weekly().checks.required == ("owner", "finance")
    records = records.rename(columns={"extracted": "now", "through": "cutoff"})
    versions = {k: v.rename_axis("site") for k, v in files.items()}
    plan = ds.open_review(new.save(tmp_path/"new.json"))
    assert plan == new
    run = plan(versions, log.rename_axis("site"), records, current="candidate")
    assert run.blockers == ("source_only", "risk") and run.totals is None
    assert run.details.loc["candidate", "source_only"] == 4
    records["cutoff"] = records["now"]
    records.loc["candidate", "risk"] = "clear"
    assert plan(versions, log.rename_axis("site"), records, current="candidate").passed
    new.approvals.clear()
    assert new.approvals["owner"] == "signed"
    with pytest.raises(ValueError, match="remove"):
        new.replace(required=())
    with pytest.raises(ValueError, match="separate"):
        new.replace(extracted="cutoff")
    with pytest.raises(FileExistsError):
        weekly().save(tmp_path/"new.json")


@pytest.mark.parametrize("value", [None, pd.NA, False, True, 1, "approved ", "Approved", "", "pending"])
def test_missing_or_inexact_approval_never_releases(value):
    files, log, records = inputs()
    records["finance"] = records.finance.astype(object)
    records.at["latest", "finance"] = value
    bad = weekly()(files, log, records, current="latest")
    assert bad.blockers == ("finance",) and bad.totals is None


def test_metric_status_distinguishes_eligible_totals_from_a_passing_roster():
    files, log, records = inputs()
    files["draft"]["cents"] = float("nan")
    review = weekly()
    held = review(files, log, records, current="latest")
    assert held.table["metric_status"].tolist() == ["unchecked", "unchecked"]
    assert held.totals is None
    records.loc["latest", "finance"] = "approved"
    report = review(files, log, records, current="latest")
    assert report.table["passed"].tolist() == [True, True]
    assert report.table["metric_status"].to_dict() == {"draft": "unchecked", "latest": "complete"}
    pd.testing.assert_series_equal(report.details.metric_status, report.table.metric_status)
    for view in (str(report), report._repr_html_()):
        assert "unchecked" in view and "complete" in view and "roster" in view
    with pytest.raises(ValueError, match="cents"):
        review(files, log, records, current="draft")
    plain = review.replace(sum_by_arm=None)(files, log, records, current="draft")
    assert plain.table.metric_status.tolist() == ["not requested", "not requested"]
    assert plain.passed and plain.totals is None


@pytest.mark.parametrize("value", [None, pd.NA, float("nan"), "pending", "rejected", "approved ", ""])
def test_approval_report_explains_the_hold_and_keeps_a_snapshot(value, tmp_path):
    files, log, records = inputs()
    records["finance"] = records.finance.astype(object)
    records.at["latest", "finance"] = value
    report = weekly()(files, log, records, current="latest")
    assert not report.passed and report.totals is None
    observed = None if pd.isna(value) else value
    evidence = report.approvals
    assert evidence.loc[("latest", "finance")].tolist() == ["approved", observed, False]
    assert evidence.loc[("draft", "finance")].tolist() == ["approved", "approved", True]
    records.at["latest", "finance"] = "approved"
    evidence.at[("latest", "finance"), "observed"] = "approved"
    assert report.approvals.at[("latest", "finance"), "observed"] == observed
    expected = "missing" if observed is None else repr(observed)
    assert f"finance requires 'approved', observed {expected}" in str(report).splitlines()[0]
    for display in (str(report), report._repr_html_()):
        assert "required" in display and "observed" in display and "approved" in display
        assert expected in display
    assert report.review.save(tmp_path/"rules.json").read_bytes() == weekly().save(tmp_path/"other.json").read_bytes()


def test_approval_report_only_displays_requested_fields_and_escapes_values():
    files, log, records = inputs()
    records.at["latest", "finance"] = "<img src=x>"
    records["notes"] = "sensitive"
    report = weekly()(files, log, records, current="latest")
    html = report._repr_html_()
    assert "<img" not in html and "&lt;img" in html
    assert "sensitive" not in html + str(report)
    bare = ds.checks(unit="shop", treatment="arm", assigned_treatment="offer").review()
    simple = bare(files, log, records, current="latest")
    assert simple.approvals.empty and "sensitive" not in simple._repr_html_()


def test_change_one_fact_at_a_time():
    files, log, records = inputs()
    records.loc["latest", "finance"] = "approved"
    files["latest"] = files["latest"].rename(index={"003": "3", "3": "003"})
    swapped = weekly()(files, log, records, current="latest")
    assert swapped.blockers == ("wrong_arm",) and swapped.totals is None
    assert swapped.table.loc["latest", "affected"] == 2
    files["latest"] = files["draft"].copy()
    for field, reason in (("through", "source_only"), ("extracted", "lag_only")):
        early = records.copy()
        early.loc["latest", field] -= pd.Timedelta(seconds=1)
        result = weekly()(files, log, early, current="latest")
        assert result.blockers == (reason,) and result.totals is None
    untimed = weekly().replace(window_days=None, lag_days=None, sum_by_arm=None)
    passed = untimed(files, log, records[["owner", "finance"]], current="latest")
    assert passed.passed and passed.totals is None and "Timing unchecked" in str(passed)


def test_refuse_ambiguous_register_and_guessed_current():
    files, log, records = inputs()
    for bad in [records.iloc[1:], records.rename(index={"latest": "LATEST"}), pd.concat([records, records]),
                pd.concat([records, records], axis=1), records.drop(columns="owner"),
                records.rename(index={"latest": "another"}), records.reset_index()]:
        with pytest.raises(ValueError, match="records|columns"):
            weekly()(files, log, bad, current="latest")
    with pytest.raises(TypeError):
        weekly()(files, log, records)
    with pytest.raises(ValueError, match="current"):
        weekly()(files, log, records, current="old")
    with pytest.raises(ValueError, match="mapping"):
        weekly()({}, log, records, current="latest")
    with pytest.raises(ValueError, match="owner"):
        weekly().checks.review(approvals={"finance": "yes"})


@pytest.mark.parametrize("value", [pd.NA, 1.0e309, "7", True, float("nan")])
def test_bad_metric_blocked_and_held_file_not_calculated(value):
    files, log, records = inputs()
    files["latest"]["cents"] = value
    assert weekly()(files, log, records, current="latest").totals is None
    records.loc["latest", "finance"] = "approved"
    with pytest.raises(ValueError, match="cents"):
        weekly()(files, log, records, current="latest")


def test_sum_preserves_large_integer_cents_and_float_cancellation():
    files, log, records = inputs()
    records.loc["latest", "finance"] = "approved"
    files["latest"]["cents"] = pd.Series(2**62, index=files["latest"].index, dtype="Int64")
    assert weekly()(files, log, records, current="latest").totals == {"A": 2**63, "B": 2**63}
    files["latest"]["cents"] = [2.5, 1.5, -2.5, 2.125]
    assert weekly()(files, log, records, current="latest").totals == {"A": 3.625, "B": 0.0}


def test_strict_settings_and_optional_independent_pin(tmp_path):
    path = weekly().save(tmp_path/"saved.json")
    with pytest.raises(ValueError, match="SHA-256"):
        ds.open_review(path, expected_sha256=weekly().replace(sum_by_arm="units").sha256)
    unsafe = tmp_path/"link.json"
    unsafe.symlink_to(path)
    with pytest.raises(ValueError):
        ds.open_review(unsafe)
    data = json.loads(path.read_text())
    for bad in [dict(data, code="print(1)"), dict(data, schema="old"), dict(data, approvals={}),
                dict(data, approvals={"owner": True, "finance": "approved"}),
                dict(data, checks=dict(data["checks"], required=["owner"])),
                dict(data, checks={"unit": "shop"}), dict(data, sum_by_arm="arm")]:
        path.write_text(json.dumps(bad))
        with pytest.raises(ValueError):
            ds.open_review(path)
    for raw in ('[]', '{"checks":null,"checks":null}', '{"hello":bad}'):
        path.write_text(raw)
        with pytest.raises(ValueError):
            ds.open_review(path)
    clean = weekly().checks.save(tmp_path/"check.json")
    with pytest.raises(ValueError):
        ds.open_review(clean)


def test_render_does_not_expose_rows_or_execute_names():
    files, log, records = inputs()
    key = "<img src=x>"
    plan = weekly().replace(approvals={key: "approved"})
    records[key] = "approved"
    records = records.rename(index={"latest": key})
    files[key] = files.pop("latest")
    result = plan(files, log, records, current=key)
    html = result._repr_html_() + plan._repr_html_()
    assert "<img" not in html and "&lt;img" in html and "17803" not in html


def test_portable_example_runs_twice(monkeypatch, tmp_path):
    source = Path(__file__).parents[1]/"examples"/"portable_review.ipynb"
    monkeypatch.chdir(tmp_path)
    for _ in range(2):
        state = {}
        for cell in json.loads(source.read_text())["cells"]:
            if cell["cell_type"] == "code":
                exec("".join(cell["source"]), state)
        assert state["report"].blockers == ("finance",)
        assert state["cleared"].totals == {"cash": 600, "wallet": 900}
        assert state["swapped"].blockers == ("wrong_arm",)
        assert list(tmp_path.iterdir()) == [tmp_path/"review.md"]


def test_markdown_is_a_self_contained_settings_file_with_no_evaluation(tmp_path):
    original = weekly()
    md = original.save(tmp_path/"review.md")
    text = md.read_text()
    assert "ds.open_review" in text and "changes_from" in text
    assert "candidate" in text and "17803" not in text and "2026" not in text
    assert ds.open_review(md, expected_sha256=original.sha256) == original
    assert original.save(md) == md
    sentinel = tmp_path/"ran"
    md.write_text(text.replace("import ds_workbench", f"open({str(sentinel)!r},'w')\nimport ds_workbench"))
    with pytest.raises(ValueError, match="unedited"):
        ds.open_review(md)
    assert not sentinel.exists()
    md.write_text(text + "more\n")
    with pytest.raises(ValueError):
        ds.open_review(md)
    md.write_text(text.replace('"approved"', '"pending"'))
    with pytest.raises(ValueError, match="SHA-256"):
        ds.open_review(md, expected_sha256=original.sha256)
    md.write_text(text.replace('"approved"', '"approved", "finance": "approved"'))
    with pytest.raises(ValueError, match="Repeated"):
        ds.open_review(md)


def test_current_file_and_setting_changes_are_explicit():
    review = weekly()
    report = review(*inputs(), current="latest")
    assert report.table["selected"].to_dict() == {"draft": False, "latest": True}
    assert report.table.loc["latest", "earliest_review_at"] == pd.Timestamp("2026-03-07T10:00Z")
    assert review.changes_from(review).empty
    new = review.replace(approvals={"risk": "clear"}, unit="branch", window_days=3, lag_days=2,
                         sum_by_arm="net_cents")
    changes = new.changes_from(review)
    assert changes.loc["approval.risk"].tolist() == ["added", None, "clear"]
    assert changes.loc["unit"].tolist() == ["changed", "shop", "branch"]
    assert changes.loc["lag_days"].tolist() == ["changed", 1, 2]
    assert set(changes.index) == {"approval.risk", "unit", "sum_by_arm", "window_days", "lag_days"}
    assert review.changes_from(new).loc["approval.risk", "change"] == "removed"
    assert review.replace(lag_days=None, window_days=None).changes_from(review).loc["lag_days", "after"] is None
