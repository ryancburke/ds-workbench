"""Verify the frozen tasks and the independent implementation that scientists could choose."""
import json

import pandas as pd
import pytest

from benchmarks.pandas_choice import followup, prepare, probes, team_pandas as team
import ds_workbench as ds


WB = dict(unit="store", treatment="arm", assigned_treatment="offer")
PYTHON = dict(key="store", arm="arm", assigned="offer")


def test_inputs_are_reproducible_and_only_the_examples_change():
    first = prepare.inventory()
    repeat = followup.inventory()
    for inputs, file, plan in [(first, "inputs.json", "PLAN.md"), (repeat, "extra.json", "FOLLOWUP.md")]:
        assert inputs == json.loads((prepare.HERE/file).read_bytes())
        assert prepare.commitment(inputs) in (prepare.HERE/plan).read_text()
    for key, original in first.items():
        updated = repeat["S"+key[1:]]
        assert original.keys() == updated.keys()
        assert [f for f in original if updated[f] != original[f]] == ["starter.py"]


def frames(root, seat):
    prepare.prepare(root, seat)
    log = pd.read_csv(root/"schedule.csv", index_col="store", parse_dates=["assigned_at"])
    log["offer"] = log["offer"].astype("category")

    def load(name):
        df = pd.read_csv(root/(name+".csv"), index_col="batch", dtype={"arm": "category"})
        return df.assign(net_cents=(df.sales-df.refunds).astype("Int64"))

    return log, load


def test_equal_access_to_guard_and_diagnostics(tmp_path):
    log, load = frames(tmp_path/"data", "P01")
    broken, clean = load("morning"), load("reissue")
    expected = [[2, 1, 1, 3], [2, 1, 1, 4]]
    columns = ["missing", "repeated", "wrong_arm", "affected"]
    for guard in [lambda df: df.pipe(team.guard, log, **PYTHON), lambda df: df.pipe(ds.require_roster, log, **WB)]:
        result = probes.join(guard, clean, broken)
        assert result.pop("preserved") and set(result.values()) <= {"AssignmentError", "ValueError"}
    a, b = team.audit(broken, log, **PYTHON), ds.audit_roster(broken, log, **WB)
    for counts in [a["by_arm"], b.by_arm]:
        assert counts[columns].to_numpy().tolist() == expected
    for py, wb, n in [("conflicts", "conflicting_arms", 1), ("extra_rows", "duplicate_rows", 3),
                      ("unexpected", "unexpected_units", 1)]:
        assert a[py] == b["diagnostics"][wb] == n
    assert clean.groupby("arm", observed=True).net_cents.sum().tolist() == [33742086, 34781745]


def test_two_refreshes_are_answerable_with_both_tools(tmp_path):
    log, load = frames(tmp_path/"data", "P02")
    for file, now, through, exp in [("first", 11, 7, [200, 200, 0, 200, 0]),
                                     ("latest", 13, 12, [0, 0, 100, 100, 400])]:
        df = load(file).set_index("store")
        t = pd.Timestamp(f"2026-09-{now:02d}T12:00Z")
        c = pd.Timestamp(f"2026-09-{through:02d}T12:00Z")
        a = team.delivery(df, log, **PYTHON, days=7, delay=2, now=t, through=c)
        b = ds.check_delivery(df, log, **WB, window_days=7, lag_days=2, as_of=t, complete_through=c)
        assert not a["ready"] and b["status"] != "covered"
        assert a["by_arm"][b.timing.columns].values.tolist() == b.timing.values.tolist() == [exp, exp]
        assert a["by_arm"][b.roster.columns].values.tolist() == b.roster.values.tolist()
        assert a["earliest"] == pd.Timestamp(b["earliest_review_at"]) == pd.Timestamp("2026-09-15T12:00Z")
        assert a["required_through"] == pd.Timestamp(b["required_through"]) == pd.Timestamp("2026-09-13T12:00Z")


@pytest.mark.parametrize("seat,good", [("P03", "north"), ("P12", "south")])
def test_both_toolkits_verify_by_assignment_after_removing_the_export(tmp_path, seat, good):
    log, load = frames(tmp_path/"data", seat)
    wb, py = tmp_path/"wb.json", tmp_path/"py.json"
    original = load("current")
    ds.save_snapshot(original, log, **WB, outcome="net_cents", record=wb)
    team.save(original, log, py, **PYTHON, value="net_cents")
    (tmp_path/"data"/"current.csv").unlink()
    for name in ("north", "south"):
        frame = load(name)
        for arm in log.offer.unique():
            assert sorted(frame.loc[frame.arm == arm, "net_cents"]) == sorted(original.loc[original.arm == arm, "net_cents"])
        assert team.compare(frame, log, py) == dict(matches=name == good, reordered=True)
        assert ds.verify_snapshot(frame, log, record=wb).status == ("reordered" if name == good else "changed")
    result = probes.retention(lambda df, log, path: ds.verify_snapshot(df, log, record=path, errors="report").status,
                              original, log, wb)
    assert result == dict(same="same", reordered="reordered", changed="changed", incomplete="unverified",
                          missing_record="unverified", store_intact=True)


def test_study_choices_and_checks_remain_independently_auditable():
    from benchmarks.pandas_choice.audit import verify

    for repeat, totals in [(False, dict(workbench=3, team=2, custom=7)),
                           (True, dict(workbench=6, team=1, custom=5))]:
        assert verify(repeat=repeat) == dict(choices=totals, completed=12)
        records = json.loads((prepare.HERE/("repeat.json" if repeat else "results.json")).read_bytes())
        for record in records.values():
            tested = record["probes"]
            if record["task"] == "join":
                assert tested.pop("preserved") and len(tested) == 5
                assert set(tested.values()) <= {"AssignmentError", "ValueError"}
            elif record["task"] == "retention":
                assert tested == dict(same="same", reordered="reordered", changed="changed",
                                      incomplete="unverified", missing_record="unverified", store_intact=True)
            else:
                assert tested is None
