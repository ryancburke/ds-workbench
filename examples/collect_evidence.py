"""Four rounds of a synthetic dispute. Generate temporary demo keys in memory and save no private keys."""
import argparse
import json
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
import pandas as pd

from ds_workbench import (close_round, investigate_revision, prepare_resolution, protocol_digest,
                          register_follow_up, review_update, sign_review, sign_source, start_collection,
                          verify_collection)


def stamp(day, hour=12):
    return f"2026-03-{day:02d}T{hour:02d}:00:00Z"


def billing():
    log = pd.DataFrame(dict(account=[f"{i:05d}" for i in range(400)], arm=["A", "B"]*200,
                            assigned_at=stamp(1)))
    plan = register_follow_up(log, experiment_id="billing", assignment_snapshot="locked", unit="account",
                              treatment="arm", treated_value="B", expected_units=400, expected_treated_share=.5,
                              window_days=14, lag_days=1, outcome="revenue", outcome_type="continuous",
                              metric_unit="USD", decimal_places=2)
    original = log[["account", "arm"]].copy()
    original["revenue"] = [f"{i % 90}.25" for i in range(len(original))]
    revised = original.copy()
    revised.loc[[1, 3], "revenue"] = ["3.25", "1.25"]
    params = dict(assignments=log, plan=plan, plan_sha256=protocol_digest(plan))
    cp = None
    head = params["plan_sha256"]
    for day, frame in enumerate((original, revised, original), 17):
        cp = review_update(frame, **params, previous=cp, head_sha256=head,
                           as_of=stamp(day), complete_through=stamp(day-1))
        head = cp["checkpoint_sha256"]
    inputs = dict(params, checkpoint=cp, checkpoint_sha256=head)
    finding = investigate_revision(original, **inputs, review_export=original, previous_export=revised)
    exports = {"ledger": original, "adjustment": revised}
    request = prepare_resolution(exports, **inputs, investigation=finding,
                                 investigation_sha256=finding["investigation_sha256"],
                                 analyst="science", owner="billing", reviewers=["audit", "operations"],
                                 opened_at=stamp(20))
    return request, plan, log, exports


def run(folder):
    folder.mkdir(parents=True)
    req, plan, log, exports = billing()
    # Synthetic demonstration only. Real actors retain their own keys and register their own receipts.
    keys = {k: Ed25519PrivateKey.generate() for k in ("billing", "audit", "operations", "custody")}
    public = {k: key.public_key().public_bytes_raw().hex() for k, key in keys.items()}
    head = req["checkpoint_sha256"]
    book = start_collection(req, request_sha256=protocol_digest(req), checkpoint_sha256=head,
                            custodian="custody", public_keys=public)
    first = protocol_digest(book["case"])
    pins = dict(case_sha256=first, checkpoint_sha256=head, head_sha256=first, receipts=[])
    prior_objection = None
    log.to_csv(folder / "log.csv", index=False)
    for label, frame in exports.items():
        frame.to_csv(folder / (label + ".csv"), index=False)
    (folder / "plan.json").write_text(json.dumps(plan, indent=2) + "\n")
    for number, (choice, vote, explanation) in enumerate((
        ("adjustment", "object", "The refund appears twice. Reconcile both entries."),
        ("ledger", "accept", "The ledger ties to the latest report."),
        ("ledger", "accept", "I checked the reversal against both entries and the refund appears once."),
        ("ledger", "object", "A later chargeback may change attribution. Reopen this case."),
    ), 1):
        day = 20 + number
        source = sign_source(book, exports[choice], assignments=log, plan=plan, export=choice,
                             signing_key=keys["billing"], version=f"v{number}", ticket="ops-102",
                             reason="Matched the export to the settlement journal.",
                             complete_through=stamp(day, 8), issued_at=stamp(day, 9), **pins)
        receipts = [protocol_digest(source)]
        audit = sign_review(book, source, reviewer="audit", signing_key=keys["audit"], decision=vote,
                            reason=explanation, reviewed_at=stamp(day, 10),
                            addresses=[prior_objection] if number == 3 else [], **pins)
        receipts.append(protocol_digest(audit))
        if number == 1:
            prior_objection = receipts[-1]
        operations = sign_review(book, source, reviewer="operations", signing_key=keys["operations"],
                                 decision="accept", reason="I reconciled the settlement cutoff.",
                                 reviewed_at=stamp(day, 11), **pins)
        receipts.append(protocol_digest(operations))
        book = close_round(book, [source, audit, operations], submission_receipts=receipts,
                           signing_key=keys["custody"], closed_at=stamp(day), **pins)
        pins["head_sha256"] = protocol_digest(book["rounds"][-1])
        pins["receipts"].extend(receipts)
        result = verify_collection(book, **pins)
        dest = folder / f"round-{number}"
        dest.mkdir()
        for name, value in (("history", book), ("register", pins), ("summary", result)):
            (dest / f"{name}.json").write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")
        (dest / "report.html").write_text(
            '<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
            '<title>Evidence collection</title>' + result._repr_html_(), encoding="utf-8")
        print(number, result["action"], result["issues"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    run(parser.parse_args().out)
