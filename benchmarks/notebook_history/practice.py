"""Generate four synthetic lessons from the issued inputs. No participant code."""
import json
from pathlib import Path
from shutil import copyfile
import sys

from .prepare import HERE, TIMED, issue, notebook, original

LESSONS = {
    "swap": ("same-totals", "The assignment labels changed. Totals alone can miss a swap."),
    "boundary": ("new-deadline", "Add timing. Check whether a file right on the boundary is eligible."),
    "unsigned": ("missing-approval", "Shorten the window and delay. Check Finance on each file."),
    "fixed": ("simpler-review", "Remove timing only because Payments already verified it."),
}
EVIDENCE = '''if not releases.index.is_unique:
    raise ValueError("Confirm one approval record per file")

def approvals(version):
    row = releases.loc[version]
    return {"owner_signoff": row.owner_signoff == "signed", "finance": row.finance == "approved"}

releases[["owner_signoff", "finance"]]'''
SUMMARY = '''before = assess("draft", draft)
after = assess("latest", latest)
summary = before.compare(after).rename(columns={"before": "draft", "after": "latest"})
status = summary.loc[["passed", "required.owner_signoff", "required.finance", "affected", "blockers"]].T
status'''
DECISION = '''if after.passed:
    print("GO · Latest margin in cents")
    print(margin(latest).to_string())
else:
    print("HOLD · Leave the dashboard unchanged", after.reasons)'''


def previous(opening):
    clock = "window_days=7, lag_days=2, " if opening in TIMED else ""
    days = "days=7, delay=2, " if opening in TIMED else ""
    return [
        original.cell("context", "# Courier · saved rules\n\nThese definitions come from the earlier task. "
                      "You can inspect them without running this notebook. No data or approvals are stored.", "markdown"),
        original.cell("workbench", 'import ds_workbench as ds\n'
                      'check = ds.checks(unit="shop", treatment="arm", assigned_treatment="offer",\n'
                      f'                  {clock}required="owner_signoff")'),
        original.cell("team", 'import team\n'
                      'rule = team.rules(key="shop", arm="arm", assigned="offer",\n'
                      f'                  {days}required="owner_signoff")'),
    ]


def lesson(case):
    timed = case in TIMED
    duration = "window_days=5, lag_days=1" if timed else "window_days=None, lag_days=None"
    delays = "days=5, delay=1" if timed else "days=None, delay=None"
    times = (',\n                 as_of=row.extracted, complete_through=row.through' if timed else '')
    clock = (',\n               now=row.extracted, through=row.through' if timed else '')
    deadlines = ('print("Required through", after.required_through)\n'
                 'print("Earliest extract", after.earliest_review_at)\n' if timed else "")
    return [
        original.cell("intro", "## Reuse the Courier check\n\n" + LESSONS[case][1] +
                      " The ID is now the outlet index. Both current approvals are mandatory. "
                      "In this exercise the register stands in for records verified with the owners.", "markdown"),
        original.cell("inspect", 'import ds_workbench as ds\npast = ds.open_checks("courier.ipynb")\npast'),
        original.cell("adapt", f'check = past.use(unit="outlet", {duration}, also_require="finance")\ncheck'),
        original.cell("evidence", EVIDENCE),
        original.cell("assess", f'''def assess(version, frame):
    row = releases.loc[version]
    return check(frame, schedule, evidence=approvals(version){times})

{SUMMARY}'''),
        original.cell("detail", deadlines + 'print("Unexpected IDs", before.unexpected_count, after.unexpected_count)\n'
                      'print(before.table.to_string())\nprint(after.table.to_string())'),
        original.cell("decision", DECISION),
        original.cell("comparison", "## Check the same decision with the team’s pandas functions\n\n"
                      "Both methods use your approval tests. Agreement cannot verify the approvals, "
                      "the independent schedule or the outcome values.", "markdown"),
        original.cell("team", f'''import team

rule = team.reopen("courier.ipynb").replace(key="outlet", {delays},
                                            required=("owner_signoff", "finance"))
for version, frame, result in (("draft", draft, before), ("latest", latest, after)):
    row = releases.loc[version]
    alt = rule(frame, schedule, evidence=approvals(version){clock})
    print(version, alt["passed"], alt["blockers"])
    assert result.passed == alt["passed"]
    assert set(result.blockers) == set(alt["blockers"])'''),
    ]


def practice(root):
    root.mkdir()
    for i, (opening, case) in enumerate(original.PAIRS, 1):
        path = root/f"{i:02d}-{LESSONS[case][0]}"
        issue(path, case, "Workbench")
        for module, name in ((HERE/"team.py", "team.py"), (HERE.parent/"check_reuse"/"team.py", "team_rules.py"),
                             (HERE.parent/"notebook_return"/"ops.py", "ops.py"),
                             (HERE.parent/"pandas_choice"/"team_pandas.py", "team_pandas.py")):
            copyfile(module, path/name)
        base = notebook(case, "Workbench")
        for name, cells in (("courier", previous(opening)), ("worked", base["cells"] + lesson(case))):
            (path/f"{name}.ipynb").write_text(json.dumps(dict(base, cells=cells), indent=1) + "\n")


if __name__ == "__main__":
    practice(Path(sys.argv[1]))
