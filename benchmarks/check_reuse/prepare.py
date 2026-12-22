"""Same six synthetic cases and paired assignments as the first notebook exercise."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from benchmarks.business.cases import manifest
from benchmarks.notebook_return import prepare as original

HERE = Path(__file__).parent
SEATS = original.SEATS
MENU = """### Optional notebook shortcuts

The same Python environment is available across departments. Use either installed library, both or your own code. Both accept ID columns or named indexes, support .replace(...) for changed settings and accept version-specific assertions. You must check the source record yourself. Public inline help is available.

{examples}"""


def example(option, timed):
    wb = option == "Workbench"
    title = "DS Workbench" if wb else "Team Python"
    setup = ('import ds_workbench as ds\ncheck = ds.checks(unit="shop", treatment="arm", assigned_treatment="offer",'
             if wb else 'import team\ncheck = team.rules(key="shop", arm="arm", assigned="offer",')
    days = ("window_days=7, lag_days=2, " if wb else "days=7, delay=2, ") if timed else ""
    times = ("as_of=row.extracted, complete_through=row.through, " if wb
             else "now=row.extracted, through=row.through, ") if timed else ""
    result = ('r.passed, r.blockers, r.table, r.unexpected_units' if wb else
              'r["passed"], r["blockers"], r["table"], r["unexpected"]')
    if timed:
        result += ', r.required_through, r.earliest_review_at' if wb else ', r["required_through"], r["earliest"]'
    return f'''**{title}**

```python
{setup}
                  {days}required="owner_signoff")
row = releases.loc["latest"]
r = check(latest, schedule, {times}
          evidence={{"owner_signoff": row.owner_signoff == "signed"}})
{result}
```'''.replace(", \n", ",\n")


def notebook(case, first):
    book = original.notebook(case, first)
    if case in original.OPENING:
        options = [first, "Team" if first == "Workbench" else "Workbench"]
        examples = "\n\n".join(example(o, case in original.TIMED) for o in options)
        book["cells"][-1]["source"] = MENU.format(examples=examples)
    return book


def issue(folder, case, first):
    original.issue(folder, case, first)
    (folder/"dashboard.ipynb").write_text(json.dumps(notebook(case, first), indent=1)+"\n")
    return manifest(folder)


def inventory():
    with TemporaryDirectory() as tmp:
        return {seat: [issue(Path(tmp)/seat/str(j), case, first) for j, case in enumerate(pair)]
                for seat, (_, first, *pair) in SEATS.items()}


if __name__ == "__main__":
    print(json.dumps(inventory(), indent=2))
