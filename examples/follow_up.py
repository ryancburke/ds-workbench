"""A rolling 7-day conversion metric. Run with the installed package, no network or data required."""
from pathlib import Path
import argparse
import json

import pandas as pd

from ds_workbench import protocol_digest, register_follow_up, review_update


def day(n):
    return f"2026-03-{n:02d}T12:00:00Z"


def deliveries():
    assignments = pd.DataFrame({
        "account": [f"{i:05d}" for i in range(400)],
        "arm": ["A", "B"] * 200,
        "assigned_at": [day(1)] * 200 + [day(3)] * 200,
    })
    final = assignments[["account", "arm"]].copy()
    final["converted"] = ["0", "1", "1", "0", "0", "1", "0", "0"] * 50
    gap = final.copy()
    gap.loc[203, "converted"] = ""
    corrected = final.copy()
    corrected.loc[[0, 2], "converted"] = ["1", "0"]  # An edit invisible in the totals.
    return assignments, [(9, 8, final), (11, 9, final), (12, 10, gap), (13, 11, final),
                         (14, 12, final.iloc[::-1]), (15, 13, corrected), (16, 14, final)]


def run(output=None):
    assignments, incoming = deliveries()
    plan = register_follow_up(
        assignments, experiment_id="signup", assignment_snapshot="closed",
        unit="account", treatment="arm", treated_value="B", expected_units=400,
        expected_treated_share=.5, outcome="converted", outcome_type="binary",
        window_days=7, lag_days=2, minimum_effect=.02,
    )
    # In real work the independent register supplies both pins, never the incoming CSV.
    head = pin = protocol_digest(plan)
    previous = None
    if output:
        output.mkdir(parents=True)
        assignments.to_csv(output / "assignments.csv", index=False)
        (output / "plan.json").write_text(json.dumps(plan, indent=2))
    print("Plan", pin)
    for i, (now, through, frame) in enumerate(incoming, 1):
        result = review_update(frame, assignments=assignments, plan=plan, plan_sha256=pin,
                               head_sha256=head, previous=previous, as_of=day(now),
                               complete_through=day(through))
        print(day(now), result["status"], result["counts"])
        print(result["summary"])
        if output:
            frame.to_csv(output / f"{i}.csv", index=False)
            (output / f"{i}.json").write_text(json.dumps(result, indent=2, allow_nan=False))
            (output / f"{i}.html").write_text('<!doctype html><meta charset="utf-8">'
                                             '<meta name="viewport" content="width=device-width, initial-scale=1">'
                                             '<title>Signup follow-up</title>' + result._repr_html_())
        previous, head = result, result["checkpoint_sha256"]
        print("Checkpoint", head)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, help="Optional new folder for CSVs, checkpoints and HTML.")
    run(parser.parse_args().out)
