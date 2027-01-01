"""Public notebook examples and regressions, without credentials or experiment setup."""
import json
from pathlib import Path
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest

import ds_workbench as ds


def test_base_install_and_notebook_discovery():
    subprocess.run([sys.executable, "-B", "-c", """
import sys
import pandas as pd
import ds_workbench as ds
df = pd.DataFrame({"id": range(100), "target": [0, 1] * 50})
for name in ("check_quality", "check_join", "check_leakage"):
    assert name in dir(ds) and name in ds.start().code
for result in (ds.check_quality(df), ds.check_join(df, df, "id"), ds.check_leakage(df, "target")):
    assert "How was this calculated?" in result._repr_html_()
assert not set(sys.modules) & {"config", "skills.models", "anthropic", "dotenv", "databricks_client", "dash"}
"""], check=True)


def test_quality_checks_all_rows_and_composite_key_without_edits():
    df = pd.DataFrame({"shop": [1, 1, 1, 2, None], "day": [1, 1, 2, 1, 2],
                       "amount": [10, 10, np.nan, np.inf, 30], "area": [" A ", " A ", "a", "NA", "B"]})
    before = df.copy()
    report = df.pipe(ds.check_quality, key=["shop", "day"])
    pd.testing.assert_frame_equal(df, before)
    totals = report.explain().value
    assert totals.duplicate_rows == totals.missing_key_rows == totals.duplicate_keys == 1
    assert report.table.loc["area", ["padded", "placeholders", "case_variants"]].tolist() == [2, 1, 1]
    assert report.table.loc["amount", ["missing", "infinite", "missing_pct"]].tolist() == [1, 1, 20.]
    assert "amount" in report.findings["where"].values
    with pytest.raises(ValueError, match="diagnostics"):
        bool(report)
    with pytest.raises(ValueError, match="unknown"):
        ds.check_quality(df, key="unknown")


def test_join_preview_matches_pandas_and_exposes_key_coverage():
    df = pd.DataFrame({"key": [1, None, None, None]})
    check = df.pipe(ds.check_join, df, on="key", how="left")
    assert check.explain().value.result_rows == len(df.merge(df, how="left", on="key")) == 10
    assert check.table.loc["left", "matched"] == 4
    assert "10 pandas rows vs 4 SQL rows" in str(check)
    assert "pandas matches null keys" in str(check)
    sql = ds.check_join(df, df, "key", how="left", semantics="sql")
    assert sql.explain().value.result_rows == 4
    assert sql.table.loc["right", "match_pct"] == 25
    no_match = ds.check_join(df, pd.DataFrame({"key": [2]}), "key", how="left")
    assert "No rows match" in str(no_match)
    assert no_match.explain().value.verdict == "review_needed"
    assert no_match.table.loc["left", "unmatched"] == 4
    partial = ds.check_join(df, df.dropna(), "key", how="left")
    assert partial.table.loc["left", "unmatched"] == 3
    assert partial.explain().value.verdict == "review_needed"
    assert ds.check_join(df.dropna(), df.dropna(), ["key"]).findings.empty


def test_join_warns_on_one_extra_match_even_when_ratio_rounds_to_one():
    df = pd.DataFrame({"id": range(30_000)})
    result = ds.check_join(df, pd.concat([df, df.head(1)]), "id", how="left")
    assert result.explain().value.extra_left_matches == 1
    assert result.explain().value.verdict == "review_needed"
    assert "Extra matches" in str(result)
    right = ds.check_join(pd.DataFrame({"id": [1, 1, 1, 1, 2]}), df.head(2), "id", how="right")
    assert right.explain().value.extra_right_matches == 3
    assert right.explain().value.verdict == "dangerous"
    assert "one_to_many" in str(right)
    with pytest.raises(ValueError, match="reset_index"):
        ds.check_join(df.set_index("id", drop=False), df, "id")
    with pytest.raises(ValueError, match="precision"):
        ds.check_join(pd.DataFrame({"id": [2**53, 2**53 + 1]}), pd.DataFrame({"id": [float(2**53)]}), "id")
    signed = pd.DataFrame({"id": pd.Series([2**60 + 1], dtype="Int64")})
    unsigned = pd.DataFrame({"id": pd.Series([2**60], dtype="UInt64")})
    with pytest.raises(ValueError, match="precision"):
        ds.check_join(signed, unsigned, "id", semantics="sql")
    signed["id"] = pd.Series([2**53], dtype="Int64")
    unsigned["id"] = pd.Series([2**53 + 1], dtype="UInt64")
    with pytest.raises(ValueError, match="precision"):
        ds.check_join(unsigned, signed, "id")


def test_binary_screen_finds_rare_indicators_and_reports_unscored(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    y = [False, True] * 100
    df = pd.DataFrame({"target": pd.Series(y, dtype="boolean"), "copy": y,
                       "charge": [None, 42] * 100, "category": ["never-print-this", "hidden"] * 100,
                       "account": [f"private-{i}" for i in range(200)], "ordinary": range(200)})
    df.index = [0] * len(df)
    before = df.copy()
    report = df.pipe(ds.check_leakage, target="target")
    pd.testing.assert_frame_equal(df, before)
    assert report.table.loc["category", "single_class_categories"] == 2
    assert report.table.loc["account", "status"] == "unscored"
    assert report.table.loc["ordinary", "status"] == "scored"
    assert report.table.loc["charge", "missing_gap_pp"] == 100
    assert set(report.findings["where"]) == {"copy", "charge", "category"}
    assert report.table.loc["copy", "auc"] == 1
    assert "Identical to target" in str(report)
    rendered = str(report) + report._repr_html_() + report.table.to_string()
    assert "never-print-this" not in rendered and "private-1" not in rendered
    assert not list(tmp_path.iterdir())


def test_leakage_keeps_timing_human_and_distinguishes_continuous_and_small_samples():
    df = pd.DataFrame({"y": np.arange(60.), "inverse": -np.arange(60.), "noise": [1, 0] * 30})
    df.loc[2, "y"] = np.nan
    result = ds.check_leakage(df, "y")
    assert result.explain().value.excluded_rows == 1
    assert list(result.findings["where"]) == ["inverse"]
    assert result.table["auc"].isna().all()
    assert "prediction-time" in str(result)
    small = ds.check_leakage(pd.DataFrame({"y": [0, 1], "feature": [0, 1], "tiny": [1, 0]}), "y")
    assert small.table.status.to_dict() == {"feature": "review", "tiny": "unscored"}


@pytest.mark.parametrize("target", [[1, 1, None], ["x", "y", "z"], [1, 0, np.inf], [1, "1", 1]])
def test_invalid_target_cannot_look_clear(target):
    with pytest.raises(ValueError):
        ds.check_leakage(pd.DataFrame({"y": target, "feature": [1, 2, 3]}), "y")


def test_escaped_column_names_and_unambiguous_errors():
    name = "<img src=x>"
    df = pd.DataFrame({name: [1, 0] * 30, "y": [1, 0] * 30})
    for result in (ds.check_quality(df, key=name), ds.check_join(df, df, name), ds.check_leakage(df, "y")):
        html = result._repr_html_()
        assert "<img" not in html and "&lt;img" in html.lower()
    with pytest.raises(ValueError, match="Target"):
        ds.check_leakage(df, "oops")
    with pytest.raises(ValueError, match="unique"):
        ds.check_leakage(df[["y", "y"]], "y")
    with pytest.raises(ValueError):
        ds.check_join(df, df, [])


def test_quickstart_notebook_runs_in_an_empty_directory(monkeypatch, tmp_path):
    notebook = Path(__file__).parents[1] / "examples" / "data_checks.ipynb"
    monkeypatch.chdir(tmp_path)
    state = {}
    for cell in json.loads(notebook.read_text())["cells"]:
        if cell["cell_type"] == "code":
            exec(compile("".join(cell["source"]), cell["id"], "exec"), state)
    assert state["quality"].table.loc["amount", "missing"] == 1
    assert state["join"].table.loc["left", "unmatched"] == 1
    assert "Repeated right keys add 2 extra matches" in str(state["join"])
    assert "pandas matches null keys" not in str(state["join"])
    assert "cancellation_fee" in state["leakage"].findings["where"].values
    assert not list(tmp_path.iterdir())
