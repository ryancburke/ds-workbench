"""Audit only simulated records. The human study is separate."""
import csv
from itertools import product

import pytest

from benchmarks.peer_rehearsal import replay
from examples.handoff_pilot import score


def test_rehearsal_routes_preserve_counterbalancing():
    trials = replay.schedule()
    assert len(trials) == 8
    for code, row in trials.items():
        assert code == f"{row['pair']}.{row['reviewer_period']}"
    assert {(t["case"], t["method"], t["reviewer_period"]) for t in trials.values()} == set(
        product(("Ridge", "Harbor"), ("Workbench", "Python"), (1, 2))
    )
    for pair in ("D1", "D2", "D3", "D4"):
        a, b = [trials[f"{pair}.{j}"] for j in (1, 2)]
        assert {a["author_period"], b["author_period"]} == {1, 2}
        assert a["case"] != b["case"] and a["method"] != b["method"]


@pytest.mark.parametrize("cohort,attempts,pairs,passed", [
    ("first", 8, 4, {"D4.1", "D4.2"}),
    ("timing", 6, 3, {"D1.2", "D3.1", "D3.2", "D4.1", "D4.2"}),
])
def test_retained_attempts_use_original_scorer(cohort, attempts, pairs, passed):
    folder = replay.HERE / cohort
    summary = replay.report(folder)
    assert f"{attempts} of 8 planned handoffs attempted" in summary
    assert f"Complete pairs {pairs}/4" in summary
    assert "simulation only" in summary
    assert "Human handoff pilot" not in summary
    log = score.observations(folder / "observations.csv", replay.schedule())
    _, bound = replay.timings(folder / "timing.csv", log)
    labels = {code for code, row in log.items() if row["review_end"] == "submitted"}
    grades, agreement = score.readers(folder, labels)
    assert set(agreement.values()) == {attempts}
    outcomes = {code: score.evaluate(log[code], grades[code], bound[code]) for code in labels}
    assert {code for code, outcome in outcomes.items() if outcome["success"]} == passed
    assert all(o["checked"] and o["refit"] and not o["unsafe"] for o in outcomes.values())


def test_absent_reviewer_has_no_time_or_grade_but_keeps_author():
    folder = replay.HERE / "timing"
    log = score.observations(folder / "observations.csv", replay.schedule())
    records, bound = replay.timings(folder / "timing.csv", log)
    assert {t for t, r in log.items() if r["review_end"] == "missed"} == {"D2.1", "D2.2"}
    for ticket in ("D2.1", "D2.2"):
        assert (ticket, "review") not in records and not log[ticket]["review_s"]
        assert (ticket, "author") in records and bound[ticket]
        assert log[ticket]["author_end"] == "submitted"
    assert "| D2 | Unpaired |" in replay.report(folder)


@pytest.mark.parametrize("role,phase", [("author", "orientation"), ("review", "task")])
def test_clock_incident_in_either_role_cannot_pass_silently(tmp_path, role, phase):
    folder = replay.HERE / "timing"
    log = score.observations(folder / "observations.csv", replay.schedule())
    with (folder / "timing.csv").open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    row = next(r for r in rows if r["role"] == role)
    row[phase + "_wall_ms"] = str(int(row[phase + "_ms"]) + replay.CLOCK_GAP_MS + 1)
    log[row["id"]]["deviation"] = "0"
    path = tmp_path / "clock.csv"
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=row)
        writer.writeheader()
        writer.writerows(rows)
    with pytest.raises(ValueError, match="Unflagged interruption"):
        replay.timings(path, log)


def test_first_attempts_preserve_the_clock_incident():
    folder = replay.HERE / "first"
    log = score.observations(folder / "observations.csv", replay.schedule())
    clock, _ = replay.timings(folder / "timing.csv", log)
    disrupted = {t for (t, role), r in clock.items() if role == "author" and r["interrupted"]}
    assert disrupted == {f"D{i}.{j}" for i in (1, 2, 3) for j in (1, 2)}
    for t in disrupted:
        assert log[t]["deviation"] == "1"
        assert log[t]["author_end"] == "submitted"
