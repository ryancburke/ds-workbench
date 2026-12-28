"""Verify the comparison uses both previous notebooks and current version evidence."""
import json
import re
import sys

import pytest

import ds_workbench as ds
from benchmarks.notebook_history import audit, practice, prepare as p, team


def test_history_inputs_and_requirements():
    assert p.inventory() == json.loads((p.HERE/"inputs.json").read_text())
    for _, first, opening, later in p.SEATS.values():
        menu = p.notebook(opening, first)["cells"][-1]["source"]
        assert (menu.index("DS Workbench") < menu.index("Team Python")) == (first == "Workbench")
        followup = str(p.notebook(later, first))
        assert "finance" in followup
        assert all(word not in followup for word in ("ds_workbench", "team.", "reopen", "open_checks"))
    assert sum(len(p.variants(c)) for _, _, *pair in p.SEATS.values() for c in pair) == 92


@pytest.mark.parametrize("opening,later", p.original.PAIRS)
def test_independent_comparator_and_changed_inputs(tmp_path, monkeypatch, opening, later):
    previous = tmp_path / "courier.ipynb"
    for case in (opening, later):
        starter = p.notebook(case, "Team")
        for probe, allowed in {"original": case in p.GO, **p.variants(case)}.items():
            folder = tmp_path/case/probe
            p.issue(folder, case, "Team")
            if probe != "original":
                p.change(folder, case, probe)
            monkeypatch.chdir(folder)
            scope = {"team": team}
            for cell in starter["cells"][1:3]:
                exec(cell["source"], scope)
            if case == opening:
                examples = re.findall(r"```python\n(.*?)\n```", starter["cells"][-1]["source"], re.S)
                assert len(examples) == 2
                for code in examples:
                    exec(code.replace("import team\n", ""), scope)
                    r = scope["r"]
                    assert (r["passed"] if isinstance(r, dict) else r.passed) == allowed
                cells = [p.original.cell(str(i), x) for i, x in enumerate(examples)]
                previous.write_text(json.dumps(dict(nbformat=4, cells=cells)))
            primary = ds.open_checks(previous).use()
            python = team.reopen(previous)
            if case == later:
                days, lag = (5, 1) if case in p.TIMED else (None, None)
                primary = ds.open_checks(previous).use(unit="outlet", window_days=days, lag_days=lag,
                                                       also_require="finance")
                python = python.replace(key="outlet", days=days, delay=lag,
                                        required=("owner_signoff", "finance"))
            for version in ("draft", "latest"):
                row = scope["releases"].loc[version]
                args = scope[version], scope["schedule"]
                flags = {"owner_signoff": row.owner_signoff == "signed"}
                if case == later:
                    flags["finance"] = row.finance == "approved"
                if case in p.TIMED:
                    r = primary(*args, evidence=flags, as_of=row.extracted, complete_through=row.through)
                    alt = python(*args, evidence=flags, now=row.extracted, through=row.through)
                    assert r.required_through == alt["required_through"]
                    assert r.earliest_review_at == alt["earliest"]
                else:
                    r, alt = primary(*args, evidence=flags), python(*args, evidence=flags)
                assert r.passed == alt["passed"] == (version == "latest" and allowed)
                assert set(r.blockers) == set(alt["blockers"])
                assert r.unexpected_count == alt["unexpected"]
                for key in r.table.columns.intersection(alt["table"].columns):
                    assert r.table[key].to_dict() == alt["table"][key].to_dict()


def test_recorded_history_and_changed_inputs():
    rows = audit.verify()
    m = audit.metrics(rows)
    assert m["correct"] == m["exact"] == m["original_gate"] == 32
    assert m["gate"] == m["probes"] == 92
    assert m["recovered"] == {"Workbench": 8, "Team": 0}
    assert audit.returns(rows, "Workbench") == (12, 14)
    assert audit.returns(rows, "Team") == (0, 0)
    assert m["pairs"] == {("Workbench", "Workbench"): 12, ("Workbench", "Custom"): 2, ("Custom", "Custom"): 2}
    assert m["next"] == {"Workbench": 12, "Custom": 2, "Depends": 2}
    assert m["prior"] == 1
    assert m["attempts"] == {("try", True): 28, ("submit", False): 1, ("prior", True): 1}
    # Viewing older cells and loading a definition only in scratch do not count.
    assert not audit.recovered(rows["N03"], "Workbench")
    assert not audit.recovered(rows["N13"], "Workbench")
    assert audit.recovered(rows["N11"], "Workbench")
    assert audit.route(["reopen", "assess"]) == "Team"
    assert audit.route(["open_checks", "use", "margin"]) == "Custom"


def test_worked_examples_with_and_without_timing(tmp_path, monkeypatch):
    folder = tmp_path/"lessons"
    practice.practice(folder)
    monkeypatch.setitem(sys.modules, "team", team)
    paths = sorted(folder.iterdir())
    assert len(paths) == len(p.original.PAIRS)
    for path, (_, case) in zip(paths, p.original.PAIRS):
        monkeypatch.chdir(path)
        state = {}
        for cell in json.loads((path/"worked.ipynb").read_text())["cells"]:
            if cell["cell_type"] == "code":
                exec(cell["source"], state)
        assert state["check"].required == ("owner_signoff", "finance")
        assert not state["before"].passed
        assert state["after"].passed == (case in p.GO)
        assert state["after"].blockers == {"unsigned": ("finance",), "swap": ("wrong_arm",)}.get(case, ())
        assert state["status"]["affected"].tolist() == [4, 2 if case == "swap" else 0]
