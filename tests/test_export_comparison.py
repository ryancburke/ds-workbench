"""Refresh classification is distinct from approval or strict report replay."""
import csv
import json

import pandas as pd
import pytest

from benchmarks.release_personas.prepare import PROBES, materialize, dump, perturb, write_csv
from ds_workbench import compare_registered_exports, protocol_digest, register_experiment
from ds_workbench.cli import main
from ds_workbench.core import causal_stats
from tests.test_release_guards import PARAMS, roster


def sample(folder):
    pin = materialize(folder, "F80", 711)
    dump(folder / "register.json", {"F80": pin})
    return ["latest.csv", "--compare", "original.csv", "--protocol", "plan.json",
            "--assignments", "assignments.csv", "--protocol-sha256", pin]


@pytest.mark.parametrize("delivery,status", PROBES.items())
def test_delivery(tmp_path, monkeypatch, capsys, delivery, status):
    monkeypatch.chdir(tmp_path)
    args = sample(tmp_path)
    perturb(tmp_path, delivery)
    monkeypatch.setattr(causal_stats, "diff_in_means", lambda *_a, **_kw: pytest.fail("No estimator"))
    assert main(args) == {"same": 0, "invalid": 2, "changed": 3, "reordered": 3}[status]
    captured = capsys.readouterr()
    result = json.loads(captured.out)
    assert result["status"] == status and "estimate" not in result and "verdict" not in result
    assert "000123" not in captured.out + captured.err
    if status != "invalid":
        assert result["protocol_sha256"] == args[-1] and result["n"] == 1000
        assert result["moved_units"] == (1000 if delivery == "order" else 0)
        assert result["changed_outcomes"] == {"within": 2, "cent": 1}.get(delivery, 0)


def test_compare_handles_decimal_precision_and_wont_silently_replace_replay(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    args = sample(tmp_path)
    with open("latest.csv", newline="") as stream:
        header, *rows = csv.reader(stream)
    rows[0][2] += "0000000000000000001"
    write_csv(tmp_path / "latest.csv", [row[::-1] for row in [header, *rows[::-1]]])
    assert main(args) == 3
    diff = json.loads(capsys.readouterr().out)
    assert diff["status"] == "changed" and diff["changed_outcomes"] == 1 and diff["moved_units"] == 1000
    for extra in (["--json", "never.json"], ["--check", "never.json"], ["--snapshot", "v2"],
                  ["--minimum-effect", "0.5"], ["--history", "never"]):
        with pytest.raises(SystemExit, match="2"):
            main(args + extra)
    assert not (tmp_path / "never.json").exists() and not (tmp_path / "never").exists()
    with pytest.raises(SystemExit, match="2"):
        main(args[:-2])


@pytest.mark.parametrize("value", ["", "NaN", "inf", "1_00", "1e9999", "1e-500", "account-private", "null"])
def test_malformed_value_in_original_is_invalid_without_disclosure(tmp_path, monkeypatch, capsys, value):
    monkeypatch.chdir(tmp_path)
    args = sample(tmp_path)
    with open("original.csv", newline="") as f:
        rows = list(csv.reader(f))
    rows[1][2] = value
    write_csv(tmp_path / "original.csv", rows)
    assert main(args) == 2
    captured = capsys.readouterr()
    assert json.loads(captured.out)["status"] == "invalid"
    assert "account-private" not in captured.out + captured.err


def test_notebook_reconciles_both_exports_before_comparison():
    df = roster()
    log = df[["id", "arm"]]
    plan = register_experiment(log, experiment_id="checkout", assignment_snapshot="locked",
                               outcome_window="one visit", **PARAMS)
    kwargs = dict(protocol=plan, assignments=log, protocol_sha256=protocol_digest(plan))
    reordered = df.iloc[::-1].reset_index(drop=True)
    assert compare_registered_exports(df, reordered, **kwargs)["status"] == "reordered"
    assert compare_registered_exports(df, df.assign(extra="ignore"), **kwargs)["status"] == "same"
    for bad in [df.assign(conversion=2), df.assign(conversion=pd.NA), df.assign(arm="B"),
                df.assign(id=lambda x: x.id.astype(int)), df.iloc[1:]]:
        for left, right in ((df, bad), (bad, df)):
            with pytest.raises(ValueError):
                compare_registered_exports(left, right, **kwargs)
    with pytest.raises(ValueError):
        compare_registered_exports(df, df, **{**kwargs, "protocol_sha256": "0"*64})
