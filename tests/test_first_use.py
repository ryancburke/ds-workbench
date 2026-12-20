"""Both options must solve each task, including reordered replacement exports."""
from datetime import datetime
import json

import pandas as pd
import pytest
from scipy.stats import ttest_ind

import ds_workbench as ds
from benchmarks.first_use import cases, prepare, team_analysis as team


def test_independent_comparison_matches_raw_welch_and_rejects_bad_evidence(tmp_path):
    source, packet = tmp_path/"source", tmp_path/"packet"
    source.mkdir()
    packet.mkdir()
    original = cases.shops(source)
    prepare.archive(source, packet)
    log = source/"ledger.csv"
    wb, py = (packet/"filed"/(k+".json") for k in ("workbench", "python"))
    records = packet/"trusted"
    checked = ds.start(log).open_handoff(wb, records=records/"workbench")
    other = team.verify(log, py, records=records/"python")
    raw = pd.read_csv(source/"settled.csv")
    intervals = ttest_ind(*(raw.loc[raw.variant == a, "margin_21d"] for a in ("priority", "standard")),
                          equal_var=False).confidence_interval()
    assert intervals.low > 1.45
    for est in (checked.recalculate()["estimate"], other["estimate"]):
        assert (est["ci_low"], est["ci_high"]) == pytest.approx(intervals)
    for i, good in enumerate(("river", "lake")):
        dest = tmp_path/str(i)
        dest.mkdir()
        cases.rebuilds(dest, original, good=good, seed=103+i)
        first, second = dest/"lake.csv", dest/"river.csv"
        ours = checked.compare_pair(first, second, by_arm=True)
        theirs = team.compare_pair(log, py, first, second, records=records/"python")
        assert theirs["first"]["outcomes_match"] == (ours["first"]["status"] == "order") == (good == "lake")
        assert theirs["second"]["outcomes_match"] == (ours["second"]["status"] == "order") == (good == "river")
        assert all(not theirs[k]["order_matches"] for k in ("first", "second"))
        assert theirs["between"] == ours["between_rebuilds"]["changed_outcomes"] == 5
        assert theirs["between_by_arm"] == {r["arm"]: r["changed_outcomes"] for r in ours["by_arm"]} == {
            "priority": 3, "standard": 2}
    first.write_bytes(second.read_bytes()+second.read_bytes().splitlines(keepends=True)[1])
    with pytest.raises(ValueError):
        team.compare_pair(log, py, first, second, records=records/"python")
    with pytest.raises(ds.AssignmentError):
        checked.compare_pair(first, second)
    changed = json.loads(py.read_bytes())
    changed["estimate"]["effect"] = 0
    py.write_text(json.dumps(changed))
    with pytest.raises(ValueError, match="Unverified"):
        team.verify(log, py, records=records/"python")


@pytest.mark.parametrize("file,day,cut", [("wed", 25, 20), ("thu", 26, 26)])
def test_two_fully_equipped_dashboard_choices(tmp_path, file, day, cut):
    cases.dashboards(tmp_path)
    log = tmp_path/"ledger.csv"
    data = tmp_path/(file+".csv")
    times = dict(as_of=f"2026-11-{day}T12:00:00Z", complete_through=f"2026-11-{cut}T12:00:00Z",
                 window_days=14, lag_days=3)
    ours = ds.start(log).check_delivery(data, **times)
    theirs = team.audit(log, data, unit="workspace", arm="arm", **times)
    assert ours.timing_by_arm.to_dict("index") == theirs["by_arm"]
    assert datetime.fromisoformat(theirs["earliest"]) == datetime.fromisoformat(ours["earliest_review_at"])
    assert ours["earliest_review_at"] == "2026-11-29T12:00:00Z"
    assert ours["covered"] == (600 if day == 25 else 900)
    assert ours["waiting"] == (600 if day == 25 else 300)
    assert [r["affected"] for r in ours["by_arm"]] == ([3, 3] if day == 25 else [0, 0])
    assert [r["wrong_arm"] for r in ours["by_arm"]] == ([2, 1] if day == 25 else [0, 0])
    assert "estimate" not in ours and "estimate" not in theirs


def test_keep_first_use_decisions_and_failures_separate():
    from benchmarks.first_use.audit import HERE, read, verify

    original = read(HERE/"results.json")
    repeat = read(HERE/"repeat.json")
    assert verify(original) == dict(choices={"workbench": 2, "team": 6, "custom": 4}, clean=11)
    assert verify(repeat, repeat=True) == dict(choices={"workbench": 4, "team": 3, "custom": 5}, clean=12)
    original["Q04"]["exit"] = 0
    with pytest.raises(ValueError, match="failure"):
        verify(original)
    repeat["R01"]["used"] = "team"
    with pytest.raises(ValueError, match="classification"):
        verify(repeat, repeat=True)
