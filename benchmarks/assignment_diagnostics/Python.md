# Ordinary Python

The Python environment includes pandas, NumPy and SciPy. You may use or adapt these building blocks. Independent pins are text with optional final newline. The plan pin covers the canonical JSON of plan.json. The plan's assignments_sha256 covers all sorted (account, arm) pairs from roster.csv. Check the planned size and uniqueness too.

```python
import hashlib, json
from pathlib import Path
from decimal import Decimal
import pandas as pd

def read(name):
    return pd.read_csv(name, dtype="string", keep_default_na=False)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def fingerprint(obj):
    return sha(json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("ascii"))

def components(table):
    cents = [int(Decimal(x) * 100) for x in table.revenue]
    return dict(order=fingerprint(list(table.account)),
                values=fingerprint(sorted(zip(table.account, cents))))
```

If original.csv is present, validate its roster before using its components as the baseline. If the original is gone, receipt.pin covers the exact bytes of evidence.json. This file records protocol_sha256 (the plan pin) and the original order and values fingerprints from components. Authenticate the bytes and check the link to the independently pinned plan before comparing.
