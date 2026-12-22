"""Cross-check both notebook paths, decision changes and the frozen input set."""
from hashlib import sha256
import json

import pandas as pd
import pytest

from benchmarks.notebook_return import ops, prepare, probes
import ds_workbench as ds


def test_materials_and_balanced_assignment():
    inputs = prepare.HERE/"inputs.json"
    assert prepare.inventory() == json.loads(inputs.read_text())
    plan = (prepare.HERE/"PLAN.md").read_text()
    for path in (inputs, prepare.HERE/"ops.py", prepare.HERE.parent/"pandas_choice"/"team_pandas.py"):
        assert sha256(path.read_bytes()).hexdigest() in plan
    for first, second in prepare.PAIRS:
        assert {(m, order) for m, order, a, b in prepare.SEATS.values()
                if (a, b) == (first, second)} == set(prepare.ORDERS)
        assert prepare.notebook(second, "Workbench") == prepare.notebook(second, "Team")
        text = json.dumps(prepare.notebook(second, "Workbench")).lower()
        assert not any(term in text for term in ("workbench", "ops.", "team python", "import ops"))
        for order in ["Team", "Workbench"]:
            menu = prepare.notebook(first, order)["cells"][-1]
            assert menu["cell_type"] == "markdown"
            assert (menu["source"].index("Team Python") < menu["source"].index("DS Workbench")) == (order == "Team")
    assert set(prepare.ORDERS) == {(m, t) for m in ("6.2", "6.3") for t in ("Team", "Workbench")}


def frames(folder, case, monkeypatch):
    # Execute only the two trusted generator cells. No submitted code.
    monkeypatch.chdir(folder)
    data = {}
    for c in prepare.notebook(case, "Team")["cells"]:
        if c["cell_type"] == "code":
            exec(c["source"], data)
    assert {"003", "3", "NA"} <= set(data["schedule"].index)
    return data


def decisions(data, case, version):
    frame, log = data[version], data["schedule"]
    stamp = data["releases"].loc[version]
    wb = dict(unit=log.index.name, treatment="arm", assigned_treatment="offer")
    py = dict(key=log.index.name, arm="arm", assigned="offer")
    a = ds.audit_roster(frame, log, **wb)
    b = ops.reconcile(frame, log, **py)
    columns = ["assigned", "missing", "repeated", "wrong_arm", "affected", "overlap", "extra_rows"]
    assert a.table[columns].to_dict() == b["table"][columns].to_dict()
    assert a.unexpected_units == b["unexpected"]
    assert a.matches == b["ok"]
    if version == "draft":
        courier = case in prepare.OPENING
        assert a.unexpected_units == int(courier)
        assert a.table.affected.tolist() == [2, 2]
        assert a.table.overlap.sum() == int(courier)
    ok = a.matches
    if case in prepare.TIMED:
        window, delay = (7, 2) if case == "lag" else (5, 1)
        t = ds.check_delivery(frame, log, **wb, window_days=window, lag_days=delay,
                              as_of=stamp.extracted, complete_through=stamp.through)
        u = ops.readiness(frame, log, **py, days=window, delay=delay, now=stamp.extracted, through=stamp.through)
        assert (t["status"] == "covered") == u["ready"]
        assert t.earliest_review_at == u["earliest"]
        assert t.required_through == u["required_through"]
        assert t.table.to_dict() == u["table"][t.table.columns].to_dict()
        if case == "lag":
            assert t.earliest_review_at == pd.Timestamp("2026-09-13T12:00Z")
        else:
            assert t.earliest_review_at == pd.Timestamp("2026-09-21T12:00Z")
        ok = t["status"] == "covered"
    return ok and stamp.owner_signoff == "signed"


@pytest.mark.parametrize("case", sorted({c for pair in prepare.PAIRS for c in pair}))
def test_agreement_on_issued_and_altered_inputs(case, tmp_path, monkeypatch):
    for i, (variant, expected) in enumerate({None: case in probes.GO, **probes.variants(case)}.items()):
        path = tmp_path/str(i)
        prepare.issue(path, case, "Workbench")
        if variant:
            probes.change(path, case, variant)
        data = frames(path, case, monkeypatch)
        assert not decisions(data, case, "draft")
        assert decisions(data, case, "latest") == expected
        if expected:
            totals = data["margin"](data["latest"]).to_dict()
            assert totals == (dict(standard=24745659, priority=23895637) if case in prepare.OPENING
                              else dict(cash=18393492, wallet=19071502))
        elif case == "swap":
            assert data["latest"].groupby("arm", observed=True).cents.sum().to_dict() == {
                "cash": 18393492, "wallet": 19071502}


def test_repeated_use_and_decisions_are_separate_from_preference():
    from benchmarks.notebook_return import audit

    initial = audit.verify()
    repeat = audit.verify(repeat=True)
    assert audit.metrics(initial) == dict(
        pairs={("Workbench", "Custom"): 4, ("Team", "Custom"): 5, ("Custom", "Custom"): 7},
        next=dict(Workbench=3, Custom=7, Team=3, Depends=3),
        correct=32, exact=32, gate=48, probes=48)
    assert audit.metrics(repeat) == dict(
        pairs={("Workbench", "Custom"): 1, ("Workbench", "Workbench"): 1, ("Team", "Team"): 2,
               ("Team", "Custom"): 1, ("Custom", "Custom"): 3},
        next=dict(Workbench=1, Custom=3, Team=2, Depends=2),
        correct=16, exact=16, gate=24, probes=24)
    assert audit.metrics({k: initial[k] for k in repeat})["pairs"] == {
        ("Workbench", "Custom"): 1, ("Team", "Custom"): 3, ("Custom", "Custom"): 4}
    for rows in initial, repeat:
        for record in rows.values():
            assert record["courier"]["route"] in (record["first"], "Custom")
            for job in audit.JOBS:
                part = record[job]
                assert part["calls"].count("margin") == int(part["case"] in probes.GO)
                assert all(event["ok"] for event in part["attempts"])
    assert all(audit.route(e["calls"]) == "Custom" for row in initial.values()
               for e in row["payments"]["attempts"] if e["action"] == "try")
    assert audit.route(["reconcile", "audit_roster"]) == "Both"
    with pytest.raises(ValueError, match="Unrecognized call"):
        audit.route(["unknown"])


def test_practice_runs_both_implementations(tmp_path, monkeypatch, capsys):
    import sys
    from benchmarks.notebook_return import practice

    practice.practice(tmp_path/"kit")
    monkeypatch.setitem(sys.modules, "ops", ops)
    for folder in sorted((tmp_path/"kit").iterdir()):
        monkeypatch.chdir(folder)
        case = folder.name.split("-")[-1]
        cells = json.loads((folder/"worked.ipynb").read_text())["cells"]
        assert len({c["id"] for c in cells}) == len(cells)
        outputs = []
        for method in ("Workbench", "Team Python"):
            namespace = {}
            for c in cells:
                if c["cell_type"] == "code":
                    exec(c["source"], namespace)
                if c["id"] == "settings":
                    namespace["method"] = method
            output = capsys.readouterr().out
            assert ("GO · Latest" in output) == (case in probes.GO)
            assert ("HOLD · Leave" in output) == (case not in probes.GO)
            if case == "unsigned":
                assert "missing measurement sign-off" in output
            if case == "lag":
                assert "240 awaiting delay" in output
            outputs.append(output)
        assert outputs[0].split() == outputs[1].split()
