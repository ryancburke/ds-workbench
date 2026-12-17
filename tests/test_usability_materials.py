"""Exercise both packet handoffs without transmitting participant data."""
import csv
import json
from pathlib import Path
import re
from zipfile import ZipFile

from ds_workbench.cli import main
from examples.usability.build import build, SETS


def test_participant_zip_notebook_and_independent_replay(tmp_path, monkeypatch):
    folder = tmp_path / "study"
    build(folder)
    card = (folder / "TOOL.md").read_text()
    pins = dict(re.findall(r"\*\*([A-Z][0-9]+)\*\* `([a-f0-9]{64})`", card))
    snippet = card.split("```python\n")[1].split("```")[0]
    with (folder / "observations.csv").open(newline="") as stream:
        rows = list(csv.reader(stream))
    assert len(rows) == 11 and {len(row) for row in rows} == {17}
    for label, tasks in SETS.items():
        with ZipFile(folder / f"Set-{label}.zip") as z:
            assert sum(not entry.is_dir() for entry in z.infolist()) == 7
            assert not any(name.endswith(("KEY.md", "FACILITATOR.md", "TOOL.md")) for name in z.namelist())
            z.extractall(tmp_path / "participant")
        monkeypatch.chdir(tmp_path / "participant" / f"Set-{label}")
        for trial, broken in tasks:
            code = snippet.replace("REPLACE_WITH_CASE", trial).replace("PASTE_RETAINED_DIGEST", pins[trial])
            env = {}
            exec(compile(code, "TOOL.md", "exec"), env)
            report = env["report"]
            args = [f"{trial}-outcomes.csv", "--assignments", f"{trial}-assignments.csv",
                    "--protocol-sha256", pins[trial]]
            path = Path("history") / (report["review_sha256"] + ".json")
            assert main([*args, "--check", str(path)]) == int(broken)
            assert main([*args, "--protocol", f"{trial}-plan.json", "--snapshot", f"{trial}-outcomes-v1",
                         "--json", f"{trial}.json", "--html", f"{trial}.html"]) == int(broken)
            assert json.loads(Path(f"{trial}.json").read_text()) == report
            if broken:
                assert "estimate" not in report and report["evidence"]["reconciliation"]["wrong_arm"] == 8
            else:
                assert report["estimate"]["ci_low"] > 0 and report["practical_effect"] == "uncertain"


def test_model_packets_are_paired_and_the_handoff_checks_distinct_failures(tmp_path, capsys):
    from hashlib import sha256
    from examples.usability.personas import prepare

    study = tmp_path / "pilot"
    prepare(study)
    with (study / "facilitator" / "routes.csv").open(newline="") as f:
        routes = list(csv.DictReader(f))
    assert len(routes) == 6
    for route in routes:
        for group in "XY":
            packet = study / f"{group}{int(route['pair']):02}"
            manifest = {p.name: sha256(p.read_bytes()).hexdigest() for p in packet.iterdir() if p.is_file()}
            assert manifest == json.loads(route["input_sha256"])
            assert set(manifest).isdisjoint({"KEY.md", "FACILITATOR.md", "observations.csv"})
            assert ("TOOL.md" in manifest) == (route["route"] in {"Notebook", "Batch"})
            assert ("HANDOFF.md" in manifest) == (route["route"] == "Guided replay")

    packet = study / "X05"
    pins = dict(re.findall(r"\*\*([A-Z][0-9]+)\*\* `([a-f0-9]{64})`", (packet / "TASK.md").read_text()))
    for trial, code, detail in [("H83", 1, "Effect withheld"), ("T67", 0, "benefit is unresolved"),
                                ("C42", 3, "control mean")]:
        result = main([str(packet / f"{trial}-outcomes.csv"), "--assignments", str(packet / f"{trial}-assignments.csv"),
                       "--protocol-sha256", pins[trial], "--check", str(packet / f"{trial}-review.json")])
        captured = capsys.readouterr()
        assert result == code and detail in captured.err
        assert ("Reproduced" in captured.out) == (code != 3)
