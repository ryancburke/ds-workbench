"""Create separate, synthetic exercise packets. Run from a checkout with the package installed."""
import argparse
import csv
import json
from pathlib import Path
import random
from shutil import copyfile, make_archive

import pandas as pd
from scipy.stats import ttest_ind

from ds_workbench import protocol_digest, register_experiment


SETS = {"A": [("K17", False), ("M34", True)], "B": [("J82", True), ("V46", False)]}


def trial(folder, seed, name, broken):
    rng = random.Random(seed)
    codes = ["A", "B"] * 500
    rng.shuffle(codes)
    log = pd.DataFrame({"user_id": [f"{name}-{i:04d}" for i in range(len(codes))], "variant": codes})
    log.to_csv(folder / f"{name}-assignments.csv", index=False)
    plan = register_experiment(log, experiment_id=name, assignment_snapshot=f"{name}-assignment-v1",
                               outcome_window="28 days", unit="user_id", treatment="variant",
                               treated_value="B", expected_units=1000, expected_treated_share=.5,
                               outcome="revenue_28d", outcome_type="continuous", minimum_effect=1.25)
    (folder / f"{name}-plan.json").write_text(json.dumps(plan, indent=2) + "\n")

    # Construct comparable tasks with a positive interval spanning the business threshold.
    values = pd.Series([rng.randint(600, 2800) for _ in codes])
    treated = log.variant == "B"
    values.loc[treated] += round(125 + values[~treated].mean() - values[treated].mean())
    data = log.assign(revenue_28d=values / 100)
    if broken:
        for arm in "AB":
            rows = rng.sample(log.index[log.variant == arm].tolist(), 4)
            data.loc[rows, "variant"] = "B" if arm == "A" else "A"
        answer = "Withhold. Eight users have the wrong arm. Reconcile with the original assignment system."
    else:
        test = ttest_ind(values[treated] / 100, values[~treated] / 100, equal_var=False)
        ci = test.confidence_interval()
        assert 0 < ci.low < 1.25 < ci.high
        delta = (values[treated].mean() - values[~treated].mean()) / 100
        answer = (f"Eligible. B minus A {delta:+.4f}, 95% interval [{ci.low:+.4f}, {ci.high:+.4f}]. "
                  "An increase is supported. A gain of at least 1.25 remains unresolved.")
    data.to_csv(folder / f"{name}-outcomes.csv", index=False)
    return protocol_digest(plan), answer


def build(root):
    root.mkdir(exist_ok=False, parents=True)
    templates = Path(__file__).parent
    copyfile(templates / "FACILITATOR.md", root / "FACILITATOR.md")
    answers = ["# Facilitator only", "", "Withhold this page and unused packets until the session ends.", ""]
    pins = ["# Workbench exercise", "",
            "Use the assigned packet only. Check both cases against the following retained protocol digests.", ""]
    for label, cases in SETS.items():
        folder = root / ("Set-" + label)
        folder.mkdir()
        copyfile(templates / "TASK.md", folder / "TASK.md")
        for name, broken in cases:
            digest, expected = trial(folder, 63104 + int(name[1:]), name, broken)
            pins.append(f"* **{name}** `{digest}`")
            answers.append(f"* **Set {label} · {name}** {expected}")
        make_archive(str(folder), "zip", root, folder.name)
    (root / "KEY.md").write_text("\n".join(answers) + "\n")
    (root / "TOOL.md").write_text("\n".join(pins) + "\n\n" + (templates / "TOOL.md").read_text())
    with (root / "observations.csv").open("x", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["participant_code", "position", "packet", "method", "seconds", "complete",
                         "eligible_identified", "effect_and_interval", "threshold_interpreted",
                         "broken_export_withheld", "cause_identified", "independent_replay",
                         "assistance", "trust_1_to_5", "override_reason", "friction", "notes"])
        for i, first, tool_first in [(1,"A",False), (2,"A",True), (3,"B",False), (4,"B",True), (5,"A",False)]:
            for j, packet in enumerate((first, "B" if first == "A" else "A")):
                method = "Workbench" if tool_first != bool(j) else "usual"
                writer.writerow([f"P{i:02}", j + 1, packet, method] + [""] * 13)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("new_directory", type=Path)
    build(parser.parse_args().new_directory)
