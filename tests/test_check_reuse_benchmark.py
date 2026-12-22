"""Paired notebook exercise. Keep the options comparable and the return job unprompted."""
import json
import re

import pytest

from benchmarks.check_reuse import prepare, team
from benchmarks.notebook_return import prepare as original
from benchmarks.notebook_return.probes import GO, change, variants


def test_paired_results_agree_with_calls_and_probes():
    from benchmarks.check_reuse.audit import metrics, returns, verify

    rows = verify()
    totals = metrics(rows)
    assert returns(rows, "Workbench") == (3, 13)
    assert returns(rows, "Team") == (0, 1)
    assert totals["pairs"] == {("Workbench", "Workbench"): 3, ("Workbench", "Custom"): 10,
                               ("Team", "Custom"): 1, ("Custom", "Custom"): 2}
    assert totals["next"] == {"Workbench": 8, "Depends": 5, "Custom": 2, "Team": 1}
    assert totals["correct"] == totals["exact"] == 32
    assert totals["gate"] == totals["probes"] == 48
    for row in rows.values():
        for key in ("courier", "payments"):
            job = row[key]
            assert job["calls"].count("margin") == int(job["decision"] == "GO")
            if job["route"] == "Workbench":
                assert job["calls"].count("__call__") == 2


def test_repeat_reuses_all_roster_first_desks():
    from benchmarks.check_reuse import repeat
    from benchmarks.check_reuse.audit import metrics, verify

    original_inputs = json.loads((prepare.HERE/"inputs.json").read_text())
    inputs = repeat.inventory()
    rows = verify(design=repeat)
    assert len(inputs) == len(rows) == 8
    for seat in rows:
        assert inputs[seat][1] == original_inputs[seat][1]
    totals = metrics(rows)
    assert totals["pairs"] == {("Workbench", "Workbench"): 2, ("Workbench", "Custom"): 4,
                               ("Team", "Custom"): 2}
    assert all(a["ok"] for row in rows.values() for a in row["courier"]["attempts"])
    assert totals["correct"] == totals["exact"] == 16
    assert totals["gate"] == totals["probes"] == 28


def test_frozen_inputs_and_neutral_followup():
    expected = json.loads((prepare.HERE/"inputs.json").read_text())
    assert prepare.inventory() == expected
    prior = json.loads((original.HERE/"inputs.json").read_text())
    for seat in prepare.SEATS:
        assert expected[seat][1] == prior[seat][1]
        assert expected[seat][0]["dashboard.ipynb"] != prior[seat][0]["dashboard.ipynb"]


@pytest.mark.parametrize("case", sorted({c for pair in prepare.SEATS.values() for c in pair[2:]}))
def test_comparator_on_every_delivery(tmp_path, monkeypatch, case):
    folder = tmp_path/"desk"
    prepare.issue(folder, case, "Workbench")
    monkeypatch.chdir(folder)
    starter = prepare.notebook(case, "Workbench")["cells"]
    for probe, allowed in {"original": case in GO, **variants(case)}.items():
        if probe != "original":
            folder = tmp_path/probe
            prepare.issue(folder, case, "Workbench")
            change(folder, case, probe)
            monkeypatch.chdir(folder)
        scope = {"team": team}
        for cell in starter[1:3]:
            exec(cell["source"], scope)
        if case in original.OPENING:
            menus = [starter[-1]["source"]]
            if case == "join":
                from benchmarks.check_reuse import repeat
                menus.append(repeat.notebook(case, "Team")["cells"][-1]["source"])
            examples = re.findall(r"```python\n(.*?)\n```", "\n".join(menus), re.S)
            assert len(examples) == 2 * len(menus)
            for src in examples:
                exec(src.replace("import team\n", ""), scope)
                r = scope["r"]
                assert (r["passed"] if isinstance(r, dict) else r.passed) == allowed
        unit = scope["schedule"].index.name
        a, b = (7, 2) if unit == "shop" else (5, 1)
        import ds_workbench as ds
        rule = ds.checks(unit=unit, treatment="arm", assigned_treatment="offer", required="signed")
        alt = team.rules(key=unit, arm="arm", assigned="offer", required="signed")
        for version in ("draft", "latest"):
            row = scope["releases"].loc[version]
            args = scope[version], scope["schedule"]
            flags = {"signed": row.owner_signoff == "signed"}
            if case in original.TIMED:
                rule = rule.replace(window_days=a, lag_days=b)
                alt = alt.replace(days=a, delay=b)
                r = rule(*args, as_of=row.extracted, complete_through=row.through, evidence=flags)
                p = alt(*args, now=row.extracted, through=row.through, evidence=flags)
                assert r.required_through == p["required_through"]
                assert r.earliest_review_at == p["earliest"]
            else:
                r = rule(*args, evidence=flags)
                p = alt(*args, evidence=flags)
            assert p["passed"] == r.passed == (version == "latest" and allowed)
            assert set(p["blockers"]) == set(r.blockers)
            assert p["unexpected"] == r.unexpected_units
            for key in r.table.columns.intersection(p["table"].columns):
                assert r.table[key].to_dict() == p["table"][key].to_dict()
