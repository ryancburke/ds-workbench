"""Use the same profile in local notebooks and in the optional data-quality skill."""
import json
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest

from ds_workbench.core.quality import build_profile
from skills import data_quality
from tests.conftest import text_reply, tool_reply


def test_core_quality_runs_without_assistant_or_config():
    code = """
import sys
import pandas as pd
from ds_workbench.core.quality import build_profile
assert build_profile(pd.DataFrame({'a': [1, 1]}))['duplicate_rows'] == 1
assert not {'skills', 'anthropic', 'config', 'dotenv'}.intersection(sys.modules)
"""
    subprocess.run([sys.executable, "-c", code], check=True)
    assert data_quality.build_profile is build_profile


def test_quality_preserves_mixed_columns_and_does_not_change_the_frame():
    frame = pd.DataFrame({
        "amount": pd.Series([1, 1, None, 1, 1, 100], dtype="Int64"),
        "flag": pd.Series([True, False, None, True, None, True], dtype="boolean"),
        "ratio": pd.Series([1, np.inf, -np.inf, None, None, None], dtype="Float64"),
        "city": pd.Series([" Oslo", "oslo", "NA", "?", None, "Paris"], dtype="string"),
        "date": pd.to_datetime(["2000-01-01"] * 6, utc=True),
    })
    original = frame.copy(deep=True)
    profile = build_profile(frame)
    pd.testing.assert_frame_equal(frame, original)
    json.dumps(profile, allow_nan=False)
    cols = profile["columns"]
    assert cols["amount"]["stats"]["outlier_count"] == 1
    assert cols["amount"]["stats"]["outlier_pct"] == pytest.approx(100 / 6)
    assert "stats" not in cols["flag"] and cols["flag"]["null_count"] == 2
    assert cols["ratio"]["nonfinite_count"] == 2 and cols["ratio"]["null_count"] == 3
    assert cols["ratio"]["stats"]["mean"] == 1 and cols["ratio"]["stats"]["std"] is None
    assert cols["city"]["effective_null_pct"] == 50 and cols["city"]["placeholder_count"] == 2
    assert cols["city"]["case_variants"] == 1 and cols["city"]["whitespace_padded_count"] == 1
    assert cols["date"]["date_range"]["future_count"] == 0


@pytest.mark.parametrize("data, error, message", [
    (pd.Series([1]), TypeError, "DataFrame"),
    (pd.DataFrame({"no_rows": []}), ValueError, "row"),
    (pd.DataFrame([[1, 2]], columns=["a", "a"]), ValueError, "unique"),
    (pd.DataFrame({"items": [[1, 2]]}), TypeError, "items"),
    (pd.DataFrame({"signal": [1 + 1j]}), TypeError, "signal"),
])
def test_unusable_data_explains_what_must_change(data, error, message):
    with pytest.raises(error, match=message):
        build_profile(data)


def test_assistant_uses_sample_outlier_pct_but_full_table_duplicate_count(fake_api):
    # The incorrect full-table denominator would put this below the 1% threshold.
    n = 200_000
    frame = pd.DataFrame({"amount": np.where(np.arange(n) % 50 == 0, 100, 10), "missing": np.nan})
    assert build_profile(frame)["columns"]["amount"]["stats"]["outlier_pct"] == 2
    fake_api.responder = lambda kw: (
        tool_reply(kw["model"], "report_data_quality", {"findings": [], "summary": "ok"})
        if kw.get("tools") else text_reply(kw["model"])
    )
    result = data_quality.assess(frame)
    profile = result["profile"]
    assert profile["shape"]["rows"] == n and profile["profile_sample_rows"] == 50_000
    assert profile["duplicate_rows"] == n - 2
    assert any(f["column"] == "missing" and f["severity"] == "critical" for f in result["findings"])
    stats = profile["columns"]["amount"]["stats"]
    expected = int((frame.sample(50_000, random_state=42)["amount"] == 100).sum())
    assert stats["outlier_count"] == expected
    assert stats["outlier_pct"] == expected * 100 / 50_000 > 1
    prompt = fake_api.calls[0]["messages"][0]["content"]
    assert "50,000 profiled rows" in prompt and "computed outlier_pct" in prompt
    assert "outlier_count / 200000" not in prompt
    assert "sample estimates" in result["sample_note"]
