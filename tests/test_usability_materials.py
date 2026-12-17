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
