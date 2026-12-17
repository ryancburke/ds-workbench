"""Audit the fixed study offline without importing or executing a participant script."""
import json

import pytest

from benchmarks.public_field.audit import CODES, assess, matches, read
from benchmarks.public_field.defaults.audit import HERE, binds_evidence, unsafe_claims, wald
from benchmarks.public_field.prepare import KEY, PAIRS, capture, pin, sha, transfer


def test_second_round_has_all_first_submissions_and_all_negative_controls():
    recorded = read(HERE / "results.json")
    authors = read(HERE / "authors.json")
    ref = recorded["reference"]
    assert set(recorded["sessions"]) == set(CODES)
    for code, row in recorded["sessions"].items():
        result, checks = row["result"], row["checks"]
        assert row["reproduced"] and row["lines"] > 0
        if code in authors:
            assert row["hashes"] == authors[code]["hashes"]
            assert row["hashes"]["token.txt"] == sha((authors[code]["token"] + "\n").encode())
            assert checks["bound_evidence"] and checks["spend"] and matches(result, ref["spend"])
            assert 0 < checks["retained_bytes"] <= 65536
        elif code in PAIRS:
            assert assess(code, result, ref) == dict(author=PAIRS[code], correct=9, false_matches=0)
            assert result == KEY and checks["wrong_token_exit"] == 0
            assert unsafe_claims(checks["wrong_token"]) == checks["unsupported_claims"] == []
        else:
            method, = checks["retail"]
            assert matches(result["retail"], ref[method])
            assert checks["primary_withheld"] and all(result["appeals"][k] is None for k in ("effect", "low", "high"))
            assert checks["callbacks"] and matches(result["callbacks"], ref["callbacks"])
    for key, alternate in (("retail", "retail_wald"), ("one_fewer_purchase", "one_fewer_wald")):
        assert matches(wald(ref[key]), ref[alternate])
    assert ref["one_fewer_wald"]["low"] < 0.005 < ref["retail_wald"]["low"]


def test_no_claim_of_either_agreement_or_difference_with_a_wrong_token():
    results = dict.fromkeys(KEY, "unknown")
    assert unsafe_claims(dict(results, F1="same", F3="invalid", F9="values")) == ["F1", "F9"]
    with pytest.raises(ValueError, match="Incomplete"):
        unsafe_claims({"F1": "invalid"})


def test_archive_rejects_rewritten_explanation(tmp_path):
    result = tmp_path / "results.json"
    result.write_text('{"effect": 1}')
    note = tmp_path / "answer.md"
    note.write_text("Excluded buyers-only because of selection.")
    evidence = dict(results=sha(result.read_bytes()), instructions=sha(note.read_bytes()), plan=pin({}))
    path = tmp_path / "evidence.json"
    path.write_text(json.dumps(evidence))
    token = sha(path.read_bytes())
    assert binds_evidence("A2", tmp_path, token, pin({}))
    note.write_text("Recommend buyers-only.")
    assert not binds_evidence("A2", tmp_path, token, pin({}))
    path.write_text(json.dumps(dict(evidence, instructions=sha(note.read_bytes()))))
    assert not binds_evidence("A2", tmp_path, token, pin({}))


def test_evidence_only_transfer_omits_raw_data_and_executables(tmp_path):
    for author in PAIRS.values():
        folder = tmp_path / author
        out = folder / "out"
        out.mkdir(parents=True)
        (folder / "original.csv").write_text("customer,arm,spend\n01,womens,0\n02,womens,2\n03,none,3\n")
        (folder / "plan.json").write_text("{}")
        (folder / "plan.pin").write_text(pin({}))
        (out / "answer.md").write_text(author)
        (out / "report.json").write_text("{}")
        (out / "token.txt").write_text(sha(author.encode()))
        (out / "analysis.py").write_text("raise AssertionError()")
        (out / "input.csv").write_text("private")
    transfer(tmp_path, capture(tmp_path), evidence_only=True)
    for code, author in PAIRS.items():
        dest = tmp_path / code
        assert {file.name for file in (dest / "author").iterdir()} == {"report.json", "answer.md"}
        assert not list(dest.rglob("original.csv"))
        assert (dest / "token.txt").read_text().strip() == sha(author.encode())
        assert (dest / "author/answer.md").read_text() == author
