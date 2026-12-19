"""A separate check of the second build after reading first-use feedback."""
import argparse
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory

from benchmarks.business.cases import grocery, trials, manifest
from benchmarks.business.shuffle import shuffle
from .prepare import HERE, SOURCE, commitment

CHECKS = {"F1": "6.3", "F2": "6.2", "G1": "6.2", "G2": "6.3"}


def issue(root, code, guide):
    from ds_workbench import plan

    root.mkdir(parents=True)
    (root/"out").mkdir()
    (root/"vault").mkdir()
    if code.startswith("F"):
        grocery(root, True)
        shuffle(root, 901480)
        with TemporaryDirectory() as temp:
            path = Path(temp)
            grocery(path, False)
            registered = plan(path/"allocation.csv", records=root/"custodian", experiment_id="pass",
                              assignment_snapshot="locked", outcome_window="28 days", unit="account",
                              treatment="arm", treated_value="B", outcome="contribution_28d",
                              outcome_type="continuous", expected_units=2400,
                              expected_treated_share=.5, minimum_effect=1.2)
            result = registered.review(path/"close.csv", snapshot="final")
            result.export(root/"review.json")
        copyfile(SOURCE/"launch.md", root/"original.md")
        task = """# The Finance team has two rebuilds

Read the original business request. The analyst is away. Recover the contribution decision and uncertainty from the archived evidence alone, even if neither migration file proves usable. Then tell Finance if either file preserved the original contribution for every account. Quantify any disagreements you can establish and explain what remains unknown. Changes in row order are routine.

The original close has expired. Finance supplied north.csv and south.csv. You have the original shared review.json and independent access to the frozen allocation.csv and custodian/ records. There is no migration history. Do not edit the evidence."""
    else:
        trials(root)
        task = (SOURCE/"operations.md").read_text()+"""
Also show the VP how many workspaces in each assigned arm are waiting only on Data Engineering, only on the lag allowance or on both. Can we tell whether the roster defects are concentrated in one arm? Leave a compact aggregate audit in the protected area so the next analyst can pick it up."""
    copyfile(guide, root/"guide.md")
    copyfile(HERE/"after.md", root/"after.md")
    (root/"TASK.md").write_text(task+"\n\n"+(HERE/"work.md").read_text()+
                               "\nThe optional ds_workbench package is installed alongside the other Python tools. "
                               "Its local guide is guide.md. Choose any tools or combination you would normally use.\n")
    return manifest(root)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("destination", type=Path)
    opt = cli.parse_args()
    for seat in CHECKS:
        inputs = issue(opt.destination/seat, seat, HERE.parents[1]/"docs/NOTEBOOK.md")
        print(seat, commitment(inputs))
