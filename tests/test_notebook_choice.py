"""Verify the frozen voluntary-choice evidence without executing submitted scripts."""
import pytest

from benchmarks.notebook_choice.audit import HERE, read, verify, verify_followup


def test_study_keeps_usage_distinct_from_availability_and_resolution():
    data = read(HERE / "results.json")
    assert verify(data) == dict(choices=12, used=9, north=3, unresolved=3, clean=17)
    assert {k for k, r in data.items() if r["used"] == "review"} == {"A1", "A3", "A4"}
    assert {k for k, r in data.items() if r["decision"] == "north"} == {"C1", "C3", "C4"}
    assert {k for k, r in data.items() if r["used"] == "plan"} == {"B4"}
    assert {k for k, r in data.items() if r["exit"]} == {"B3"}


@pytest.mark.parametrize("seat,field,value", [
    ("A1", "issued", "0"*64), ("C2", "issued", "a"*64), ("B3", "exit", 0),
    ("B4", "choice", False), ("C1", "author", "A2"), ("B5", "used", "delivery")])
def test_changed_assignments_or_missing_failure_cannot_pass(seat, field, value):
    data = read(HERE / "results.json")
    row = data[seat]["initial"] if field == "issued" else data[seat]
    row[field] = value
    with pytest.raises(ValueError):
        verify(data)


def test_followup_packets_are_fixed_and_tallied_separately():
    data = read(HERE / "retest.json")
    assert verify_followup(data) == {"F1": ["recalculate", "compare_pair"], "F2": ["recalculate", "compare_pair"],
                                     "G1": [], "G2": ["check_delivery", "export"]}
    data["F1"]["inputs"] = data["G1"]["inputs"]
    with pytest.raises(ValueError):
        verify_followup(data)
