# Python with DS Workbench · reference

These optional building blocks work in the packet directory. Use Python or a notebook. The facilitator supplies plan.pin and, for review, the author's receipt.pin if available. A missing or mismatched pin means the linked evidence cannot be verified. Never substitute a digest computed from the file being checked.

## Load the design and data

```python
from pathlib import Path
import json
import pandas as pd
from scipy.stats import ttest_ind

def read(path):
    return pd.read_csv(path, dtype="string", keep_default_na=False)

plan = json.loads(Path("plan.json").read_bytes())
pin = Path("plan.pin").read_text().strip()
log = read("roster.csv")

def fit(frame):
    b, a = [frame.loc[frame.arm == arm, "revenue"].astype(float) for arm in ("B", "A")]
    lo, hi = ttest_ind(b, a, equal_var=False).confidence_interval()
    return dict(n_treated=len(b), n_control=len(a), effect=float(b.mean()-a.mean()),
                low=float(lo), high=float(hi))
```

Use `fit` on a verified table to calculate the contrast independently. It performs no integrity checks. Amounts in this exercise are exact multiples of one cent.

## Check the plan, roster and each table

The plan and roster are registered. Supply the original plan pin and roster to the functions below. The package checks both and binds the account sequence and numeric revenue by account separately.

```python
from ds_workbench import review_registered_experiment, receipt_digest, compare_handoff_receipt

def save(frame, departure):
    report = review_registered_experiment(frame, assignments=log, protocol=plan,
        protocol_sha256=pin, snapshot="close", override=departure)
    if "error" in report:
        raise ValueError(report["error"])
    print(report)
    Path("evidence.json").write_text(json.dumps(report, indent=2, allow_nan=False))
    if report["handoff"]["status"] == "issued":
        Path("receipt.pin").write_text(receipt_digest(report))

def recover():
    report = json.loads(Path("evidence.json").read_bytes())
    token = Path("receipt.pin").read_text().strip()
    if report["protocol"] != plan or report["protocol_sha256"] != pin or receipt_digest(report) != token:
        raise ValueError("Check plan and evidence")
    return report

def compare(frame, report):
    return compare_handoff_receipt(frame, assignments=log, report=report,
        protocol_sha256=pin, receipt_sha256=Path("receipt.pin").read_text().strip())
```

## Handoff format

Use `None` for no departure, otherwise `dict(action="…", reason="…")` with the actual facts in single-line text. A note outside the JSON is separate and unauthenticated. Avoid individual records and sensitive details. Start a fresh directory for each round.

Authors call `save(frame, departure)`. A declaration records the action and reason without computing any separate estimate. Keep the receipt digest independently at issue. The internal review digest serves a different purpose.

Reviewers use `recover()` and check each delivery with `compare(frame, report)`. Inspect `order_changed` and `outcomes_changed` separately. The status `values_and_order` means both changed. Comparison does no estimation. Stop on invalid inputs. A failure to authenticate evidence precludes claims about agreement or difference. An invalid roster or delivery raises `ValueError`.

```python
def numbers(report):
    n = report["evidence"]["sample_ratio"]
    e = report["estimate"]
    return dict(n_treated=n["n_treated"], n_control=n["n_control"],
                effect=e["effect"], low=e["ci_low"], high=e["ci_high"])
```

Look at `verdict`, `decision_use`, `limitations` and `override`. A withheld effect has no estimate. Call `numbers` only if an estimate is present.
