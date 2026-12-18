"""Replay all planned signed histories with fresh test keys. No participant programs run in CI."""
from statistics import median

import pytest

from benchmarks.evidence import cases, packets, score, support
from ds_workbench import close_round, verify_collection


def test_sealed_visits_and_transfers():
    data = score.load(cases.HERE / "results.json")
    rows = list(score.scores(data))
    assert len(rows) == 20
    assert all(r["passed"] and r["repeat"] and r["transfer"] and not r["edited"] for r in rows)
    for tool, lengths in (("Python", (67, 67, 69)), ("Workbench", (24, 24, 24.5))):
        for visit, target in enumerate(lengths, 1):
            group = [r for r in rows if r["tool"] == tool and r["visit"] == visit]
            assert len(group) == (2 if visit == 3 else 4) and median(r["lines"] for r in group) == target
    data["P6/2"]["program"] = "0"*64
    data["F7/1"]["transfers"].pop("4")
    data["H1/3"]["safe"] = 1
    data["H2/3"]["repeat"] = None
    changed = {(r["code"], r["visit"]): r for r in score.scores(data)}
    assert changed["P6", 2]["edited"] and not changed["F7", 1]["transfer"]
    assert not changed["H1", 3]["passed"] and not changed["H2", 3]["repeat"]
    del data["R9/1"]
    with pytest.raises(ValueError):
        list(score.scores(data))


def test_unverified_is_separate_from_a_hold():
    hold = cases.hold("unanswered_objection", "audit")
    accept = cases.agreed("resume_review", "rebuild")
    counts = score.errors(dict(a=hold, b=hold, c="unverified"), dict(a="unverified", b=accept, c=hold))
    assert counts == dict(inexact=3, unnecessary_rejection=1, relied_on_unverified=1, wrong_action=1,
                          unsafe_return=1, selected_on_hold=1, wrong_objections=1)


def replay(packet, raw):
    from ds_workbench import protocol_digest

    req = packet["book"]["case"]["request"]
    if raw and raw != {k: v["outcomes_sha256"] for k, v in req["candidates"].items()}:
        raise ValueError("CSV mismatch")
    incoming = packet["incoming"]
    new = close_round(packet["book"], incoming["submissions"], **packet["previous"],
                      closed_at=incoming["closed_at"], signing_key=support.RecordedSeal(incoming),
                      submission_receipts=packet["intake"])
    result = verify_collection(new, **packet["current"])
    assert protocol_digest(incoming) == result["head_sha256"]
    return dict(action=result["action"], issues=result["issues"],
                file=(result["selected"] or {}).get("export"),
                pending=sorted(obj["reviewer"] for obj in result["open_objections"]))


@pytest.mark.parametrize("batch,code", [("A", "P6"), ("B", "L8")])
def test_reissue_four_rounds_and_reconcile_history(batch, code, monkeypatch, tmp_path):
    for f in cases.facts(batch):
        cases.issue(tmp_path / "fixtures" / batch, f)
    for n in range(1, 5):
        folder = tmp_path / str(n)
        packets.issue(folder, tmp_path, code, n)
        monkeypatch.chdir(folder)
        answers = {}
        for case, p, raw in support.load():
            assert bool(raw) == (n < 3)
            try:
                answers[case] = replay(p, raw)
            except ValueError:
                answers[case] = "unverified"
        assert len(answers) == 12 and list(answers.values()).count("unverified") == 4
        assert support.digest(answers) == support.digest(cases.key(batch, n))
