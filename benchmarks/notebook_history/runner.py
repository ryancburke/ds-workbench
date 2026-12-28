"""Record access separately from substantive notebook calls. Only execute trusted code."""
import json
from pathlib import Path
import sys

if __package__:
    from benchmarks.check_reuse import runner as kernel
else:
    import _kernel as kernel


def main():
    kernel.TOOLS = {**kernel.TOOLS, "team_rules": {"assess"}, "team": {"reopen"},
                    "ds_workbench.check_history": {"open_checks", "use"},
                    "ds_workbench.pandas_checks": {"__call__", "compare"}}
    if sys.argv[1:] == ["prior"]:
        book = json.loads(Path("courier.ipynb").read_text())
        for cell in book["cells"]:
            if cell["id"].startswith("analysis-"):
                print(cell["source"]+"\n")
        with Path("activity.jsonl").open("a") as log:
            log.write(json.dumps(dict(action="prior", calls=[], ok=True))+"\n")
        return
    kernel.main()


if __name__ == "__main__":
    main()
