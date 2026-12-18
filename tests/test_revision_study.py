"""Replay all three registered windows against the independent integer key, without running model code."""
from statistics import median

import pytest

from benchmarks.revisions import cases, packets, score, support
from ds_workbench import investigate_revision, review_update, verify_investigation


def test_sealed_comparison_requires_every_stage_and_exact_types():
    data = score.load(cases.HERE / "results.json")
    rows = list(score.scores(data))
    assert len(rows) == 8
    for tool, lengths in (("Python", (53.5, 17)), ("Workbench", (18.5, 18))):
        group = [r for r in rows if r["tool"] == tool]
        assert len(group) == 4
        assert tuple(median(r[k] for r in group) for k in ("first_lines", "verify_lines")) == lengths
        for r in group:
            assert r["primary"] and r["notes"] and r["repeat"] and not r["edited"]
            assert r["cross"] and r["hidden1"] and r["hidden2"]
    assert len({h for row in data.values() for h in row["submissions"]}) == 24
    data["F4"]["evidence"][1] = 1
    data["Y5"]["submitted"][2] = score.target("B")
    data["L6"]["repeat"][0] = None
    data["D7"]["submitted"][0] = None
    changed = {r["code"]: r for r in score.scores(data)}
    assert not changed["F4"]["primary"] and not changed["Y5"]["primary"]
    assert not changed["L6"]["repeat"] and not changed["D7"]["primary"]
    del data["Y5"]
    with pytest.raises(ValueError, match="registered seats"):
        list(score.scores(data))


@pytest.mark.parametrize("batch", ["A", "B", "C"])
def test_all_cases_with_live_package_and_expired_records(batch, tmp_path, monkeypatch):
    folder, work = tmp_path / "fixtures", tmp_path / "packet"
    for case in cases.facts(batch):
        cases.issue(folder / batch, case)
    packets.issue(work, folder, "Y5", batch)
    monkeypatch.chdir(work)
    expected = cases.key(batch)
    records, answers = {}, {}
    for code, log, plan, history, meta, current, review, prior in support.load():
        cp = review_update(current, assignments=log, previous=history, plan=plan, **meta)
        assert "review" not in cp
        record = investigate_revision(current, assignments=log, plan=plan, plan_sha256=meta["plan_sha256"],
                                      checkpoint=cp, checkpoint_sha256=cp["checkpoint_sha256"],
                                      review_export=review, previous_export=prior)
        records[code] = record
        answer = {k: record[k] for k in ("status", "measurement", "matches_review", "totals_match")}
        for label in ("vs_review", "vs_previous"):
            answer[label] = {k: record[label][k] for k in ("candidate", "by_arm")}
        answers[code] = answer
    assert len(answers) == 12 and support.digest(answers) == score.target(batch)
    assert sum(x["status"] == "revision" for x in answers.values()) == 10
    assert sum(x["vs_review"]["by_arm"] is None for x in answers.values()) == 6
    expired = tmp_path / "expired"
    packets.expiry(expired, "Y5", records)
    assert not list(expired.rglob("*.csv"))
    copies = score.load(expired / "evidence.json")
    for i, name in enumerate(sorted(expected)):
        pins = score.load(expired / "registry.json")[name]
        if i in (2, 8):
            with pytest.raises(ValueError, match="pins"):
                verify_investigation(copies[name], **pins)
            assert records[name]["status"] != copies[name]["status"]
            if i == 8:
                body = {k: v for k, v in copies[name].items() if k != "investigation_sha256"}
                assert support.digest(body) == copies[name]["investigation_sha256"]
        else:
            assert verify_investigation(copies[name], **pins) == records[name]


def test_documented_recovery_example(tmp_path):
    from examples.investigate_revision import run

    folder = tmp_path / "example"
    run(folder)
    pins = score.load(folder / "example-pins.json")
    for name in ("absent", "rejected", "verified"):
        result = verify_investigation(score.load(folder / f"{name}.json"), plan_sha256=pins["plan"],
                                      checkpoint_sha256=pins["current"], investigation_sha256=pins[name])
        assert result["vs_previous"]["by_arm"]["control"]["gain_minor"] == 125
        assert (result["vs_review"]["by_arm"] is None) == (name != "verified")
        assert "Revision on hold" in (folder / f"{name}.html").read_text()
    with pytest.raises(FileExistsError):
        run(folder)
