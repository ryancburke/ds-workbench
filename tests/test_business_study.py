"""Preserve the comparison's actual inputs, decisions and limits without running any submitted work."""
from hashlib import sha256

import pytest

from benchmarks.business import audit, cases
from benchmarks.business.reference import reference
from benchmarks.business.shuffle import SEEDS, shuffle


def test_rebuild_study_from_deidentified_inputs():
    key = reference()
    assert key["commercial"]["interval"] == pytest.approx([1.88845, 4.78328], abs=1e-5)
    assert key["commercial"]["changed_south"] == 2
    assert key["operations"]["earliest"] == "2026-10-25T12:00:00+00:00"
    assert key["operations"]["ready"] == 700
    data = audit.read(cases.HERE/"results.json")
    audit.validate(data)
    assert [s for s in cases.SEATS if data[s]["product_use"]] == ["D3", "D5", "D11"]
    assert [s for s in cases.SEATS if data[s]["business_action"] == "unresolved"] == ["D9"]
    assert [s for s in cases.SEATS if data[s]["script_only_exit"]] == ["D5"]


@pytest.mark.parametrize("damage", ["crossover", "omission", "switch", "code", "tool", "shuffle"])
def test_audit_rejects_misreported_assignments_and_missing_work(damage):
    data = audit.read(cases.HERE/"results.json")
    if damage == "crossover":
        data["D11"]["from_author"] = "D1"
    if damage == "omission":
        data.pop("D12")
    if damage == "switch":
        data["D8"]["business_action"] = "launch"
    if damage == "code":
        data["D5"]["submitted"]["analysis.py"] = "0"*64
    if damage == "tool":
        data["D4"]["product_use"] = "review"
    if damage == "shuffle":
        del data["D9"]["filed_sha256"]["shuffle-10210.json"]
    with pytest.raises(ValueError):
        audit.validate(data)


def test_handoff_has_no_expired_close_and_exploratory_orders_preserve_mappings(tmp_path):
    author, reader = tmp_path/"author", tmp_path/"reader"
    cases.issue(author, "D3")
    script = author/"out"/"analysis.py"
    script.write_text("raise RuntimeError('Never execute submitted code')")
    inputs = cases.issue(reader, "D11", author/"out")
    assert "close.csv" not in inputs
    assert inputs["filed/analysis.py"] == sha256(script.read_bytes()).hexdigest()
    assert audit.read(reader/"index.json") == cases.manifest(author/"out")
    files = [reader/f"{name}.csv" for name in ("north", "south")]
    prior = [p.read_bytes().splitlines() for p in files]
    shuffle(reader, SEEDS[0])
    for before, path in zip(prior, files):
        after = path.read_bytes().splitlines()
        assert before != after and before[0] == after[0] and sorted(before) == sorted(after)
