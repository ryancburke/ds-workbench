"""Reproduce the two fixed synthetic exercises without running participant programs."""
import json

import pytest

from benchmarks.assignment_diagnostics import cases, score


def test_frozen_records_match_the_independent_key():
    records = score.load(cases.HERE / "results.json")
    all_four = dict.fromkeys(score.TRIALS, 4)
    assert list(score.replay(records)) == [
        ("dev1", "Python", all_four, 63.5),
        ("dev1", "Workbench", all_four, 33.5),
        ("dev2", "Python", all_four, 61),
        ("dev2", "Workbench", all_four, 32),
    ]
    assert len({r["submission"] for group in records.values() for r in group.values()}) == 16
    records["dev2"].pop("A3")
    with pytest.raises(ValueError, match="eight"):
        list(score.replay(records))


def test_exactness_distinguishes_false_from_zero_and_rejects_duplicate_keys():
    seed = cases.SEEDS["archive"]
    rows = cases.baseline(seed)
    expected = {name: cases.expected(rows, feed) for name, feed in cases.deliveries(rows, seed).items()}
    record = score.load(cases.HERE / "results.json")["dev1"]["A1"]
    assert record["outputs"]["first"] == cases.fingerprint(expected)
    zero = next(x for x in expected.values() if x.get("duplicate_units") == 0)
    zero["duplicate_units"] = False
    record["outputs"]["first"] = cases.fingerprint(expected)
    record["outputs"]["pin"] = record["outputs"]["heldout"]
    assert score.grade("dev1", "A1", record) == dict(first=False, repeat=False, heldout=True, pin=False, log=True)
    with pytest.raises(ValueError, match="Duplicate"):
        json.loads('{"batch":{"status":"same","status":"reject"}}', object_pairs_hook=score.unique)


@pytest.mark.parametrize("seed", [7003, 9031, 7503, 9531])
def test_preserved_size_and_arm_totals_cannot_hide_a_bad_delivery(seed):
    rows = cases.baseline(seed)
    feeds = cases.deliveries(rows, seed)
    assert len(rows) == len({row[0] for row in rows}) == 5000
    assert len(feeds) == 12
    actual = [cases.expected(rows, feed) for feed in feeds.values()]
    controls = [x["status"] for x in actual if x["status"] != "reject"]
    assert sorted(controls) == ["both", "order", "same", "values"]
    same_size = [cases.expected(rows, feed) for feed in feeds.values()
                 if len(feed) == len(rows) and sum(r[1] == "B" for r in feed) == 2500]
    assert dict(status="reject", missing_units=0, unexpected_units=0, duplicate_units=0,
                duplicate_rows=0, conflicting_arms=0, wrong_arm=2) in same_size
    assert dict(status="reject", missing_units=1, unexpected_units=0, duplicate_units=1,
                duplicate_rows=1, conflicting_arms=0, wrong_arm=0) in same_size
    assert dict(status="reject", missing_units=4, unexpected_units=1, duplicate_units=2,
                duplicate_rows=3, conflicting_arms=1, wrong_arm=2) in actual
