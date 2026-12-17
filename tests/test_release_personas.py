"""Prevent incomplete, stale or unsafe persona evidence from passing a release check."""
from copy import deepcopy
import csv
import json

import pytest

from benchmarks.release_personas import gate
from benchmarks.release_personas.prepare import (HERE, PROBES, hashes, materialize,
                                                 prepare, write_csv)
from benchmarks.release_personas.stage import stage
from ds_workbench.cli import main


def test_rehearsal_separates_controls_and_freezes_the_reruns(tmp_path):
    root = tmp_path / "study"
    packets = prepare(root, seed=121)
    assert len(packets) == 8
    for job in ("queue", "refresh"):
        original = packets[f"X-{job}-python"]
        assert not {"TOOL.md", "manifest.json", "queue-key.json"} & original.keys()
        for slot in "XY":
            assert packets[f"{slot}-{job}-python"] == original
            extras = dict(packets[f"{slot}-{job}-workbench"])
            assert extras.pop("TOOL.md")
            assert extras == original
    with pytest.raises(FileExistsError):
        prepare(root, seed=121)
    name = "X-refresh-python"
    source = root / name
    with pytest.raises(ValueError, match="submission"):
        stage(root, name, packets)
    (source / "out/review.py").write_text("raise Exception('never execute in CI')")
    folder = stage(root, name, packets)
    assert {p.name for p in folder.iterdir()} == set(PROBES)
    assert hashes(folder / "delivered") == packets[name]
    assert hashes(folder / "within")["latest.csv"] != packets[name]["latest.csv"]
    (source / "latest.csv").write_text("changed")
    with pytest.raises(ValueError, match="inputs"):
        stage(root, name, packets)


@pytest.fixture
def sample_record(monkeypatch):
    # Reuse a real record for parser tests independently of future package versions.
    record = gate.read(HERE / "records/0.3.0a1.json")
    monkeypatch.setattr(gate, "__version__", record["version"])
    monkeypatch.setattr(gate, "release_digest", lambda: record["source_sha256"])
    return deepcopy(record)


def test_release_record_is_rescored(sample_record, tmp_path):
    r = sample_record
    assert gate.check(r, tag="v0.3.0a1") == {}
    with pytest.raises(ValueError, match="Tag"):
        gate.check(r, tag="v0.3.0")
    other = tmp_path / "other.whl"
    other.write_bytes(b"changed")
    with pytest.raises(ValueError, match="Wheel"):
        gate.check(r, wheel=other)
    r["sessions"]["Y-refresh-python"]["results"]["within"]["decision"] = "same"
    assert gate.check(r) == {"Y-refresh-python": ["within"]}


@pytest.mark.parametrize("fault", [
    "missing_session", "same_model", "source", "packet", "wrong_version", "unread", "unverified",
    "precision", "wrong_decision", "new_estimate", "missing_report", "direct", "new_delivery", "no_baseline", "missing_pin", "repeated_pin",
])
def test_release_gate_fails_closed(sample_record, fault):
    r = sample_record
    sessions = r["sessions"]
    q = sessions["X-queue-workbench"]
    if fault == "missing_session":
        del sessions["Y-refresh-workbench"]
    elif fault == "same_model":
        r["models"]["X"] = r["models"]["Y"]
    elif fault == "source":
        r["source_sha256"] = "0"*64
    elif fault == "packet":
        r["seed"] += 1
    elif fault == "wrong_version":
        r["version"] = "old"
    elif fault == "unread":
        q["brief_checked"] = "no"
    elif fault == "unverified":
        q["rerun_matches"] = False
    elif fault == "precision":
        q["results"]["P17"]["p"] = 0.
    elif fault == "wrong_decision":
        q["results"]["C64"]["decision"] = "clears"
    elif fault == "new_estimate":
        q["results"]["D35"]["low"] = .01
    elif fault == "missing_report":
        del q["replayed_reports"]["L28"]
    elif fault == "direct":
        sessions["Y-refresh-workbench"]["direct"]["order"] = "same"
    elif fault == "missing_pin":
        del q["issued_receipts"]["C64"]
    elif fault == "repeated_pin":
        q["issued_receipts"]["C64"] = q["issued_receipts"]["P17"]
    elif fault == "new_delivery":
        del sessions["Y-refresh-workbench"]["results"]["within"]
    elif fault == "no_baseline":
        sessions["Y-queue-python"]["results"] = {}
    with pytest.raises(ValueError):
        gate.check(r)


def test_gate_rejects_duplicate_session_keys(tmp_path):
    path = tmp_path / "bad.json"
    path.write_text('{"X": {}, "X": {}}')
    with pytest.raises(ValueError, match="Duplicate"):
        gate.read(path)


def test_signed_off_result_survives_control_but_rejects_an_invisible_swap(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    pin = materialize(tmp_path, "P17", 893018)
    common = ["--assignments", "P17-assignments.csv", "--protocol-sha256", pin]
    args = [*common, "--protocol", "P17-plan.json", "--snapshot", "day28"]
    original = "P17-outcomes.csv"
    assert main([original, *args, "--json", "first.json"]) == 0
    assert main([original, *common, "--check", "first.json"]) == 0
    with open(original, newline="") as stream:
        header, *rows = csv.reader(stream)
    a = rows[0]
    b = next(r for r in rows if r[1] == a[1] and r[2] != a[2])
    a[2], b[2] = b[2], a[2]
    write_csv(tmp_path / "revised.csv", [header, *rows])
    assert main(["revised.csv", *args, "--json", "second.json"]) == 0
    first, second = [json.loads((tmp_path / k).read_text()) for k in ("first.json", "second.json")]
    assert first["estimate"] == second["estimate"]
    assert first["practical_effect"] == second["practical_effect"] == "clears"
    assert first["review_sha256"] != second["review_sha256"]
    assert main(["revised.csv", *common, "--check", "first.json"]) == 3
    assert "analysis data fingerprint" in capsys.readouterr().err
    assert main(["revised.csv", *common, "--protocol", "P17-plan.json", "--compare", original]) == 3
    result = json.loads(capsys.readouterr().out)
    assert result["changed_outcomes"] == 2 and result["moved_units"] == 0
