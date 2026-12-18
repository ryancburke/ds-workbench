"""Reproduce a source dispute, panel disagreement and two independent endings with synthetic data."""
import argparse
from copy import deepcopy
import json
from pathlib import Path

import pandas as pd

from ds_workbench import (investigate_revision, prepare_resolution, protocol_digest, register_follow_up,
                          resolve_revision, review_update, verify_resolution)


def declaration(request, label):
    """Simulated owner record. Obtain these claims from a controlled register in real use."""
    return dict(owner="billing", export=label, version="ledger-42", ticket="ops-102",
                reason="The settlement ledger reconciles with the named export after correcting a join.",
                outcomes_sha256=request["candidates"][label]["outcomes_sha256"],
                complete_through="2026-03-20T12:00:00Z", issued_at="2026-03-20T15:00:00Z",
                request_sha256=protocol_digest(request))


def register(request, label):
    source = declaration(request, label)
    reviews = [dict(reviewer=actor, source_sha256=protocol_digest(source), decision="accept",
                    reviewed_at="2026-03-20T16:00:00Z", reason=reason)
               for actor, reason in zip(request["reviewers"], (
                   "I checked the corrected join against the reconciliation log.",
                   "I independently matched the adjustment ledger and confirmed the cutoff."))]
    return dict(request_sha256=protocol_digest(request), closed_at="2026-03-20T17:00:00Z",
                sources=[source], reviews=reviews)


def run(folder):
    folder.mkdir(parents=True)

    def save(name, value):
        (folder / f"{name}.json").write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")

    log = pd.DataFrame(dict(account=[f"{i:05d}" for i in range(400)], arm=["A", "B"]*200,
                            assigned_at="2026-03-01T12:00:00Z"))
    plan = register_follow_up(log, experiment_id="billing", assignment_snapshot="locked", unit="account",
                              treatment="arm", treated_value="B", expected_units=400, expected_treated_share=.5,
                              window_days=14, lag_days=1, outcome="revenue", outcome_type="continuous",
                              metric_unit="USD", decimal_places=2)
    original = log[["account", "arm"]].copy()
    original["revenue"] = [f"{i % 90}.25" for i in range(len(original))]
    revised = original.copy()
    revised.loc[[1, 3], "revenue"] = ["3.25", "1.25"]
    log.to_csv(folder / "log.csv", index=False)
    save("plan", plan)
    params = dict(assignments=log, plan=plan, plan_sha256=protocol_digest(plan))
    cp = None
    head = params["plan_sha256"]
    for day, (label, frame) in enumerate((("first", original), ("adjusted", revised), ("restored", original)), 17):
        frame.to_csv(folder / (label + ".csv"), index=False)
        cp = review_update(frame, **params, previous=cp, head_sha256=head,
                           as_of=f"2026-03-{day}T12:00:00Z", complete_through=f"2026-03-{day-1}T12:00:00Z")
        head = cp["checkpoint_sha256"]
        save(label, cp)
        if day == 17:
            continue
        inputs = dict(params, checkpoint=cp, checkpoint_sha256=head)
        finding = investigate_revision(frame, **inputs, review_export=original,
                                       previous_export=original if day == 18 else revised)
        save(label + "-investigation", finding)
        request = prepare_resolution(
            {"ledger": original, "adjustment": revised}, **inputs, investigation=finding,
            investigation_sha256=finding["investigation_sha256"], analyst="science", owner="billing",
            reviewers=["audit", "operations"], opened_at="2026-03-20T14:00:00Z")
        save(label + "-request", request)
        # Each scenario is a separate possible ending. These are never competing live registers.
        records = {"restoration": register(request, "ledger")} if day == 19 else {
            "correction": register(request, "adjustment"), "redeliver": register(request, "ledger")}
        if day == 18:
            records["conflict"] = deepcopy(records["correction"])
            records["conflict"]["sources"].append(declaration(request, "ledger"))
            records["incomplete"] = deepcopy(records["correction"])
            del records["incomplete"]["sources"][0]["ticket"]
            records["dissent"] = deepcopy(records["correction"])
            records["dissent"]["reviews"][1].update(decision="object", reason="The adjustment log is incomplete.")
        for name, evidence in records.items():
            save(name + "-evidence", evidence)
            pins = dict(checkpoint_sha256=head, request_sha256=protocol_digest(request),
                        evidence_sha256=protocol_digest(evidence))
            result = resolve_revision(request, evidence=evidence, **pins)
            pins["resolution_sha256"] = result["resolution_sha256"]
            save(name + "-pins", dict(pins, plan_sha256=params["plan_sha256"],
                                      investigation_sha256=finding["investigation_sha256"]))
            save(name, result)
            restored = verify_resolution(json.loads((folder / f"{name}.json").read_text()), **pins)
            (folder / f"{name}.html").write_text(
                '<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
                '<title>Revision resolution</title>' + restored._repr_html_(), encoding="utf-8")
            print(name, result["action"], result["issues"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    run(parser.parse_args().out)
