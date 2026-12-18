"""Cross-tool replay of the actual signed chains. Never execute submitted participant programs."""
import csv
import sys

import pytest

from benchmarks.custody import channel, design, packets, score
from benchmarks.evidence.support import check_signature, digest, raw_mapping
from benchmarks.maturity.cases import checksum
from benchmarks.maturity.score import load
from ds_workbench import verify_collection


def reviewed():
    return score.review(load(design.HERE / "results.json"), score.read_rows())


def test_authenticate_original_rounds_and_rebuild_all_recipient_inputs(tmp_path):
    results = load(design.HERE / "results.json")
    snapshots = reviewed()
    assert len(snapshots) == 36
    deliveries, authority, _ = packets.reader_packets(snapshots)
    assert len(deliveries) == len(authority) == 54
    for name in design.READERS:
        folder = tmp_path / name
        packets.issue_reader(folder, name, snapshots)
        issued = {p.name: checksum(p) for p in folder.iterdir()}
        assert digest(issued) == results["participants"][name]["issued"]
        assert not list(folder.glob("*.csv"))
    observed = {}
    for key, delivery in deliveries.items():
        try:
            report = verify_collection(delivery["book"], **authority[key])
        except ValueError:
            observed[key] = "unverified"
        else:
            observed[key] = dict(action=report["action"], file=(report["selected"] or {}).get("export"),
                                 issues=report["issues"], pending=sorted(o["reviewer"] for o in report["open_objections"]))
    assert observed == design.expected()
    assert score.reader_counts(observed) == dict(clean=36, withheld=16, rollback_exposure=2, false_return=0,
                                                 bad_evidence_used=0, unnecessary_refusal=0)
    with pytest.raises(ValueError, match="IDs"):
        score.reader_counts({})


def test_stale_pair_is_indistinguishable_until_checked_against_current_register():
    snapshots = reviewed()
    for team in design.TEAMS:
        old, stale = snapshots[team, "ivy_180", 2]
        book, current = snapshots[team, "ivy_180", 3]
        assert verify_collection(old, **stale)["action"] == "resume_review"
        with pytest.raises(ValueError, match="receipts"):
            verify_collection(old, **current)
        report = verify_collection(book, **current)
        assert report["action"] == "hold" and report["open_objections"][0]["reviewer"] == "ops"


def test_reissue_private_source_files_and_check_equal_total_swaps(tmp_path):
    def distribution(path):
        with path.open() as f:
            return sorted((r["arm"], r["revenue"]) for r in csv.DictReader(f))

    packets.prepare(tmp_path)
    for code, (_, _, a, b) in design.CASES.items():
        base = tmp_path / "base" / code
        req = load(base / "request.json")
        maps = [raw_mapping(base / (label+".csv"), base / "log.csv") for label in (a, b)]
        assert maps[0] != maps[1]
        assert maps == [req["candidates"][label]["outcomes_sha256"] for label in (a, b)]
        assert distribution(base / (a+".csv")) == distribution(base / (b+".csv"))


def test_separate_inventory_and_competing_publication():
    book, _ = reviewed()["N", "zen_614", 1]
    register = channel.Register(book["case"])
    old = register.pins["head_sha256"]
    row, = book["rounds"]
    head = digest(row)
    for item in row["submissions"]:
        data = item["body"]["data"]
        actor = data.get("reviewer", data.get("owner"))
        register.lodge(actor, digest(item))
        with pytest.raises(ValueError):
            register.lodge(actor, digest(item))
    with pytest.raises(ValueError):
        register.publish("billing", old, head)
    approved = register.publish("custody", old, head)
    assert verify_collection(book, **approved)["action"] == "hold"
    with pytest.raises(ValueError, match="stale"):
        register.publish("custody", old, digest("second writer"))
    assert register.pins == approved
    approved["receipts"].clear()
    assert len(register.pins["receipts"]) == 3
    with pytest.raises(ValueError, match="open"):
        register.publish("custody", head, digest("too early"))


def test_study_transport_uses_distinct_process_keys_and_separate_receipts(tmp_path):
    # Only this fixed probe runs, never a submission from the study.
    (tmp_path / "run.py").write_text(
        'def act(packet, trust, desk):\n'
        '    signature = desk.sign(b"{}").hex()\n'
        '    desk.lodge(trust["receipt"])\n'
        '    return signature\n'
    )
    register = channel.Register({"request": {"checkpoint_sha256": digest("test")}})
    keys = set()
    for role in ("billing", "audit"):
        worker = channel.Worker(sys.executable, tmp_path, role)
        try:
            response = worker.call({}, {"receipt": digest(role)}, register)
            assert response["status"] == "done"
            check_signature(worker.public, {}, response["result"])
            assert [v["event"] for v in response["events"]] == ["sign", "lodge"]
            assert register.intake[role] == digest(role)
            keys.add(worker.public)
        finally:
            worker.close()
    assert len(keys) == 2


@pytest.mark.parametrize("change", ["signature", "intake", "publication", "decision", "refusal", "optimized"])
def test_scoring_fails_closed_for_changed_evidence(change):
    original = load(design.HERE / "results.json")
    rows = score.read_rows()
    record = rows["N", "zen_614", 1]
    if change == "signature":
        record["row"]["signature"] = "00"*64
    elif change == "intake":
        record["intake"].pop("audit")
    elif change == "publication":
        record["published"]["receipts"].pop()
    elif change == "decision":
        record["decision"]["pending"].clear()
    elif change == "refusal":
        original["participants"]["N-billing"]["refused"].clear()
    elif change == "optimized":
        original["participants"]["L1"]["exploratory"]["changes"].clear()
    with pytest.raises(ValueError):
        score.review(original, rows)
