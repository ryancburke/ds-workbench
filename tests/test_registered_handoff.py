"""Cross the installed command and notebook APIs using original author data and incomplete archives."""
import csv
import json

import pandas as pd
import pytest

from benchmarks.release_personas.prepare import dump, materialize, write_csv
from ds_workbench import (compare_handoff_receipt, protocol_digest, receipt_digest,
                          register_experiment, review_registered_handoff)
from ds_workbench.cli import main
from tests.test_release_guards import PARAMS, roster


def issue(folder, capsys, ticket="P17"):
    pin = materialize(folder, ticket, 402143)
    shared = ["--assignments", str(folder / f"{ticket}-assignments.csv"), "--protocol-sha256", pin]
    files = [str(folder / n) for n in ("report.json", "receipt.json")]
    export = folder / f"{ticket}-outcomes.csv"
    first = [str(export), *shared, "--snapshot", "day28", "--protocol", str(folder / f"{ticket}-plan.json"),
             "--json", files[0], "--receipt", files[1]]
    assert main(first) == (0 if ticket in ("P17", "M52") else 1)
    digest = capsys.readouterr().out.strip()
    check = [*shared, "--report", files[0], "--compare-receipt", files[1], "--receipt-sha256", digest]
    return export, first, check


@pytest.mark.parametrize("case", ["C64", "P17", "L28", "M52"])
def test_issue_during_registered_review_and_transfer_original_pins(tmp_path, case, capsys, monkeypatch):
    export, first, check = issue(tmp_path, capsys, case)
    report = json.loads((tmp_path / "report.json").read_text())
    receipt = json.loads((tmp_path / "receipt.json").read_text())
    assert check[-1] == receipt_digest(receipt)
    assert receipt["review_sha256"] == report["review_sha256"]
    assert report["verdict"] == {"C64": "caution", "L28": "not_identified"}.get(case, "valid")
    assert main([str(export), *check[:4], "--check", check[5]]) == (1 if case in {"C64", "L28"} else 0)
    assert "Reproduced" in capsys.readouterr().out
    # The current delivery is all the recipient can access.
    latest = tmp_path / "new.csv"
    export.rename(latest)
    monkeypatch.setattr("ds_workbench.core.protocol.review", lambda *a, **k: pytest.fail("No estimator"))
    assert main([str(latest), *check]) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "same"
    with latest.open(newline="") as stream:
        header, *rows = csv.reader(stream)
    rows.reverse()
    if case != "C64":
        rows[0][2] += "0" * 27 + "1"
    write_csv(latest, [header, *rows])
    assert main([str(latest), *check]) == 3
    result = json.loads(capsys.readouterr().out)
    assert result["status"] == ("order" if case == "C64" else "values_and_order")
    assert not {"moved_units", "changed_outcomes", "estimate", "verdict", "reproduced"} & result.keys()
    with pytest.raises(SystemExit, match="2"):
        main(first)


def test_no_receipt_for_unreconciled_or_incomplete_export(tmp_path, capsys):
    for case in ("A91", "M52"):
        folder = tmp_path / case
        folder.mkdir()
        materialize(folder, case, 402143)
        if case == "M52":
            original = folder / "M52-outcomes.csv"
            with original.open(newline="") as stream:
                rows = list(csv.reader(stream))
            rows[1][2] = ""
            write_csv(original, rows)
        plan = json.loads((folder / f"{case}-plan.json").read_text())
        assert main([str(folder / f"{case}-outcomes.csv"), "--protocol", str(folder / f"{case}-plan.json"),
                     "--assignments", str(folder / f"{case}-assignments.csv"), "--snapshot", "day28",
                     "--protocol-sha256", protocol_digest(plan), "--json", str(folder / "hold.json"),
                     "--receipt", str(folder / "absent.json")]) == 1
        output = capsys.readouterr()
        assert not output.out and "No receipt issued" in output.err
        assert not (folder / "absent.json").exists()
        assert "estimate" not in json.loads((folder / "hold.json").read_text())


@pytest.mark.parametrize("fault", ["wrong-pin", "plan", "receipt", "report", "roster", "repeated-key"])
def test_missing_or_untrusted_handoff_does_not_expose_data(tmp_path, fault, capsys):
    original, _, check = issue(tmp_path, capsys)
    path = tmp_path / "receipt.json"
    if fault == "wrong-pin":
        check[-1] = "c" * 64
    elif fault == "plan":
        check[3] = "b" * 64
    elif fault == "repeated-key":
        path.write_text('{"schema":"secret-unit","schema":"other"}')
    elif fault == "roster":
        original.write_text("account_id,variant,margin_28d\nsecret-unit,NA,2\n")
    else:
        path = tmp_path / f"{fault}.json"
        data = json.loads(path.read_text())
        data["secret-unit"] = True
        dump(path, data)
    assert main([str(original), *check]) == 2
    output = capsys.readouterr()
    assert "secret-unit" not in output.out + output.err
    assert json.loads(output.out)["status"] == "invalid"


def test_reject_ambiguous_cli_and_preserve_existing_outputs(tmp_path, capsys):
    export, first, check = issue(tmp_path, capsys)
    for args in ([str(export), *check[:-2]], [str(export), *check, "--snapshot", "new"],
                 [str(export), *check, "--compare", str(export)], [str(export), "--receipt", first[-1]],
                 [*first[:-3], "bad.json", "--receipt", "bad.json"],
                 [*first[:-3], str(tmp_path / "new.json"), "--receipt", first[-1]]):
        with pytest.raises(SystemExit, match="2"):
            main(args)
    assert not (tmp_path / "new.json").exists()


def test_notebook_receipt_is_bound_to_report_and_no_dataframe_mutation():
    frame = roster().astype({"conversion": "bool"})
    original = frame.copy()
    log = frame[["id", "arm"]]
    plan = register_experiment(log, experiment_id="checkout", assignment_snapshot="locked",
                               outcome_window="one visit", **PARAMS)
    shared = dict(assignments=log, protocol_sha256=protocol_digest(plan))
    report, receipt = review_registered_handoff(frame, protocol=plan, snapshot="before", **shared)
    args = dict(**shared, report=report, receipt=receipt, receipt_sha256=receipt_digest(receipt))
    assert compare_handoff_receipt(frame, **args)["status"] == "same"
    assert compare_handoff_receipt(frame.assign(conversion=~frame.conversion), **args)["status"] == "values"
    other, _ = review_registered_handoff(frame, protocol=plan, snapshot="later", **shared)
    with pytest.raises(ValueError):
        compare_handoff_receipt(frame, **{**args, "report": other})
    pd.testing.assert_frame_equal(original, frame)
