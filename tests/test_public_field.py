"""Offline checks for the supplemental public-data study. No public rows required."""
from collections import Counter
import csv
from decimal import Decimal

import pytest

from benchmarks.public_field.audit import CODES, assess, matches, read
from benchmarks.public_field.prepare import HERE, KEY, PAIRS, SOURCES, capture, delivery, sha, source, transfer
from benchmarks.public_field.reference import contrast


def test_rejects_replaced_or_incomplete_sources(tmp_path, monkeypatch):
    (tmp_path / "example.csv").write_bytes(b"a,b\n1,2\n")
    spec = {"sha256": sha(b"a,b\n1,2\n"), "rows": 1}
    monkeypatch.setitem(SOURCES, "example", spec)
    assert source(tmp_path, "example") == [dict(a="1", b="2")]
    spec["rows"] = 2
    with pytest.raises(ValueError, match="row count"):
        source(tmp_path, "example")
    (tmp_path / "example.csv").write_bytes(b"a,b\n1,3\n2,4\n")
    with pytest.raises(ValueError, match="digest"):
        source(tmp_path, "example")


def read_table(path):
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream))


@pytest.mark.parametrize("name", KEY)
def test_feed_truth_by_direct_row_comparison(tmp_path, name):
    base = [["0001", "womens", "0"], ["0002", "none", "2"], ["0003", "womens", "5.01"]]
    delivery(tmp_path / name, base, name)
    roster = read_table(tmp_path / name / "roster.csv")
    rows = read_table(tmp_path / name / "delivery.csv")
    expected = Counter((u, a) for u, a, _ in base)
    if any(Counter((r["customer"], r["arm"]) for r in table) != expected
           for table in (rows, roster)) or any(not r["spend"] for r in rows):
        assert KEY[name] == "invalid"
        return
    old = {u: Decimal(v) for u, _, v in base}
    new = {r["customer"]: Decimal(r["spend"]) for r in rows}
    assert (list(old) != list(new)) == (KEY[name] in {"both", "order"})
    assert (old != new) == (KEY[name] in {"both", "values"})
    if name == "F2":
        assert sorted(old.values()) == sorted(new.values())
        assert [(a, sum(old[u] - new[u] for u, arm, _ in base if arm == a))
                for a in ("womens", "none")] == [("womens", 0), ("none", 0)]
    if name == "F3":
        assert set(rows[0]) == {"customer", "arm", "spend", "note"}
        assert rows[0]["spend"] != base[0][2]


def test_frozen_submission_checks_and_numerical_tolerances():
    record = read(HERE / "first.json")
    ref = record["reference"]
    authors = read(HERE / "authors.json")
    assert set(record["sessions"]) == set(CODES)
    for code, row in record["sessions"].items():
        assert row["reproduced"] is True
        assert assess(code, row["result"], ref) == row["checks"]
        if code in PAIRS.values():
            assert row["hashes"] == authors[code]["hashes"]
            assert row["hashes"]["token.txt"] == sha((authors[code]["token"] + "\n").encode())
    assert ref["appeals"]["all_assigned"] is None
    assert ref["appeals"]["missing_by_group"] == {"0": 2, "1": 1, "3": 3}
    assert ref["callbacks"]["ads"] == 1323
    assert not matches(dict(ref["callbacks"], independent_rows=0), ref["callbacks"])
    assert not matches(dict(ref["spend"], n_t=21386), ref["spend"])
    assert not matches(dict(ref["spend"], high=float("nan")), ref["spend"])
    assert not matches(dict(ref["retail"], threshold="uncertain"), ref["retail"])
    assert ref["spend"]["effect"] == pytest.approx(0.4244122159365966)
    assert ref["callbacks"]["effect"] == pytest.approx((235 - 157) / 2435)
    assert ref["appeals"]["observed"]["effect"] == pytest.approx(1620 / 749 - 1375 / 748)


def test_one_purchase_sensitivity_from_source_counts():
    ref = read(HERE / "first.json")["reference"]
    rows = [dict(arm=arm, buy=int(i < successes))
            for arm, n, successes in (("t", 21307, 267), ("c", 21306, 122)) for i in range(n)]
    for key in ("retail", "one_fewer_purchase"):
        result = contrast(rows, "arm", "buy", "t", "c", binary=True, threshold=0.005)
        assert matches(result, ref[key])
        rows[0]["buy"] = 0
    assert ref["one_fewer_purchase"]["low"] < 0.005 < ref["retail"]["low"]


def test_bad_deliveries_are_scored_without_exclusions():
    assert assess("I1", dict(KEY, F2="same", F3="unknown"), {}) == {
        "author": "A2", "correct": 7, "false_matches": 1,
    }
    with pytest.raises(ValueError, match="incomplete"):
        assess("I4", {"F1": "same"}, {})


def test_transfer_requires_unchanged_archives_and_never_issues_a_missing_token(tmp_path):
    for author in PAIRS.values():
        a = tmp_path / author
        (a / "out").mkdir(parents=True)
        (a / "original.csv").write_text("customer,arm,spend\n01,womens,0\n02,womens,2\n03,none,3\n")
        (a / "plan.json").write_text("{}")
        (a / "plan.pin").write_text("x")
        (a / "out/answer.md").write_text(author)
        if author != "A2":
            (a / "out/token.txt").write_text(sha(author.encode()))
    record = capture(tmp_path)
    changed = tmp_path / "A4/out/answer.md"
    changed.write_text("changed")
    with pytest.raises(ValueError, match="archive differs"):
        transfer(tmp_path, record)
    assert not list(tmp_path.glob("I*"))
    changed.write_text("A4")
    transfer(tmp_path, record)
    for code, author in PAIRS.items():
        dest = tmp_path / code
        assert not list(dest.rglob("original.csv"))
        assert not (dest / "author/token.txt").exists()
        assert (dest / "author/answer.md").read_text() == author
        if author == "A2":
            assert not (dest / "token.txt").exists()
        else:
            assert (dest / "token.txt").read_text().strip() == sha(author.encode())


def test_guide_followup_stays_separate():
    record = read(HERE / "guide-results.json")
    assert set(record) == {"G1", "G2", "G3", "G4"}
    assert record["G1"]["guide_sha256"] == record["G4"]["guide_sha256"]
    assert record["G2"]["guide_sha256"] == record["G3"]["guide_sha256"]
    assert record["G2"]["guide_sha256"] != record["G1"]["guide_sha256"]
    reference = read(HERE / "first.json")["reference"]["spend"]
    for row in record.values():
        assert row["facilitator_checks"] == KEY
        assert row["reproduced"] and row["total_bytes"] <= 65536
        assert matches(row["result"], reference)
        assert row["hashes"]["token.txt"] == sha((row["token"] + "\n").encode())
