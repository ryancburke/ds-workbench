"""Verify key coverage separately from row retention, including pandas null matching."""

import pandas as pd
import pytest

from ds_workbench.core import join_stats
from skills import join_auditor


def test_left_join_no_match_is_not_safe():
    left = pd.DataFrame({"id": range(1, 5)})
    right = pd.DataFrame({"id": range(5, 9)})
    stats = join_stats(left, right, "id", "left")
    assert stats["left_rows_dropped"] == 0 and stats["result_rows"] == 4
    assert stats["matched_left_rows"] == stats["matched_right_rows"] == 0
    assert stats["left_match_pct"] == stats["right_match_pct"] == 0
    assert stats["verdict"] == "review_needed"
    assert "No rows match" in stats["verdict_reasons"][0]
    assert join_stats(left, right, "id", "inner")["verdict"] == "dangerous"
    empty = join_stats(left.iloc[:0], right, "id", "outer")
    assert empty["left_match_pct"] is None and empty["right_match_pct"] == 0
    assert empty["verdict"] == "review_needed"


def test_coverage_counts_inputs_once_despite_repeated_matches():
    left = pd.DataFrame({"id": [1, 1, 1, 2]})
    right = pd.DataFrame({"id": [1, 1, 1, 3, 5]})
    stats = join_stats(left, right, ["id"], "left")
    assert stats["result_rows"] == 10
    assert stats["matched_left_rows"] == stats["matched_right_rows"] == 3
    assert stats["left_match_pct"] == 75 and stats["right_match_pct"] == 60


def test_sql_default_warns_when_pandas_matches_nulls():
    frame = pd.DataFrame({"id": [1, None, None, None]})
    sql = join_stats(frame, frame, "id", "left")
    pandas = join_stats(frame, frame, "id", "left", semantics="pandas")
    assert sql["result_rows"] == pandas["sql_result_rows"] == 4
    assert sql["pandas_result_rows"] == pandas["result_rows"] == 10
    assert not sql["null_keys_match"] and pandas["null_keys_match"]
    assert sql["left_match_pct"] == 25 and pandas["left_match_pct"] == 100
    assert sql["verdict"] == "review_needed" and pandas["verdict"] == "dangerous"
    assert sql["many_to_many_keys"] == 0 and pandas["many_to_many_keys"] == 1
    assert "10 rows in pandas and 4 in SQL" in sql["verdict_reasons"][0]


@pytest.mark.parametrize("how", ["inner", "left", "right", "outer"])
def test_composite_nullable_keys_match_pandas_and_sql(how):
    # One shared partial null, one shared all-null key and other unmatched nulls.
    left = pd.DataFrame({"size": pd.Series([1, 1, 2, 2, None, None], dtype="Int64"),
                         "left_count": pd.Categorical(["a", "a", None, None, "b", None])})
    right = pd.DataFrame({"size": pd.Series([1, 2, None, None, None], dtype="Int64"),
                          "left_count": pd.Categorical(["a", None, "c", None, None])})
    keys = list(left)
    actual = left.merge(right, on=keys, how=how)
    pandas = join_stats(left, right, keys, how, semantics="pandas")
    sql = join_stats(left, right, keys, how)
    # Only the two (1, a) rows on the left match a non-null key on the right.
    assert sql["result_rows"] == pandas["sql_result_rows"] == dict(inner=2, left=6, right=6, outer=10)[how]
    assert pandas["result_rows"] == sql["pandas_result_rows"] == len(actual)
    assert pandas["matched_left_rows"] == 5 and pandas["matched_right_rows"] == 4
    assert sql["matched_left_rows"] == 2 and sql["matched_right_rows"] == 1
    assert pandas["pandas_null_pairs"] == 4


def test_all_null_object_keys_and_nulls_without_matching_composite_keys():
    left = pd.DataFrame({"k": [None, None]})
    right = pd.DataFrame({"k": ["a", None]})
    assert join_stats(left, right, "k", semantics="pandas")["result_rows"] == 2
    frame = pd.DataFrame({"k": [2, None], "region": [1, 2]})
    other = frame.assign(region=[1, 3])
    stats = join_stats(frame, other, ["k", "region"], how="left")
    assert stats["pandas_null_pairs"] == 0
    assert stats["sql_result_rows"] == stats["pandas_result_rows"] == 2
    assert stats["verdict"] == "safe"


def test_invalid_semantics_or_keys_rejected_before_provider(fake_api):
    frame = pd.DataFrame({"id": [1]})
    for keys in ([], ["id", "id"], ["unknown"]):
        with pytest.raises(ValueError):
            join_stats(frame, frame, keys)
    result = join_auditor.audit(frame, frame, ["id"], semantics="unknown")
    assert "semantics" in result["error"]
    with pytest.raises(ValueError, match="id"):
        join_stats(frame, pd.DataFrame({"id": ["one"]}), "id", semantics="pandas")
    assert not fake_api.calls


def test_skill_shows_true_loss_despite_expansion_and_preserves_null_rules(fake_api):
    left = pd.DataFrame({"id": [1, 1, 2, None]})
    right = pd.DataFrame({"id": [1, 1, 1, None]})
    result = join_auditor.audit(left, right, ["id"], semantics="pandas")
    counts = result["row_count_change"]
    assert counts["semantics"] == "pandas"
    assert counts["result_rows"] == 7
    assert "pandas · nulls match" in fake_api.calls[0]["messages"][0]["content"]
    html = result._repr_html_()
    assert "pandas · null keys match" in html and "7 rows in pandas and 6 in SQL" in html
    assert "3 of 4 left rows matched (75.00%)" in html
    assert "4 of 4 right rows matched (100.00%)" in html
    assert "25.00% of left rows dropped" in html


def test_legacy_notebook_does_not_show_safe_for_unmatched_or_incomplete(fake_api):
    left = pd.DataFrame({"id": [1]})
    result = join_auditor.audit(left, left.assign(id=2), ["id"], join_type="left")
    html = result._repr_html_()
    assert "REVIEW NEEDED" in html and "0 of 1 left rows matched" in html
    assert "Fan-out unavailable" in html and "SQL · null keys never match" in html
    result["overall_verdict"] = "unexpected"
    assert "INCOMPLETE" in result._repr_html_()
