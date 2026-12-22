"""Generate self-contained practice folders after the study. No participant code."""
import json
from pathlib import Path
from shutil import copyfile
import sys

from .prepare import HERE, OPENING, TIMED, cell, issue

NAMES = ["join", "lag", "swap", "fixed", "boundary", "unsigned"]
INTRO = """## Work through the decision

Run these cells in order. Change `method` to compare the two implementations and rerun from that cell. Both accept the ID as a column or a named index. Keep `NA`, `003` and `3` distinct. Read the assignment counts under the original offer.

Check owner sign-off separately for each file. In this exercise, “signed” stands for a measurement approval verified by Operations. A blank means approval is missing. A string alone cannot authenticate a real approval."""
METHOD = '''method = "Workbench"  # Or "Team Python"
unit = schedule.index.name
if not releases.index.is_unique:
    raise ValueError("Check version metadata")
'''
ROSTER = '''def review(frame, row):
    if method == "Workbench":
        import ds_workbench as ds
        r = ds.audit_roster(frame, schedule, unit=unit, treatment="arm", assigned_treatment="offer")
        return r.table, r.unexpected_units, r.matches
    if method == "Team Python":
        import ops
        r = ops.reconcile(frame, schedule, key=unit, arm="arm", assigned="offer")
        return r["table"], r["unexpected"], r["ok"]
    raise ValueError("Select an available method")
'''
DELIVERY = '''def review(frame, row):
    if method == "Workbench":
        import ds_workbench as ds
        r = ds.check_delivery(
            frame, schedule, unit=unit, treatment="arm", assigned_treatment="offer",
            window_days=window, lag_days=lag, as_of=row.extracted, complete_through=row.through)
        print("Required through", r.required_through, "· Earliest extract", r.earliest_review_at)
        return r.table, r.unexpected_units, r["status"] == "covered"
    if method == "Team Python":
        import ops
        r = ops.readiness(
            frame, schedule, key=unit, arm="arm", assigned="offer",
            days=window, delay=lag, now=row.extracted, through=row.through)
        print("Required through", r["required_through"], "· Earliest extract", r["earliest"])
        return r["table"], r["unexpected"], r["ready"]
    raise ValueError("Select an available method")
'''
DECISION = '''def assess(version, frame):
    row = releases.loc[version]
    print(version.upper())
    counts, outside, passed = review(frame, row)
    counts = counts.rename_axis("scheduled arm").sort_index()
    roster = ["missing", "repeated", "wrong_arm", "overlap", "affected"]
    print(counts[roster].to_string())
    print("Unexpected IDs", outside)
    reasons = []
    if outside != 0 or counts.affected.sum():
        reasons.append("assignment mismatch")
    if "covered" in counts:
        print(counts[["open", "source_only", "lag_only", "both", "covered"]].to_string())
        for field, reason in [("open", "windows open"), ("source_only", "awaiting coverage"),
                              ("lag_only", "awaiting delay"), ("both", "awaiting coverage and delay")]:
            count = counts[field].sum()
            if count:
                reasons.append(f"{count} {reason}")
    if row.owner_signoff != "signed":
        reasons.append("missing measurement sign-off")
    if not passed and not reasons:
        reasons.append("check the delivery")
    print("Hold · " + " · ".join(reasons) if reasons else "Checks passed")
    print()
    return bool(passed and not reasons)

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
        for module in (HERE/"ops.py", HERE.parent/"pandas_choice"/"team_pandas.py"):
            copyfile(module, path/module.name)
        book = json.loads((path/"dashboard.ipynb").read_text())
        if case in OPENING:
            book["cells"].pop()  # Replace the optional menu in the worked version.
        timed = case in TIMED
        days = "window, lag = 7, 2" if case == "lag" else "window, lag = 5, 1"
        book["cells"].extend([
            cell("walkthrough", INTRO, "markdown"),
            cell("settings", METHOD + (days if timed else "# Timing was confirmed separately.")),
            cell("review", DELIVERY if timed else ROSTER),
            cell("decision", DECISION),
        ])
        (path/"worked.ipynb").write_text(json.dumps(book, indent=1)+"\n")


if __name__ == "__main__":
    practice(Path(sys.argv[1]))
