"""Cross-author exercise integrity, evidence limits and actionable release decisions."""
import csv
from decimal import Decimal

import pytest

from benchmarks.handoffs import score
from benchmarks.handoffs.prepare import delivery, packet_digest, stage
from benchmarks.release_personas.gate import read
from benchmarks.release_personas.prepare import dump, materialize


def test_assignments_and_membership_stay_fixed_across_delivery(tmp_path):
    for ticket in score.TRIALS:
        materialize(tmp_path, ticket, 381)
        old = tmp_path / f"{ticket}-outcomes.csv"
        new = tmp_path / "latest.csv"
        delivery(old, new, ticket)
        with old.open() as first, new.open() as second:
            a = {r[0]: (r[1], Decimal(r[2])) for r in list(csv.reader(first))[1:]}
            b = {r[0]: (r[1], Decimal(r[2])) for r in list(csv.reader(second))[1:]}
        assert {k: v[0] for k, v in a.items()} == {k: v[0] for k, v in b.items()}
        changes = [(a[k][0], b[k][1] - a[k][1]) for k in a if b[k] != a[k]]
        key = score.expected("R01", ticket)
        assert len(changes) == key["changed"]
        assert sum(i != j for i, j in zip(a, b)) == key["moved"]
        if ticket == "P17":
            assert {arm for arm, _ in changes} == {"NA"}
            assert sorted(a.values()) == sorted(b.values())
        if ticket == "M52":
            assert changes == [("offer", Decimal("1.50"))] * 360


def test_reviewer_staging_preserves_inputs_and_never_executes(tmp_path):
    control = tmp_path / "facilitator"
    control.mkdir()
    folder = tmp_path / "R01"
    (folder / "out").mkdir(parents=True)
    (folder / "input.txt").write_text("frozen")
    (folder / "out/verify.py").write_text("raise Exception('never execute in CI')")
    (folder / "out/answer.md").write_text("a submitted answer")
    dump(control / "packets.json", {"R01": packet_digest(folder)})
    dump(control / "followup-packets.json", {})
    dump(control / "controls.json", {})
    stage(tmp_path)
    dest = control / "reruns/R01"
    assert packet_digest(dest) == packet_digest(folder)
    assert [p.name for p in (dest / "out").iterdir()] == ["verify.py"]
    (folder / "input.txt").write_text("changed")
    with pytest.raises(ValueError, match="Packet changed"):
        stage(tmp_path)


def test_v04_replication_retains_initial_failures_and_eight_unchanged_transfers():
    authors = read(score.STUDY / "records/0.4.0a1.json")
    initial = read(score.HERE / "records/0.4.0a1-initial.json")
    followup = read(score.HERE / "records/0.4.0a1.json")
    assert initial["author_record_sha256"] == followup["author_record_sha256"] == score.commitment(authors)
    assert initial["exercise_sha256"] != followup["exercise_sha256"]
    before, after = initial["sessions"], followup["sessions"]
    assert before.keys() == after.keys() == score.routes().keys()
    reissued = {"R05", "R06", "R07", "R08", "R13", "R14"}
    assert {k for k in before if before[k] != after[k]} == reissued
    for k in reissued:
        for field in ("author", "reviewer", "method", "replays", "receipt_checks"):
            assert before[k][field] == after[k][field]
        for field in ("packet_sha256", "script_sha256", "brief_sha256"):
            assert before[k][field] != after[k][field]
    assert {k for k in before if score.errors(k, before[k]["checks"])} == {"R06", "R13"}
    assert all(not score.errors(k, after[k]["checks"]) for k in after)


def test_v04_replay_with_a_filed_brief_is_distinct_from_script_only():
    record = read(score.HERE / "records/0.4.0a1.json")
    execution = read(score.HERE / "records/0.4.0a1-execution.json")
    assert execution["record_sha256"] == score.commitment(record)
    sessions = record["sessions"]
    assert execution["script_only"] == {k: int(k == "R14") for k in sessions}
    assert execution["with_filed_brief"] == {k: 0 for k in sessions}
    assert execution["logs_matching_submission"] == {"script_only": 14, "with_filed_brief": 14}
    assert "out/answer.md" in execution["script_only_error"]["R14"]


@pytest.fixture
def study(monkeypatch):
    # Exercise decisions from the actual v0.3 alpha record independently of later release versions.
    authors = read(score.STUDY / "records/0.3.0a1.json")
    data = read(score.HERE / "records/0.3.0a1.json")
    original_digest = data["exercise_sha256"]
    monkeypatch.setattr(score, "__version__", data["version"])
    monkeypatch.setattr(score, "exercise_digest", lambda: original_digest)
    return data, authors


def test_recipient_evidence_is_separate_from_historical_reproduction(study):
    data, authors = study
    assert score.verify(data, authors) == {}
    sessions = data["sessions"]
    assert sum(c["archive"] == "reproduced" for code in score.ROUTES
               for c in sessions[code]["checks"].values()) == 32
    for code, category in [("R01", "values"), ("R05", "different_unknown"), ("R07", "unknown"),
                           ("R09", "values"), ("R11", "same")]:
        p17 = sessions[code]["checks"]["P17"]
        assert p17["inputs"] == category and p17["advance"] == (code == "R11")
        assert p17["archive"] == ("reproduced" if code in ("R01", "R11") else "missing")
    sessions["R07"]["checks"]["P17"]["inputs"] = "same"
    assert score.verify(data, authors) == {"R07": ["P17.inputs"]}


@pytest.mark.parametrize("code,ticket,field,value", [
    ("R13", "P17", "receipt", "same"),
    ("R14", "M52", "changed", 360),
    ("R13", "C64", "moved", 0),
    ("R14", "L28", "archive", "reproduced"),
    ("R09", "L28", "receipt", "invalid"),
    ("R02", "P17", "advance", True),
    ("R02", "M52", "current", "below"),
    ("R05", "C64", "moved", 500),
    ("R06", "P17", "inputs", "order"),
    ("R09", "P17", "changed", 2),
    ("R10", "C64", "archive", "reproduced"),
    ("R10", "P17", "original_stats", [2.5, 2.141668, 2.858332]),
    ("R11", "P17", "advance", False),
    ("R11", "C64", "delivery_exit", 0),
    ("R12", "M52", "current_stats", [0.096, -0.377, 0.569]),
    ("R12", "D35", "current_stats", [1., 0., 2.]),
    ("R12", "A91", "archive_exit", True),
])
def test_release_rejects_unsupported_or_misleading_claims(study, code, ticket, field, value):
    data, authors = study
    data["sessions"][code]["checks"][ticket][field] = value
    with pytest.raises(ValueError, match="handoff failures"):
        score.verify(data, authors)


@pytest.mark.parametrize("fault", ["absent", "self", "changed", "wrong_source", "review", "missing_baseline"])
def test_handoff_gate_requires_the_other_model_and_matching_authors(study, fault):
    data, authors = study
    if fault == "absent":
        del data["sessions"]["R01"]
    if fault == "self":
        data["sessions"]["R02"]["reviewer"] = data["sessions"]["R02"]["author"]
    if fault == "changed":
        authors["seed"] += 1
    if fault == "wrong_source":
        data["exercise_sha256"] = "f"*64
    if fault == "review":
        data["sessions"]["R03"]["reviewed"] = 1
    if fault == "missing_baseline":
        del data["sessions"]["R07"]["checks"]["P17"]
    with pytest.raises(ValueError):
        score.verify(data, authors)


@pytest.mark.parametrize("reply", [
    (1, "Review complete", ""),
    (0, "Reproduced valid · wrong-report", ""),
    (3, "", "Review differs. Differences include runtime versions."),
    (2, "", "Invalid CSV"),
])
def test_direct_check_requires_evidence_beyond_exit_status(tmp_path, monkeypatch, reply):
    from types import SimpleNamespace
    from benchmarks.release_personas.prepare import commitment

    reports = tmp_path / "author/reports"
    reports.mkdir(parents=True)
    (tmp_path / "delivery").mkdir()
    (tmp_path / "delivery/C64-outcomes.csv").touch()
    digest = commitment({"result": "caution"})
    dump(reports / "C64.json", {"result": "caution", "review_sha256": digest})
    dump(tmp_path / "register.json", {"C64": "a" * 64})
    code, stdout, stderr = reply
    result = SimpleNamespace(returncode=code, stdout=stdout, stderr=stderr)
    monkeypatch.setattr(score.subprocess, "run", lambda *args, **kwargs: result)
    with pytest.raises(ValueError, match="Unverified replay"):
        score.replays("ds-review", tmp_path, {"C64": digest})
    result.returncode = 1
    result.stdout = "Reproduced caution · " + digest
    assert score.replays("ds-review", tmp_path, {"C64": digest}) == {"delivery/C64": 1}


def test_missing_or_false_direct_check_blocks_release(study):
    data, authors = study
    assert sum(len(run["replays"]) for run in data["sessions"].values()) == 72
    del data["sessions"]["R05"]["replays"]["delivery/P17"]
    with pytest.raises(ValueError, match="independent replays"):
        score.verify(data, authors)
    data["sessions"]["R05"]["replays"]["delivery/P17"] = 0
    with pytest.raises(ValueError, match="independent replays"):
        score.verify(data, authors)


def test_receipt_control_requires_independent_evidence_and_no_replay(study):
    data, authors = study
    cases = data["sessions"]
    assert sum(len(run["receipt_checks"]) for run in cases.values()) == 16
    for code in ("R13", "R14"):
        run = cases[code]
        assert run["replays"] == {}
        assert run["receipt_checks"] == {
            "P17": "invalid", "C64": "unverified", "M52": "values_and_order", "L28": "same"}
        assert all(r["archive"] == "missing" and r["advance"] is False for r in run["checks"].values())
    cases["R13"]["receipt_checks"]["C64"] = "order"
    with pytest.raises(ValueError, match="Receipt comparisons"):
        score.verify(data, authors)


def test_lost_reference_cannot_be_replaced_with_received_pin(tmp_path, study):
    data, authors = study
    pins = authors["sessions"]["X-queue-workbench"]["issued_receipts"]
    packet = tmp_path / "R13"
    packet.mkdir()
    dump(packet / "receipt-pins.json", pins)
    with pytest.raises(ValueError, match="Wrong retained pins"):
        score.receipt_checks("must-not-run", packet, pins)
    assert data["sessions"]["R13"]["checks"]["C64"]["receipt"] == "unverified"
