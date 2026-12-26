"""Generate self-contained practice folders after the study. No participant code."""
import json
from pathlib import Path
from shutil import copyfile
import sys

from benchmarks.notebook_return.prepare import OPENING, TIMED, cell
from .prepare import HERE, issue

NAMES = ["join", "lag", "swap", "fixed", "boundary", "unsigned"]
INTRO = """## Work through the decision

Run these cells in order. Change `method` to compare the two implementations and rerun from that cell. Both accept the ID as a column or a named index. Keep `NA`, `003` and `3` distinct. Read the assignment counts under the original offer.

Check owner sign-off separately for each file. In this exercise, “signed” stands for a measurement approval verified by Operations. A blank means approval is missing. A string alone cannot authenticate a real approval."""
METHOD = '''method = "Workbench"  # Or "Team Python"
unit = schedule.index.name
if not releases.index.is_unique:
    raise ValueError("Check version metadata")
'''
DEFINE = '''if method == "Workbench":
    import ds_workbench as ds
    check = ds.checks(unit=unit, treatment="arm", assigned_treatment="offer",
                      window_days=window, lag_days=lag, required="owner_signoff")
    print(check.code)
elif method == "Team Python":
    import team
    check = team.rules(key=unit, arm="arm", assigned="offer",
                       days=window, delay=lag, required="owner_signoff")
    print(check)
else:
    raise ValueError("Select an available method")
'''
DECISION = '''def assess(version, frame):
    row = releases.loc[version]
    flags = {"owner_signoff": row.owner_signoff == "signed"}
    print(version.upper(), "· Owner signed", flags["owner_signoff"])
    if method == "Workbench":
        times = {} if window is None else dict(as_of=row.extracted, complete_through=row.through)
        result = check(frame, schedule, evidence=flags, **times)
        print(result)
        return result.passed

    times = {} if window is None else dict(now=row.extracted, through=row.through)
    result = check(frame, schedule, evidence=flags, **times)
    print(result["table"].to_string())
    print("Unexpected IDs", result["unexpected"], "· Blockers", result["blockers"])
    if window is not None:
        print("Required through", result["required_through"], "· Earliest extract", result["earliest"])
    return result["passed"]

assess("draft", draft)
if assess("latest", latest):
    print("GO · Latest margin in cents")
    print(margin(latest).to_string())
else:
    print("HOLD · Leave the dashboard unchanged")
'''


def practice(root):
    root.mkdir()
    for i, case in enumerate(NAMES, start=1):
        path = root/f"{i:02d}-{case}"
        issue(path, case, "Workbench")
        for module in (HERE/"team.py", HERE.parent/"notebook_return"/"ops.py", HERE.parent/"pandas_choice"/"team_pandas.py"):
            copyfile(module, path/module.name)
        book = json.loads((path/"dashboard.ipynb").read_text())
        if case in OPENING:
            book["cells"].pop()  # Replace the optional menu in the worked version.
        timed = case in TIMED
        days = "window, lag = 7, 2" if case == "lag" else "window, lag = 5, 1"
        book["cells"].extend([
            cell("walkthrough", INTRO, "markdown"),
            cell("settings", METHOD + (days if timed else "window, lag = None, None  # Timing confirmed separately.")),
            cell("review", DEFINE),
            cell("decision", DECISION),
        ])
        (path/"worked.ipynb").write_text(json.dumps(book, indent=1)+"\n")


if __name__ == "__main__":
    practice(Path(sys.argv[1]))
