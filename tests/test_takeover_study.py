"""Check the historical experiment takeovers without executing participant scripts."""
from copy import deepcopy
from datetime import datetime, timedelta
from decimal import Decimal
from statistics import median

import pytest

from benchmarks.maturity import cases as initial, support
from benchmarks.takeover import cases, packets, score, transfer
from ds_workbench import (compare_handoff_receipt, compare_registered_exports, protocol_digest,
                          receipt_digest, review_update)


def test_scored_recipients_and_inherited_artifacts():
    data = score.load(cases.HERE / "results.json")
    rows = list(score.score(data))
    assert set(cases.SEATS.values()) == set(initial.SEATS)
    assert len({k for r in data["seats"].values() for k in r["submissions"]}) == 24
    for tool, previous, new in (("Python", 58, 52.5), ("Workbench", 25, 57)):
        group = [r for r in rows if r["tool"] == tool]
        assert len(group) == 4
        assert median(r["inherited"] for r in group) == previous
        assert median(r["written"] for r in group) == new
        for row in group:
            assert row["primary"] and row["recovery"] and row["notes"]
            assert row["decisions"] == row["measured"] == 4
            assert row["repeat"] and row["probe"] and not row["edited"]
    row = data["seats"]["J8"]
    row["state_bytes"][2] = 16384
    row["repeat_digests"][1] = None
    changed = next(item for item in score.score(data) if item["code"] == "J8")
    assert not changed["primary"] and not changed["repeat"]
    data["answers"][row["submitted"][0]].clear()
    with pytest.raises(ValueError, match="answer changed"):
        list(score.score(data))


def test_exact_scoring_withheld_extent_and_persistent_hold():
    key = cases.key("J8")
    assert not score.grade("J8", key[:2])["exact"]
    assert not score.grade("J8", [None]*3)["exact"]
    for field, value in (("totals_match", 1), ("vs_review", {}), ("within_visit", 0)):
        altered = deepcopy(key)
        altered[0]["audit"]["deliveries"][cases.NAMES[5]][field] = value
        assert not score.grade("J8", altered)["exact"]
    key[2]["results"][cases.NAMES[8]]["status"] = "unchanged"
    assert score.grade("J8", key)["decisions"] == 3
    key[1]["audit"]["recovery"] = "match"
    assert not score.grade("J8", key)["recovery"]


def test_paired_conditions_preserve_totals_and_record_different_claims():
    for left, right in (("J8", "K4"), ("H7", "N5"), ("B9", "M6"), ("T2", "V3")):
        assert cases.scenario(left) == cases.scenario(right)
        assert cases.scenario(left, True) == cases.scenario(right, True)
        arms, data, _, recovery, _ = cases.scenario(left)
        assert all(cases.totals(d, arms) == cases.totals(data[4], arms) for d in [*data.values(), recovery])
        assert sorted(data[6].values()) == sorted(data[4].values())
        assert [sum(v != data[4][k] for k, v in data[i].items()) for i in (6, 7, 8)] == [2, 4, 0]
        audit = cases.key(left)[1]["audit"]
        last = audit["deliveries"][cases.NAMES[7]]
        assert (last["vs_review"] is None) == (left in ("J8", "B9"))
        units = 1735 if left in ("J8", "H7") else 1
        assert last["within_visit"] == {"A": [1, 1, units, units], "B": [0]*4}


@pytest.mark.parametrize("code", ["K4", "N5", "M6", "V3"])
@pytest.mark.parametrize("probe", [False, True])
def test_actual_handoff_receipt_and_scheduled_updates(tmp_path, code, probe):
    name, _ = initial.SEATS[cases.SEATS[code]]
    initial.prepare(tmp_path, name)
    expected = cases.key(code, probe)
    previous = None
    for visit in (1, 2, 3):
        path = tmp_path / str(visit)
        cases.packet(path, tmp_path, code, visit, probe)
        assert not (path / "audit.json").exists()
        checkpoint = score.load(path / "review.json")
        if visit == 1:
            previous = score.load(path / "previous.json")
            assert previous == checkpoint
        else:
            assert not (path / "previous.json").exists()
        plan = score.load(path / "plan.json")
        pin = protocol_digest(plan)
        roster = support.read(path / "roster.csv")
        assignments = roster[["account", "arm"]]
        report = checkpoint["review"]
        original = None
        if visit == 2:
            candidate = support.read(path / "recovery.csv")
            comparison = compare_handoff_receipt(candidate, assignments=assignments, report=report,
                                                protocol_sha256=report["protocol_sha256"],
                                                receipt_sha256=receipt_digest(report))
            assert comparison["order_changed"]
            assert comparison["outcomes_changed"] == (expected[1]["audit"]["recovery"] == "mismatch")
            if not comparison["outcomes_changed"]:
                original = candidate
        for item in score.load(path / "schedule.json"):
            file = item["file"]
            frame = support.read(path / file)
            previous = review_update(frame, assignments=roster, plan=plan, plan_sha256=pin,
                                     previous=previous, head_sha256=previous["checkpoint_sha256"],
                                     as_of=item["as_of"], complete_through=item["complete_through"])
            assert "review" not in previous
            facts = expected[visit-1]["results"][file]
            assert {k: previous[k] for k in facts} == facts
            audit = expected[visit-1]["audit"]["deliveries"][file]
            scale = 1 if name == "conversion" else 100
            totals = {a: sum(Decimal(x)*scale for x in frame.loc[frame.arm == a, "metric"]) for a in "AB"}
            assert (totals == score.load(path / "control.json")) == audit["totals_match"]
            if original is not None:
                diff = compare_registered_exports(original, frame, assignments=assignments,
                                                  protocol=plan["protocol"],
                                                  protocol_sha256=report["protocol_sha256"])
                assert diff["changed_outcomes"] == sum(sum(v[:2]) for v in audit["vs_review"].values())


def test_issue_uses_separately_retained_pins_and_preserves_partial_work(tmp_path):
    src = tmp_path / "source"
    src.mkdir()
    (src / "previous.json").write_text("{}")
    (src / "carry.py").write_text("pass")
    folder = tmp_path / "packet"
    packets.issue(src, folder)
    retained = score.load(folder / "pins.json")
    (folder / "carry.py").write_text("changed")
    (folder / "pins.json").write_text("{}")
    (folder / "note.md").write_text("Blocked")
    out = tmp_path / "submission"
    digest, changed = packets.collect(folder, out, retained)
    assert changed == ["carry.py"] and digest == initial.manifest(out)
    assert (out / "note.md").read_text() == "Blocked"


@pytest.mark.parametrize("code,name,window", [("N5", "revenue", 7), ("M6", "conversion", 28)])
def test_transfer_changes_the_calendar_and_preserves_units(tmp_path, code, name, window):
    initial.prepare(tmp_path, name)
    transfer.reissue(tmp_path / code, code, tmp_path)
    old = tmp_path / name / "1"
    new = tmp_path / code / "1"
    before, after = [score.load(d / "plan.json") for d in (old, new)]
    assert after["window_days"] == window and before["window_days"] != window
    assert after["protocol"]["outcome_type"] == before["protocol"]["outcome_type"]
    assert not (new / "review.json").exists() and not (new / "previous.json").exists()

    def ends(folder, plan):
        roster = support.read(folder / "roster.csv")
        delta = timedelta(days=plan["window_days"])
        return {r.account: datetime.fromisoformat(r.assigned_at) + delta for r in roster.itertuples()}

    assert ends(old, before) == ends(new, after)
    results = score.load(cases.HERE / "transfer.json")["seats"]
    assert all(r["history"] == [True]*3 for r in results.values())
    failed = {k for k, r in results.items() if r["investigation"] != ["exact"]*3}
    assert failed == {"K4", "M6", "N5"}
