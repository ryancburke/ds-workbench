"""Exercise the companion against real registered JSON, independently of any model code."""
import csv
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path

import pytest

from benchmarks.handoffs.prepare import delivery
from benchmarks.release_personas.prepare import dump, materialize, write_csv
from ds_workbench import receipt_digest
from ds_workbench.cli import main as review
from examples.handoff_receipt import main as receipt


def read(path):
    return json.loads(Path(path).read_text())


def setup(tmp_path, ticket="P17"):
    pin = materialize(tmp_path, ticket, 893018)
    old = tmp_path / f"{ticket}-outcomes.csv"
    latest = tmp_path / "replacement.csv"
    delivery(old, latest, ticket)
    shared = ["--assignments", str(tmp_path / f"{ticket}-assignments.csv"), "--protocol-sha256", pin]
    report = tmp_path / "original.json"
    with redirect_stdout(StringIO()) as output:
        code = review([str(old), *shared, "--protocol", str(tmp_path / f"{ticket}-plan.json"),
                       "--snapshot", "day28", "--json", str(report)])
    assert output.getvalue().strip() == ("" if ticket == "A91" else receipt_digest(read(report)))
    assert code == (0 if ticket in ("P17", "M52") else 1)
    args = [*shared, "--report", str(report), "--receipt", str(tmp_path / "receipt.json")]
    return old, latest, args


@pytest.mark.parametrize("ticket,status", [
    ("P17", "values"), ("C64", "order"), ("L28", "same"), ("M52", "values"),
])
def test_receipt_classifies_changes_without_an_archive(tmp_path, capsys, ticket, status):
    before, latest, args = setup(tmp_path, ticket)
    assert receipt(["create", str(before), *args]) == 0
    pin = capsys.readouterr().out.strip()
    assert len(pin) == 64
    data = read(args[-1])
    assert set(data) == {"schema", "order_sha256", "outcomes_sha256", "protocol_sha256", "review_sha256"}
    before.rename(tmp_path / "unavailable.csv")
    code = receipt(["compare", str(latest), *args, "--receipt-sha256", pin])
    assert code == (0 if status == "same" else 3)
    result = json.loads(capsys.readouterr().out)
    assert result["status"] == status
    assert result["outcomes_changed"] == (status == "values")
    assert result["order_changed"] == (status == "order")
    assert not {"estimate", "verdict", "changed_outcomes", "moved_units", "reproduced"} & result.keys()


def test_preserves_decimal_precision_and_detects_simultaneous_changes(tmp_path, capsys):
    before, latest, args = setup(tmp_path)
    assert receipt(["create", str(before), *args]) == 0
    command = ["compare", str(latest), *args, "--receipt-sha256", capsys.readouterr().out.strip()]
    with before.open(newline="") as stream:
        header, *rows = csv.reader(stream)
    for row in rows:
        row[2] += "00"
        row[3] = "change irrelevant metadata"
    write_csv(latest, [header, *rows])
    assert receipt(command) == 0
    capsys.readouterr()
    rows[0][2] += "0"*28 + "1"
    write_csv(latest, [header, *reversed(rows)])
    assert receipt(command) == 3
    assert json.loads(capsys.readouterr().out)["status"] == "values_and_order"


@pytest.mark.parametrize("fault", ["wrong_pin", "plan", "log", "report", "receipt", "membership",
                                    "missing", "duplicate", "changed_report", "invalid_binary"])
def test_failed_checks_are_never_matches(tmp_path, capsys, fault):
    before, latest, args = setup(tmp_path, "C64")
    assert receipt(["create", str(before), *args]) == 0
    pin = capsys.readouterr().out.strip()
    if fault == "wrong_pin":
        pin = "f"*64
    elif fault == "plan":
        args[3] = "a"*64
    elif fault == "log":
        Path(args[1]).write_text("account_id,variant\nprivate-id,test\n")
    elif fault in ("report", "receipt", "changed_report"):
        path = Path(args[-1] if fault == "receipt" else args[-3])
        data = read(path)
        data["summary"] = "private-id"
        if fault == "changed_report":
            from ds_workbench.core.protocol import review_digest
            data["review_sha256"] = review_digest(data)
        dump(path, data)
    else:
        with latest.open(newline="") as stream:
            rows = list(csv.reader(stream))
        if fault == "duplicate":
            rows[1] = rows[2]
        elif fault == "membership":
            rows[1][0] = "private-id"
        else:
            rows[1][2] = "" if fault == "missing" else "2"
        write_csv(latest, rows)
    assert receipt(["compare", str(latest), *args, "--receipt-sha256", pin]) == 2
    output = capsys.readouterr()
    assert "private-id" not in output.out + output.err
    assert json.loads(output.out)["status"] == "invalid"


def test_creation_requires_strict_replay_and_never_overwrites(tmp_path, capsys):
    before, latest, args = setup(tmp_path)
    assert receipt(["create", str(latest), *args]) == 2
    assert not Path(args[-1]).exists()
    assert receipt(["create", str(before), *args]) == 0
    original = Path(args[-1]).read_bytes()
    assert receipt(["create", str(before), *args]) == 2
    assert Path(args[-1]).read_bytes() == original
    with pytest.raises(SystemExit, match="2"):
        receipt(["compare", str(latest), *args])


def test_a_reproduced_assignment_hold_cannot_issue_a_receipt(tmp_path):
    before, _, args = setup(tmp_path, "A91")
    assert receipt(["create", str(before), *args]) == 2
    assert not Path(args[-1]).exists()
