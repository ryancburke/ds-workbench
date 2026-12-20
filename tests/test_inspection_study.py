"""The exposure changes only illustrative comments, with full checks available to both groups."""
import json

import pandas as pd
import pytest

import ds_workbench as ds
from benchmarks.inspection import audit, cases, prepare, team_checks as team


def test_frozen_inspection_results():
    assert audit.verify() == {
        "I": dict(workbench=3, custom=5, team=4, explain=1, intact=12, replayed=12),
        "V": dict(workbench=2, custom=6, team=4, explain=0, intact=12, replayed=12),
    }
    assert audit.verify(repeat=True) == {
        "R": dict(workbench=2, custom=6, team=4, explain=1, intact=12, replayed=12,
                  table=2, eligible_through=1, checks=0),
    }


def test_study_checks_the_issued_desks(monkeypatch):
    monkeypatch.setattr(audit, "prepare", lambda root, seat: {})
    with pytest.raises(ValueError, match="Changed desk"):
        audit.verify()


def test_matched_cases_change_only_commented_samples(tmp_path):
    packets = json.loads((prepare.HERE/"inputs.json").read_bytes())
    for i in range(1, 13):
        left, right = f"I{i:02d}", f"V{i:02d}"
        assert prepare.SEATS[left] == prepare.SEATS[right]
        for seat in (left, right):
            assert prepare.prepare(tmp_path/seat, seat) == packets[seat]
        assert [k for k in packets[left] if packets[left][k] != packets[right][k]] == ["starter.py"]
        a, b = ((tmp_path/k/"starter.py").read_text() for k in (left, right))
        assert compile(a, "<cell>", "exec").co_code == compile(b, "<cell>", "exec").co_code
        assert b.count("Illustrative output") == 2 and "Illustrative output" not in a


def test_archive_reconciles_across_tools_and_net_fee_changes_the_conclusion(tmp_path):
    root = tmp_path/"review"
    # Both tools require exact arithmetic. Rebuild under this platform's SciPy
    # for the cross-tool test and separately check the fixed publication below.
    root.mkdir()
    cases.archive(root)
    ledger = root/"ledger.csv"
    assert not (root/"source.csv").exists()
    saved = ds.open_handoff(root/"workbench.json", assignments=ledger, records=root/"trusted/wb")
    steps = saved.explain().value
    assert steps.arithmetic_matches and steps.practical_effect == "clears"
    for fee, qualifies in [(1.25, True), (1.95, False)]:
        other = team.verify(ledger, root/"python.json", records=root/"trusted/python", fee=fee)
        for key in ["se", "df", "critical", "margin"]:
            assert steps[key] == pytest.approx(other[key])
        net = saved.after_cost(fee)["net"]
        assert [net[k] for k in ("effect", "ci_low", "ci_high")] == pytest.approx(other["net"])
        assert (net["ci_low"] >= .65) == qualifies


def test_frozen_review_matches_the_trusted_records_after_expiry(tmp_path):
    root = tmp_path/"received"
    prepare.prepare(root, "I03")
    saved = ds.open_handoff(root/"workbench.json", assignments=root/"ledger.csv", records=root/"trusted/wb")
    assert saved.checks.value.ledger == "Matched" and saved.checks.value.source_outcomes == "Unchecked"
    assert saved.report["estimate"]["ci_low"] == pytest.approx(2.0589449)


@pytest.mark.parametrize("seat", ["I01", "V02"])
def test_corrected_feeds_do_not_eliminate_the_need_for_a_roster_check(tmp_path, seat):
    root = tmp_path/seat
    prepare.prepare(root, seat)
    log = pd.read_csv(root/"schedule.csv").set_index("site")
    log["assigned_at"] = pd.to_datetime(log.assigned_at, utc=True).dt.tz_convert("America/New_York")
    options = dict(unit="site", treatment="arm", assigned_treatment="allocation")
    fields = dict(key="site", arm="arm", assigned="allocation")
    for i, name in enumerate(("first", "correction", "final")):
        frame = pd.read_csv(root/(name+".csv")).set_index("batch")
        wb = ds.audit_roster(frame, log, **options)
        py = team.audit(frame, log, **fields)
        assert py["ok"] == wb.matches
        assert wb.explain().value.row_balance == len(frame) == 1200
        for field in ("missing", "repeated", "wrong_arm", "affected"):
            assert wb.by_arm[field].to_dict() == py["by_arm"][field].to_dict()
        if seat == "I01":
            assert wb["affected"] == [8, 2, 0][i]
            assert wb.explain().value.overlap == [1, 0, 0][i]
            assert wb["diagnostics"]["conflicting_arms"] == [2, 0, 0][i]
            assert frame.arm.value_counts().to_dict() == {"express": 600, "standard": 600}
        else:
            now = pd.Timestamp(f"2026-03-{[12,14,15][i]}T17:00Z")
            cutoff = pd.Timestamp(f"2026-03-{[9,13,13][i]:02d}T17:00Z")
            delivery = ds.check_delivery(frame, log, **options, window_days=7, lag_days=2,
                                         as_of=now, complete_through=cutoff)
            other = team.delivery(frame, log, **fields, days=7, delay=2, now=now, through=cutoff)
            assert delivery["status"] == ["waiting", "rejected", "covered"][i]
            assert delivery["covered"] == [400, 1000, 1200][i]
            assert delivery.timing.to_dict() == other["by_arm"][delivery.timing.columns].to_dict()
            assert delivery.earliest_review_at == other["earliest"] == pd.Timestamp("2026-03-15T17:00Z")
