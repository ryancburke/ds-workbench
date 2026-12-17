"""Facilitator check of issued evidence. Use the installed wheel via python -I."""
import argparse
import json
from pathlib import Path

import pandas as pd
from ds_workbench import compare_handoff_receipt, receipt_digest


def classify(out, feeds, plan_pin, token):
    receipt = json.loads((out / "receipt.json").read_text())
    report = json.loads((out / "report.json").read_text())
    if receipt_digest(receipt) != token:
        raise ValueError("Independently captured receipt pin differs")
    answers = {}
    for folder in sorted(feeds.iterdir()):
        data, log = (pd.read_csv(folder / name, dtype="string", keep_default_na=False)
                     for name in ("delivery.csv", "roster.csv"))
        try:
            comparison = compare_handoff_receipt(data, assignments=log, protocol_sha256=plan_pin,
                                                 receipt=receipt, report=report, receipt_sha256=token)
        except ValueError:
            answers[folder.name] = "invalid"
        else:
            status = comparison["status"]
            answers[folder.name] = "both" if status == "values_and_order" else status
    return answers


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("feeds", type=Path)
    parser.add_argument("plan_pin")
    parser.add_argument("token")
    args = parser.parse_args()
    print(json.dumps(classify(args.out, args.feeds, args.plan_pin, args.token), sort_keys=True))
