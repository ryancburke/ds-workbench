"""Reissue all roster-first pairs with labeled print examples on the revised build."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from benchmarks.business.cases import manifest
from . import prepare

HERE = prepare.HERE
SEATS = {seat: row for seat, row in prepare.SEATS.items() if row[2] == "join"}


def notebook(case, first):
    book = prepare.notebook(case, first)
    if case == "join":
        menu = book["cells"][-1]
        substitutions = [
            ('r.passed, r.blockers, r.table, r.unexpected_units',
             'print(r.passed, r.blockers)\nprint("Unexpected IDs", r.unexpected_count)  # Count, e.g. 1\n'
             'print(r.roster.to_string())'),
            ('r["passed"], r["blockers"], r["table"], r["unexpected"]',
             'print(r["passed"], r["blockers"])\nprint("Unexpected IDs", r["unexpected"])  # Count, e.g. 1\n'
             'print(r["table"].to_string())'),
        ]
        for old, new in substitutions:
            if menu["source"].count(old) != 1:
                raise ValueError("Check opening examples")
            menu["source"] = menu["source"].replace(old, new)
    return book


def issue(folder, case, first):
    prepare.issue(folder, case, first)
    (folder/"dashboard.ipynb").write_text(json.dumps(notebook(case, first), indent=1)+"\n")
    return manifest(folder)


def inventory():
    with TemporaryDirectory() as tmp:
        return {seat: [issue(Path(tmp)/seat/str(j), case, first) for j, case in enumerate(pair)]
                for seat, (_, first, *pair) in SEATS.items()}


if __name__ == "__main__":
    print(json.dumps(inventory(), indent=2))
