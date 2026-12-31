"""Compare both implementations with a separate answer key before handing out jobs."""
import json

import pytest

import ds_workbench as ds
from benchmarks.portable_reviews import audit, guided, prepare as p, team, team_guide


def test_portable_review_assignments_are_frozen():
    assert p.inventory() == json.loads((p.HERE/"inputs.json").read_text())
    for _, first, author, successor in p.SEATS.values():
        menu = p.notebook("author", author, first)["cells"][-1]["source"]
        assert (menu.index("DS Workbench") < menu.index("Team Python")) == (first == "Workbench")
        inherited = str(p.notebook("successor", successor, first))
        assert "carry.json" in inherited
        assert all(w not in inherited for w in ("open_review", "weekly.replace", "workbench.json", "team.json"))
    assert sum(len(p.probes(k, v)) for _, _, *pair in p.SEATS.values() for k, v in zip(p.STAGES, pair)) == 128


@pytest.mark.parametrize("author,successor", p.PAIRS)
def test_paired_decision_keys(tmp_path, monkeypatch, author, successor):
    for stage, case in zip(p.STAGES, (author, successor)):
        first = stage == "author"
        candidate = "release" if first else "amended"
        for probe, allowed in {"original": case in p.GO, **p.probes(stage, case)}.items():
            folder = tmp_path/stage/probe
            p.issue(folder, stage, case, "Team", probe)
            monkeypatch.chdir(folder)
            scope = {}
            exec(p.notebook(stage, case, "Team")["cells"][1]["source"], scope)
            workbench = ds.open_review("workbench.json" if first else tmp_path/"wb.json")
            python = team.open_review("team.json" if first else tmp_path/"py.json")
            settings = p.settings(stage, case)
            workbench, python = workbench.replace(**settings), python.replace(**settings)
            if first and probe == "original":
                workbench.save(tmp_path/"wb.json")
                python.save(tmp_path/"py.json")
            args = [scope[k] for k in ("versions", "schedule", "records")]
            report = workbench(*args, current=candidate)
            alt = python(*args, current=candidate)
            assert report.passed == alt["passed"] == allowed
            assert report.review.approvals == python.approvals
            assert not report["prior"].passed and report["backup"].passed
            assert report.table.loc["prior", "affected"] == 2
            assert report.totals == alt["totals"]
            if allowed:
                delta = 191 if probe == "changed_totals" else 0
                expected = ({"cash": 1451823 + delta, "wallet": 1445175} if first else
                            {"prompt": 1853790, "base": 1790097 + delta})
                assert report.totals == expected
            else:
                assert report.totals is None
            for name in scope["versions"]:
                r, other = report[name], alt["checks"][name]
                assert set(r.blockers) == set(other["blockers"])
                assert r.passed == other["passed"]
                assert r.unexpected_count == other["unexpected"]
                if case in p.TIMED:
                    assert r.required_through == other["required_through"]
                    assert r.earliest_review_at == other["earliest"]
                for key in r.table.columns.intersection(other["table"].columns):
                    assert r.table[key].to_dict() == other["table"][key].to_dict()


def test_choices_are_distinct_from_recovered_decisions():
    rows = audit.verify()
    authors, plain, guided_group = [audit.metrics(rows, g) for g in audit.GROUPS]
    assert authors["choice"] == {"Workbench": 5, "Team": 3}
    assert plain["choice"] == {"Custom": 8} and not plain["reused"]
    assert guided_group["choice"] == {"Workbench": 2, "Team": 2, "Custom": 4}
    assert guided_group["reused"] == {"Workbench": 2, "Team": 2}
    for result, tests in zip((authors, plain, guided_group), (60, 68, 68)):
        assert result["correct"] == result["exact"] == 8
        assert result["probes"] == tests
        assert result["attempts"] == {("try", True): 11}
        assert result["choice"] == result["next"]
    for row in rows.values():
        for stage in p.STAGES:
            assert audit.success(row[stage], stage)
            assert row[stage]["updated"]["passed"] == row[stage]["passed"]
        assert audit.success(row["guided"], "successor")


def test_guided_inputs_and_compatible_settings(tmp_path, monkeypatch):
    inputs = json.loads((p.HERE/"guided_inputs.json").read_text())
    rows = audit.verify()
    for seat, (_, first, a, b) in p.SEATS.items():
        folder = tmp_path/seat
        p.issue(folder, "author", a, first)
        wb = rows[seat]["author"]["choice"] == "Workbench"
        reader = ds if wb else team_guide
        policy = reader.open_review(folder/("workbench.json" if wb else "team.json"))
        old = policy.replace(**p.settings("author", a))
        saved = old.save(folder/"carry.json")
        job = folder/"next"
        assert guided.issue(job, seat, saved) == inputs[seat]
        monkeypatch.chdir(job)
        new = reader.open_review("review.md")
        assert new.sha256 == old.sha256
        review = new.replace(**p.settings("successor", b))
        assert review.approvals == {"owner": "signed", "finance": "approved", "risk": "clear"}
        assert review.changes_from(new).loc["approval.risk", "change"] == "added"
        scope = {}
        exec(p.notebook("successor", b, first)["cells"][1]["source"], scope)
        run = review(scope["versions"], scope["schedule"], scope["records"], current="amended")
        assert (run.passed if wb else run["passed"]) == (b in p.GO)
