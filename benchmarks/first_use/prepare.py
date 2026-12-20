"""Issue balanced blank-notebook tasks. Synthetic data only. Install the tested wheel for migration cases."""
import argparse
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory

from benchmarks.business.cases import manifest
from benchmarks.notebook_choice.prepare import commitment
from . import cases, team_analysis as team

HERE = Path(__file__).parent
CHOICES = {"wb": "DS Workbench (import ds_workbench as ds)",
           "py": "the team’s Python module built on pandas and SciPy (import team_analysis as team)"}
ROLES = ("close", "dashboard", "migration")
# Both presentation orders cross both models within each task.
SEATS = {f"Q{3*i+j+1:02d}": (task, model, order)
         for i, (model, order) in enumerate((("6.3", "wb"), ("6.2", "py"), ("6.2", "wb"), ("6.3", "py")))
         for j, task in enumerate(ROLES)}


def archive(source, root):
    import ds_workbench as ds

    log, data = source/"ledger.csv", source/"settled.csv"
    (root/"filed").mkdir()
    store = root/"trusted"
    py, wb = store/"python", store/"workbench"
    team.plan(log, records=py, unit="shop", arm="variant", treated="priority", metric="margin_21d",
              expected_n=1800, share=.5, window_days=21, minimum=1.45)
    team.review(log, data, records=py, output=root/"filed"/"python.json")
    trial = ds.plan(log, records=wb, unit="shop", treatment="variant", treated_value="priority",
                    outcome="margin_21d", expected_units=1800, expected_treated_share=.5,
                    outcome_window="21 days", outcome_type="continuous", minimum_effect=1.45,
                    experiment_id="priority", assignment_snapshot="S1")
    trial.review(data, snapshot="D21").export(root/"filed"/"workbench.json")


def prepare(root, seat, *, seats=SEATS, frozen=None):
    task, _, order = seats[seat]
    root.mkdir(parents=True)
    (root/"out").mkdir()
    (root/"vault").mkdir()
    if task == "dashboard":
        cases.dashboards(root)
    elif task == "close":
        cases.shops(root)
    else:
        copyfile(HERE/"close.md", root/"agreement.md")
        with TemporaryDirectory() as tmp:
            source = Path(tmp)
            data = cases.shops(source)
            copyfile(source/"ledger.csv", root/"ledger.csv")
            good = "lake" if seat in {"Q03", "Q06"} else "river"
            cases.rebuilds(root, data, good=good)
            if frozen is None:
                archive(source, root)
            else:
                for file in ("filed/python.json", "filed/workbench.json", "trusted/python/pin.json",
                             "trusted/python/plan.json", "trusted/workbench/plan.json", "trusted/workbench/receipt.sha256"):
                    (root/file).parent.mkdir(exist_ok=True, parents=True)
                    copyfile(frozen/file, root/file)
    options = " and ".join(CHOICES[key] for key in (("wb", "py") if order == "wb" else ("py", "wb")))
    content = (HERE/(task+".md")).read_text()+"\n"+(HERE/"desk.md").read_text().replace("{options}", options)
    (root/"TASK.md").write_text(content)
    return manifest(root)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("directory", type=Path)
    folder = cli.parse_args().directory
    print(commitment({k: prepare(folder/k, k) for k in SEATS}))
