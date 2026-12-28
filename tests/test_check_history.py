"""Cross-notebook reuse should require only the saved definition and fresh version inputs."""
import json
from pathlib import Path

import pandas as pd
import pytest

import ds_workbench as ds

BASE = 'import ds_workbench as ds\ndaily = ds.checks(unit="shop", treatment="arm", required="owner")'
TIMED = "release = daily.replace(window_days=7, lag_days=2)"


def book(folder, *sources):
    path = folder / "history.ipynb"
    cells = [{"cell_type": "markdown", "source": BASE}]
    for source in sources:
        cells.append({"cell_type": "code", "source": source, "execution_count": 1,
                      "outputs": [{"text": 'private-1234\n' + BASE}]})
    path.write_text(json.dumps({"nbformat": 4, "cells": cells}))
    return path


def test_recover_literal_rules_without_running_notebook_or_reading_output(tmp_path):
    sentinel = tmp_path / "ran"
    path = book(tmp_path, [BASE, "\n", f"open({str(sentinel)!r}, 'w')"], TIMED,
                'stale = {"owner": True}\nnever_run()')
    before = path.read_bytes()
    past = ds.open_checks(path)
    assert not sentinel.exists() and path.read_bytes() == before
    assert past.table.name.tolist() == ["daily", "release"]
    assert past.table.cell.tolist() == [2, 3]
    assert past.use("daily").window_days is None
    assert past.use("release") == past.use(cell=2).replace(window_days=7, lag_days=2)
    assert "private-1234" not in repr(past) + past._repr_html_()
    assert "# check = past.use('release', cell=3)" in repr(past)
    with pytest.raises(ValueError, match="Choose one"):
        past.use()
    edited = past.table
    edited.loc[0, "name"] = "other"
    assert past.table.loc[0, "name"] == "daily"


def test_changes_use_only_current_version(tmp_path):
    original = ds.open_checks(book(tmp_path, BASE))
    check = original.use(unit="outlet", window_days=5, lag_days=1, also_require="finance")
    assert original.use().required == ("owner",)
    assert check.required == ("owner", "finance")
    df = pd.DataFrame(dict(outlet=["003", "3"], arm=["A", "B"])).set_index("outlet")
    log = df.assign(assigned_at=pd.Timestamp("2026-03-01T10:00Z"))
    cutoffs = dict(as_of="2026-03-07T10:00Z", complete_through="2026-03-06T10:00Z")
    with pytest.raises(ValueError, match="cutoffs"):
        check(df, log)
    earlier = check(df, log, **cutoffs, evidence={"owner": True, "finance": True})
    later = check(df, log, **cutoffs, evidence={"owner": True})
    assert earlier.passed and later.blockers == ("finance",)
    assert not check(df, log, **cutoffs, evidence={"finance": True}).passed
    with pytest.raises(ValueError, match="finance missing"):
        df.pipe(check.guard, log, **cutoffs, evidence={"owner": True})
    summary = earlier.compare(later)
    assert summary.loc["required.finance"].tolist() == [True, None]
    assert summary.loc["passed"].tolist() == [True, False]
    assert summary.loc["covered"].tolist() == [2, 2]
    assert summary.loc["blockers", "after"] == ("finance",)
    other = check.replace(window_days=4)(df, log, **cutoffs)
    with pytest.raises(ValueError, match="same check"):
        later.compare(other)
    with pytest.raises(ValueError, match="also_require"):
        original.use(required=())
    with pytest.raises(ValueError):
        original.use(also_require="owner")
    with pytest.raises(ValueError):
        original.use(window_days=5)


def test_compare_surfaces_unreadable_roster_and_does_not_infer_id_equality():
    rule = ds.checks(unit="id", treatment="arm", window_days=2, lag_days=0)
    frame = pd.DataFrame(dict(id=["x", "y"], arm=["A", "B"]))
    log = frame.assign(assigned_at=pd.Timestamp("2026-03-01T10:00Z"))
    now = dict(as_of="2026-03-03T10:00:00Z", complete_through="2026-03-03T10:00:00Z")
    earlier = rule(frame, log, **now)
    unknown = rule(frame.assign(arm=None), log, **now)
    delta = earlier.compare(unknown)
    assert pd.isna(delta.loc["affected", "after"])
    assert delta.loc["affected", "before"] == 0
    assert delta.loc["blockers", "after"] == ("unreadable",)


def test_saved_settings_have_no_rows_deadlines_or_flags(tmp_path):
    frame = pd.DataFrame(dict(id=["private", "other"], arm=["A", "B"]))
    rule = ds.checks(unit="id", treatment="arm", required=["legal", "owner"])
    result = rule(frame, frame, evidence={"legal": True, "owner": False})
    path = result.checks.save(tmp_path/"rules.json")
    assert path == rule.save(path)
    assert not any(v in path.read_text() for v in ("private", "2026", "false", "true", "passed"))
    assert ds.open_checks(path).use() == rule
    assert ds.open_checks(path).use()(frame, frame).blockers == ("legal", "owner")
    with pytest.raises(FileExistsError):
        rule.replace(unit="x").save(path)
    with pytest.raises(ValueError):
        rule.save(tmp_path/"history.ipynb")
    payload = json.loads(path.read_text())
    payload["settings"]["evidence"] = {"owner": True}
    path.write_text(json.dumps(payload))
    with pytest.raises(ValueError):
        ds.open_checks(path)


def test_aliases_html_and_ambiguity(tmp_path):
    source = """from ds_workbench import checks as build
a: object = build(unit='<img src=x>', treatment="arm", required=['owner'])
"""
    path = book(tmp_path, source, "a = a.replace(unit='shop')")
    past = ds.open_checks(path)
    assert "<img" not in past._repr_html_()
    assert "&lt;img" in past._repr_html_()
    assert past.use("a", cell=3).unit == "shop"
    for opts in (dict(name="a"), dict(name="unknown"), dict(cell=True), dict(cell=0)):
        with pytest.raises(ValueError):
            past.use(**opts)
    duplicated = ds.open_checks(book(tmp_path, BASE + "\ndaily = daily.replace(unit='other')"))
    with pytest.raises(ValueError, match="same-cell"):
        duplicated.use("daily", cell=2)
    assert "multiple definitions" in str(duplicated)


@pytest.mark.parametrize("source", [
    "daily = ds.checks(unit=variable, treatment='arm')",
    "daily = ds.checks(**config)",
    "daily = ds.checks(unit='id', treatment='arm', required=read_flags())",
    "daily = ds.checks(unit='id', treatment='arm', treatment='label')",
    "daily = ds.checks(unit='id', treatment='arm', window_days=True, lag_days=0)",
    "ds = something\ndaily = ds.checks(unit='id', treatment='arm')",
    "daily = other.checks(unit='id', treatment='arm')",
    "if condition:\n    daily = ds.checks(unit='id', treatment='arm')",
    "check = ds.open_checks('/not/followed.ipynb').use()",
    "%%bash\nexit 1",
    "",
])
def test_never_infer_a_definition_from_dynamic_cells_or_outputs(tmp_path, source):
    path = book(tmp_path, "import ds_workbench as ds", source)
    with pytest.raises(ValueError, match="check.save"):
        ds.open_checks(path)


def test_ambiguous_source_cannot_auto_pick_an_earlier_rule(tmp_path):
    past = ds.open_checks(book(tmp_path, BASE, "daily = daily.replace(required=policy)", TIMED))
    assert past.skipped_cells == (3,)
    assert past.table.name.tolist() == ["daily"]
    with pytest.raises(ValueError):
        past.use()
    assert past.use(cell=2).required == ("owner",)


@pytest.mark.parametrize("content", ['{"schema":"one","schema":"two"}', '[]', '{}', 'invalid'])
def test_invalid_input_never_treated_as_settings(tmp_path, content):
    path = tmp_path/"rules.json"
    path.write_text(content)
    with pytest.raises(ValueError):
        ds.open_checks(path)


def test_existing_example_is_readable_without_any_new_metadata():
    path = Path(__file__).parents[1]/"examples"/"reusable_checks.ipynb"
    past = ds.open_checks(path)
    assert past.use("check").required == ()
    assert past.use("release").required == ("owner_signoff",)


def test_second_notebook_runs_with_no_previous_kernel(monkeypatch):
    folder = Path(__file__).parents[1]/"examples"
    monkeypatch.chdir(folder)
    state = {}
    for cell in json.loads((folder/"reopen_checks.ipynb").read_text())["cells"]:
        if cell["cell_type"] == "code":
            exec("".join(cell["source"]), state)
    assert state["after"].blockers == ("finance",)
    assert state["check"].required == ("owner_signoff", "finance")
    status = state["status"]
    assert status.index.tolist() == ["draft", "latest"]
    assert status["affected"].tolist() == [2, 0]
    assert status["required.finance"].tolist() == [True, False]
    assert status["passed"].tolist() == [False, False]


def test_add_approval_after_selection_and_recover_edited_definition(tmp_path):
    past = ds.open_checks(book(tmp_path, BASE, 'new = daily.replace(also_require="finance")'))
    rule = past.use("daily")
    expanded = rule.replace(also_require="finance")
    assert expanded == past.use("daily", also_require="finance") == past.use("new")
    assert expanded.required == ("owner", "finance")
    assert rule.required == ("owner",)
    assert expanded.replace(also_require=["legal", "safety"]).required == ("owner", "finance", "legal", "safety")
    assert expanded.replace(required=()).required == ()
    for extra in ("owner", "", None, 1, {"legal": True}):
        with pytest.raises(ValueError):
            rule.replace(also_require=extra)
    with pytest.raises(ValueError, match="Choose"):
        rule.replace(required=(), also_require="finance")
    assert "before.compare(after)" in str(expanded)
    frame = pd.DataFrame(dict(shop=["a", "b"], arm=["A", "B"]))
    result = expanded(frame, frame, evidence={"owner": True})
    assert result.blockers == ("finance",)
    assert "Compare two versions" in result._repr_html_()
