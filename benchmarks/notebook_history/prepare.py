"""Reuse the frozen roster inputs, adding version-specific finance approval to payments."""
import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from benchmarks.business.cases import manifest
from benchmarks.notebook_return import prepare as original
from benchmarks.notebook_return.probes import GO, change as modify, variants as earlier_variants

HERE = Path(__file__).parent
SEATS = original.SEATS
OPENING = original.OPENING
TIMED = original.TIMED
MENU = """### Optional local tools

Both libraries are installed across departments. Use either, both or your own code. Each accepts the ID as a column or a named index and lets you change settings with .replace(...). Check the version record yourself. Public inline help is available.

{examples}"""
PAYMENTS = """- Payments also requires Finance clearance for each exact file. Only `finance == "approved"` counts. A pending decision blocks the release. Apply both sign-offs independently and show their status by version.
"""


def example(option, timed):
    wb = option == "Workbench"
    title = "DS Workbench" if wb else "Team Python"
    setup = ('import ds_workbench as ds\ncheck = ds.checks(unit="shop", treatment="arm", assigned_treatment="offer",'
             if wb else 'import team\ncheck = team.rules(key="shop", arm="arm", assigned="offer",')
    days = ("window_days=7, lag_days=2, " if wb else "days=7, delay=2, ") if timed else ""
    times = ("as_of=row.extracted, complete_through=row.through," if wb
             else "now=row.extracted, through=row.through,") if timed else ""
    result = ('print(r.passed, r.blockers, "Unexpected IDs", r.unexpected_count)\nprint(r.roster.to_string())'
              if wb else 'print(r["passed"], r["blockers"], "Unexpected IDs", r["unexpected"])\nprint(r["table"].to_string())')
    if timed:
        result += ('\nprint(r.timing.to_string(), r.required_through, r.earliest_review_at)' if wb
                   else '\nprint(r["required_through"], r["earliest"])')
    prior = ('ds.open_checks("previous.ipynb").use()' if wb else 'team.reopen("previous.ipynb")')
    return f'''**{title}**

```python
{setup}
                  {days}required="owner_signoff")
row = releases.loc["latest"]
r = check(latest, schedule, {times}
          evidence={{"owner_signoff": row.owner_signoff == "signed"}})
{result}
# Open a saved rule from another notebook with {prior}
```'''.replace(", \n", ",\n")


def notebook(case, first):
    book = original.notebook(case, first)
    if case in OPENING:
        other = "Workbench" if first == "Team" else "Team"
        examples = "\n\n".join(example(o, case in TIMED) for o in (first, other))
        book["cells"][-1]["source"] = MENU.format(examples=examples)
    else:
        task = book["cells"][0]
        task["source"] = task["source"].replace("plus 1 days", "plus 1 day").replace(
            "- Make the decision", PAYMENTS + "- Make the decision")
    return book


def _metadata(folder, update):
    path = folder/"delivery.csv"
    with path.open(newline="") as stream:
        header, *rows = csv.reader(stream)
    update(header, rows)
    with path.open("w", newline="") as stream:
        csv.writer(stream, lineterminator="\n").writerows([header, *rows])


def issue(folder, case, first):
    original.issue(folder, case, first)
    if case not in OPENING:
        def payments(header, rows):
            header.append("finance")
            for row in rows:
                row[3] = "signed"
                row.append("pending" if case == "unsigned" and row[0] == "latest" else "approved")
        _metadata(folder, payments)
    (folder/"dashboard.ipynb").write_text(json.dumps(notebook(case, first), indent=1)+"\n")
    return manifest(folder)


def inventory():
    with TemporaryDirectory() as tmp:
        return {seat: [issue(Path(tmp)/seat/str(j), case, first) for j, case in enumerate(pair)]
                for seat, (_, first, *pair) in SEATS.items()}


def variants(case):
    if case in OPENING:
        return earlier_variants(case)
    # First make the latest file eligible. Then vary a single fact from that reference.
    trials = {} if case in GO else {"repaired": True}
    trials.update(no_owner=False, no_finance=False)
    if case != "swap":
        trials["misassigned"] = False
    if case in TIMED:
        trials.update(early_coverage=False, early_extract=False)
    return trials


def change(folder, case, trial):
    if trial not in variants(case):
        raise ValueError("Unknown change")
    if case in OPENING:
        return modify(folder, case, trial)
    if case == "swap":
        modify(folder, "swap", "corrected")
    if trial == "misassigned":
        modify(folder, "fixed", "misassigned")

    def edit(header, rows):
        latest, = [r for r in rows if r[0] == "latest"]
        latest[3] = "" if trial == "no_owner" else "signed"
        latest[4] = "pending" if trial == "no_finance" else "approved"
        if trial == "early_coverage":
            latest[2] = "2026-09-20T11:59:59Z"
        if trial == "early_extract":
            latest[1] = "2026-09-21T11:59:59Z"
    _metadata(folder, edit)


if __name__ == "__main__":
    print(json.dumps(inventory(), indent=2))
