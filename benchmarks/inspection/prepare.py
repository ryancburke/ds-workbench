"""Recreate balanced pairs from an expired handoff and two fresh synthetic feeds."""
import json
from pathlib import Path
from shutil import copytree
from tempfile import TemporaryDirectory

from benchmarks.business.cases import manifest, table
from benchmarks.notebook_choice.prepare import commitment
from .cases import _rows, drops

HERE = Path(__file__).parent
JOBS = ("join", "refresh", "review")
SEATS = {f"{code}{3*i+j+1:02d}": (task, model, order)
         for code in ("I", "V")
         for i, (model, order) in enumerate((("6.3", "wb"), ("6.2", "py"), ("6.2", "wb"), ("6.3", "py")))
         for j, task in enumerate(JOBS)}

START = '''# %%
import pandas as pd

log = pd.read_csv("schedule.csv", dtype={"site": "string"}).set_index("site")
log["assigned_at"] = pd.to_datetime(log.assigned_at, utc=True).dt.tz_convert("America/New_York")

def load(name):
    df = pd.read_csv(name+".csv", dtype={"site": "string", "arm": "category", "cents": "Int64"})
    return df.set_index("batch")
'''
CELLS = {
    "join": START+'''
# %%
feeds = {name: load(name) for name in ("first", "correction", "final")}

def totals(frame):
    return frame.groupby("arm", observed=True).cents.sum()
''',
    "refresh": START+'''
# %%
updates = [
    (load("first"), pd.Timestamp("2026-03-12 13:00-04:00"), pd.Timestamp("2026-03-09 17:00Z")),
    (load("correction"), pd.Timestamp("2026-03-14 17:00Z"), pd.Timestamp("2026-03-13 17:00Z")),
    (load("final"), pd.Timestamp("2026-03-15 17:00Z"), pd.Timestamp("2026-03-13 17:00Z")),
]
''',
    "review": '''# %%
ledger = "ledger.csv"
original_fee, revised_fee = 1.25, 1.95
required_net = 0.65
''',
}
# The call templates stay fixed. Only the optional miniature outputs vary.
CALLS = {
    "join": {
        "wb": 'a = ds.audit_roster(df, log, unit="site", treatment="arm", assigned_treatment="allocation")',
        "py": 'a = team.audit(df, log, key="site", arm="arm", assigned="allocation")'},
    "refresh": {
        "wb": 'a = ds.check_delivery(df, log, unit="site", treatment="arm", assigned_treatment="allocation", window_days=w, lag_days=d, as_of=t, complete_through=c)',
        "py": 'a = team.delivery(df, log, key="site", arm="arm", assigned="allocation", days=w, delay=d, now=t, through=c)'},
    "review": {
        "wb": 'a = ds.open_handoff("workbench.json", assignments=ledger, records="trusted/wb")',
        "py": 'a = team.verify(ledger, "python.json", records="trusted/python")'},
}
NAMES = {"wb": "DS Workbench · import ds_workbench as ds",
         "py": "Team Python · import team_checks as team"}


def prepare(root, seat):
    task, _, first = SEATS[seat]
    root.mkdir(parents=True)
    (root/"out").mkdir()
    if task == "review":
        copytree(HERE/"retained", root, dirs_exist_ok=True)
        log, _ = _rows()
        table(root/"ledger.csv", ["site", "arm"], [r[:2] for r in log])
    else:
        drops(root, task)
    (root/"TASK.md").write_text((HERE/(task+".md")).read_text()+"\n"+(HERE/"desk.md").read_text())
    text = CELLS[task]+"\n# Optional templates\n"
    for option in (first, "py" if first == "wb" else "wb"):
        text += "# "+NAMES[option]+"\n# "+CALLS[task][option]+"\n"
        if seat.startswith("V"):
            text += "# Illustrative output on separate synthetic inputs\n"
            for line in (HERE/"samples"/(task+"-"+option+".txt")).read_text().splitlines():
                text += "# "+line+"\n"
    (root/"starter.py").write_text(text)
    return manifest(root)


def inventory():
    with TemporaryDirectory() as tmp:
        return {seat: prepare(Path(tmp)/seat, seat) for seat in SEATS}


if __name__ == "__main__":
    print(json.dumps(inventory(), indent=2, sort_keys=True))
