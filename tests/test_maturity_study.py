"""Replay aggregate model answers and independently test live updates against the planted records."""
from copy import deepcopy
import json

import pytest

from benchmarks.maturity import cases, score, support
from ds_workbench import protocol_digest, review_update


def test_recorded_submissions_and_replays():
    record = score.load(cases.HERE / "results.json")
    rows = list(score.score(record))
    assert len(rows) == 8
    for row in rows:
        assert row["primary"] and row["deliveries"] == 7
        assert row["repeat"] and row["unseen"] and not row["edited"]
    assert len({k for seat in record["seats"].values() for k in seat["submissions"]}) == 24
    record["seats"]["C1"]["state_bytes"][0] = 16384
    assert not next(r for r in score.score(record) if r["code"] == "C1")["primary"]
    first = record["seats"]["R1"]["submitted"][0]
    record["answers"][first].clear()
    with pytest.raises(ValueError, match="changed"):
        list(score.score(record))


def test_scoring_rejects_extra_estimates_wrong_types_and_missing_work():
    items = list(cases.answers("conversion").values())
    assert not score.correct(dict(items[0], effect=.01), items[0])
    assert not score.correct(dict(items[0], newly_mature=False), items[0])
    assert not score.correct(dict(items[3], low=float("nan")), items[3])
    assert not score.correct(dict(items[3], high=items[3]["high"] + 1e-8), items[3])
    assert not score.grade("conversion", [None]*3)["exact"]
    assert not score.correct(dict(items[-1], status="unchanged"), items[-1])


@pytest.mark.parametrize("name", ["revenue", "conversion"])
@pytest.mark.parametrize("offset", [0, 103])
def test_candidate_matches_case_oracle_without_history_of_raw_rows(tmp_path, name, offset):
    cases.prepare(tmp_path, name, offset)
    folder = tmp_path / name
    previous = None
    batches = []
    for visit in ("1", "2", "3"):
        path = folder / visit
        plan = score.load(path / "plan.json")
        log = support.read(path / "roster.csv")
        pin = protocol_digest(plan)
        batch = {}
        for delivery in score.load(path / "schedule.json"):
            head = previous["checkpoint_sha256"] if previous else pin
            frame = support.read(path / delivery["file"])
            before = deepcopy(previous)
            result = review_update(frame, plan=plan, plan_sha256=pin, head_sha256=head,
                                   assignments=log, previous=previous, as_of=delivery["as_of"],
                                   complete_through=delivery["complete_through"])
            assert previous == before
            row = {k: result[k] for k in ("status", "counts", "newly_mature", "prior_mature_changed",
                                           "order_changed", "matches_review")}
            if "review" in result:
                est = result["review"]["estimate"]
                row.update(effect=est["effect"], low=est["ci_low"], high=est["ci_high"])
            batch[delivery["file"]] = row
            previous = json.loads(json.dumps(result, allow_nan=False))
        batches.append(batch)
    assert score.grade(name, batches, offset) == {"hits": 7, "exact": True}
    assert [r["status"] for d in batches for r in d.values()] == [
        "pending", "pending", "pending", "reviewed", "unchanged", "revision", "revision"]
