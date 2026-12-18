"""Replay a balanced correction with and without a trustworthy recovery.

With an installed package, run python examples/investigate_revision.py --out fresh
and open fresh/verified.html. This uses synthetic data and one registered review.
"""
import argparse
import json
from pathlib import Path

import pandas as pd

from ds_workbench import (investigate_revision, protocol_digest, register_follow_up,
                          review_update, verify_investigation)


def run(folder):
    folder.mkdir(parents=True)
    log = pd.DataFrame(dict(account=[f"{i:05d}" for i in range(400)], arm=["A", "B"]*200,
                            assigned_at="2026-03-01T12:00:00Z"))
    plan = register_follow_up(
        log, experiment_id="renewals", assignment_snapshot="closed", unit="account",
        treatment="arm", treated_value="B", expected_units=400, expected_treated_share=.5,
        window_days=7, lag_days=1, outcome="revenue", outcome_type="continuous",
        metric_unit="USD", decimal_places=2)
    original = log[["account", "arm"]].copy()
    original["revenue"] = [f"{i % 120}.50" for i in range(len(original))]
    earlier = original.copy()
    earlier.loc[[1, 3], "revenue"] = ["3.50", "1.50"]
    current = earlier.iloc[::-1].copy()
    current.loc[[0, 2], "revenue"] = ["1.75", "1.25"]

    def save(name, value):
        (folder / f"{name}.json").write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")

    log.to_csv(folder / "log.csv", index=False)
    save("plan", plan)
    # Demonstration only. Real operators must retain pins separately.
    pin = head = protocol_digest(plan)
    pins = {"plan": pin}
    shared = dict(plan=plan, assignments=log, plan_sha256=pin)
    cp = None
    for i, (name, data) in enumerate((("review", original), ("previous", earlier), ("current", current)), 10):
        data.to_csv(folder / f"{name}.csv", index=False)
        cp = review_update(data, **shared, previous=cp, head_sha256=head,
                           as_of=f"2026-03-{i}T12:00:00Z", complete_through=f"2026-03-{i-1:02d}T12:00:00Z")
        save(name, cp)
        head = pins[name] = cp["checkpoint_sha256"]

    for name, recovered in (("absent", None), ("rejected", earlier), ("verified", original)):
        finding = investigate_revision(current, **shared, checkpoint=cp, checkpoint_sha256=head,
                                       review_export=recovered, previous_export=earlier)
        save(name, finding)
        pins[name] = finding["investigation_sha256"]
        saved = verify_investigation(json.loads((folder / f"{name}.json").read_text()),
                                     plan_sha256=pin, checkpoint_sha256=head, investigation_sha256=pins[name])
        print(name, saved["vs_review"]["candidate"], saved["vs_review"]["extent"])
        (folder / f"{name}.html").write_text(
            '<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
            '<title>Revision investigation</title>' + saved._repr_html_(), encoding="utf-8")
    save("example-pins", pins)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="New directory for the example.")
    run(parser.parse_args().out)
