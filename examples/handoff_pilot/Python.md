# Ordinary Python · reference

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

The plan and ordered lists use SHA-256 of compact, sorted-key ASCII JSON. The roster commits sorted account and arm pairs. The two table checks cover the ID list in file order and sorted ID and integer-cent pairs.

```python
import hashlib
from decimal import Decimal

def sha(data):
    return hashlib.sha256(data).hexdigest()

def fingerprint(obj):
    return sha(json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("ascii"))

def check_roster(frame):
    if fingerprint(plan) != pin:
        raise ValueError("Check plan")
    for table in (log, frame):
        if len(table) != plan["expected_units"] or not table.account.is_unique:
            raise ValueError("Check count and IDs")
        if fingerprint(sorted(zip(table.account, table.arm))) != plan["assignments_sha256"]:
            raise ValueError("Check assignments")

def components(frame):
    cents = [Decimal(x)*100 for x in frame.revenue]
    if not all(c.is_finite() and c == int(c) for c in cents):
        raise ValueError("Check amounts")
    return dict(order_sha256=fingerprint(list(frame.account)),
                outcomes_sha256=fingerprint(sorted(zip(frame.account, map(int, cents)))))
```

## Handoff format

Use `None` for no departure, otherwise `dict(action="…", reason="…")` with the actual facts in single-line text. A note outside the JSON is separate and unauthenticated. Avoid individual records and sensitive details. Start a fresh directory for each round.

```python
def save(frame, departure):
    evidence = dict(protocol_sha256=pin, override=departure, **fit(frame), **components(frame))
    data = json.dumps(evidence, indent=2, allow_nan=False).encode()
    Path("evidence.json").write_bytes(data)
    Path("receipt.pin").write_text(sha(data))

def recover():
    data = Path("evidence.json").read_bytes()
    if sha(data) != Path("receipt.pin").read_text().strip():
        raise ValueError("Check evidence")
    evidence = json.loads(data)
    if evidence["protocol_sha256"] != pin or fingerprint(plan) != pin:
        raise ValueError("Check plan")
    return evidence
```

Authors call `check_roster(frame)` before `save(frame, departure)`. Reviewers use `recover()` and check each delivery with `check_roster`. Compare each key returned by `components` against its saved value. The fields returned by `fit` have the same names in the evidence. Stop on invalid inputs. A failure to authenticate evidence precludes claims about agreement or difference.
