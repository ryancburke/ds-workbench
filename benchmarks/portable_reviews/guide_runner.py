"""Paired repeat with an additional Markdown starting file and the guided team module."""
import os
from pathlib import Path
from shutil import copyfile
import sys
from tempfile import TemporaryDirectory

if __package__:
    from benchmarks.check_reuse import runner as kernel
else:
    import _kernel as kernel


if __name__ == "__main__":
    kernel.TOOLS = {
        "ds_workbench.pandas_review": {"open_review", "__call__", "_totals", "save"},
        "ds_workbench.frames": {"audit_roster"},
        "ds_workbench.notebook": {"check_delivery"},
        "team": {"load", "save"},
        "_team_json": {"run", "_sum"},
        "team_rules": {"assess"},
    }
    if sys.argv[1:] not in (["try"], ["submit"]):
        kernel.main()
    else:
        folder = Path.cwd()
        with TemporaryDirectory() as temp:
            scratch = Path(temp)
            for path in folder.iterdir():
                if path.suffix == ".csv" or path.name in {"dashboard.ipynb", "review.md"}:
                    copyfile(path, scratch/path.name)
            os.chdir(scratch)
            try:
                kernel.main()
                if sys.argv[1] == "submit":
                    copyfile(scratch/"analysis.ipynb", folder/"analysis.ipynb")
            finally:
                os.chdir(folder)
                if (scratch/"activity.jsonl").exists():
                    with (folder/"activity.jsonl").open("ab") as out:
                        out.write((scratch/"activity.jsonl").read_bytes())
