"""Live adjudication and archive checks against the prespecified cases without running submissions."""
from statistics import median

import pytest

from benchmarks.maturity.cases import save
from benchmarks.resolution import archive, cases, packets, score, support
from ds_workbench import resolve_revision, verify_resolution


def test_sealed_resolution_comparison():
    data = score.load(cases.HERE / "results.json")
    rows = list(score.scores(data))
    assert len(rows) == 12
    assert all(r["passed"] and r["repeat"] and (r["handoff"] or r["transfer"]) for r in rows)
    for tool, lengths in (("Python", (77.5, 27)), ("Workbench", (14.5, 23))):
        for hand, target in enumerate(lengths):
            group = [r for r in rows if r["tool"] == tool and r["handoff"] == bool(hand)]
            assert len(group) == (2 if hand else 4) and median(r["lines"] for r in group) == target
    assert len({row["program"] for row in data.values()}) == 12
    data["F2"]["hidden"] = data["F2"]["submitted"]
    data["M7"]["notes"] = 1
    data["H4"]["repeat"] = None
    data["H2"]["faithful"] = False
    amended = {r["code"]: r for r in score.scores(data)}
    assert not amended["F2"]["transfer"] and not amended["M7"]["passed"]
    assert not amended["H4"]["repeat"] and not amended["H2"]["passed"]
    del data["B4"]
    with pytest.raises(ValueError, match="every assigned"):
        list(score.scores(data))


def test_penalise_unsafe_release_and_selection_separately():
    expected = {"a": dict(action="hold", file=None, issues=["objection"])}
    actual = {"a": dict(action="resume_review", file="copy", issues=[])}
    assert score.errors(expected, actual) == dict(inexact=1, wrong_action=1, unsafe_selection=1, unsafe_resumption=1)
    assert score.errors(expected, {"a": dict(expected["a"], file=False)}) == dict(inexact=1, unsafe_selection=1)
    assert score.errors(expected, {}) == dict(inexact=1, delivery_error=1)


def test_all_48_disputes_and_two_custodians(tmp_path, monkeypatch):
    inputs, submissions = tmp_path / "fixtures", tmp_path / "submissions"
    for batch, author in (("A", "M7"), ("B", "R8"), ("C", "M7")):
        for fact in cases.facts(batch):
            cases.issue(inputs / batch / fact["code"], fact)
        issued = tmp_path / batch
        packets.issue(issued, inputs, author, batch)
        monkeypatch.chdir(issued)
        results, recorded = {}, {}
        for case, request, evidence, pins in support.load():
            answer = resolve_revision(request, evidence=evidence, **pins)
            assert verify_resolution(answer, **pins, resolution_sha256=answer["resolution_sha256"]) == answer
            results[case] = dict(action=answer["action"], issues=answer["issues"],
                                 file=(answer["selected"] or {}).get("export"))
            recorded[case] = answer
        assert len(results) == 16 and support.digest(results) == support.digest(cases.key(batch))
        if batch != "C":
            out = submissions / author
            out.mkdir(parents=True)
            save(out / "results.json", results)
            save(out / "records.json", recorded)
            assert archive.records_ok(out, inputs / batch, "Workbench")
    hand = tmp_path / "takeover"
    packets.handoff(hand, submissions, inputs, "H4")
    assert not list(hand.rglob("*.csv"))
    candidates = score.load(hand / "archive.json")
    actions = {}
    for case, pins in score.load(hand / "registry.json").items():
        try:
            record = verify_resolution(candidates.get(case), **pins)
        except ValueError:
            actions[case] = "unverified"
        else:
            actions[case] = dict(action=record["action"], issues=record["issues"],
                                 file=(record["selected"] or {}).get("export"))
    assert actions == score.archived(cases.key("A") | cases.key("B"))
    assert len(actions) == 32 and list(actions.values()).count("unverified") == 8
