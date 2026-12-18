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


def timeline(records):
    """Keep the current hold in view while inspecting historical decisions."""
    captions = [
        ("Follow-up in progress", "All 400 rows have numbers, but half the windows are still open. The rest are too recent to trust."),
        ("Source behind", "Every window has closed. Only the earlier cohort has cleared both the source cutoff and the reporting lag."),
        ("One outcome missing", "The source covers every window. One treated account has no observed outcome. Treating a blank as zero would change the question."),
        ("First complete export", "The last blank was filled. This is the only statistical review. A later correction put the result below on hold."),
        ("Rows reordered", "Every account retains its outcome. No new treatment comparison is needed."),
        ("Values revised", "A later delivery changed outcomes by account while preserving the totals. Suspend reliance on the earlier review."),
        ("Values restored", "The latest export matches the reviewed values again. Ask the source owner to reconcile the intervening correction before relying on the result."),
    ]
    buttons, panels = [], []
    for i, (result, (title, text)) in enumerate(zip(records, captions, strict=True), 1):
        counts = result["counts"]
        share = counts["ready"] / sum(counts.values())
        buttons.append(f'<button type="button" aria-controls="delivery{i}"><span class="day">'
                       f'<span>Mar {int(result["as_of"][8:10])}</span><span>{counts["ready"]} ready</span></span>'
                       f'<b>{title}</b><span class="track"><i style="width:{share:.2%}"></i></span></button>')
        panels.append(f'<section class="panel" id="delivery{i}"><div class="eyebrow">Delivery {i} of 7</div>'
                      f'<p>{text}</p>{result._repr_html_()}</section>')
    template = Path(__file__).with_suffix(".html").read_text(encoding="utf-8")
    return template.replace("<!--CHOICES-->", "".join(buttons)).replace("<!--PANELS-->", "".join(panels))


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
    records = []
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
            records.append(result)
            frame.to_csv(output / f"{i}.csv", index=False)
            (output / f"{i}.json").write_text(json.dumps(result, indent=2, allow_nan=False))
            (output / f"{i}.html").write_text('<!doctype html><meta charset="utf-8">'
                                             '<meta name="viewport" content="width=device-width, initial-scale=1">'
                                             '<title>Signup follow-up</title>' + result._repr_html_())
        previous, head = result, result["checkpoint_sha256"]
        print("Checkpoint", head)
    if output:
        (output / "timeline.html").write_text(timeline(records), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, help="Optional new folder for CSVs, checkpoints and HTML.")
    run(parser.parse_args().out)
