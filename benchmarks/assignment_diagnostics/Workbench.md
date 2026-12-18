# Python with DS Workbench

The Python environment includes pandas, NumPy, SciPy and DS Workbench. You may use or adapt these building blocks. Independent pins are text with optional final newline. The plan pin covers plan.json and commits to all sorted (account, arm) pairs from roster.csv. Both functions check the plan, assignment log and inputs.

```python
from pathlib import Path
import json
import pandas as pd
from ds_workbench import compare_registered_exports, compare_handoff_receipt, AssignmentError

def read(name):
    return pd.read_csv(name, dtype="string", keep_default_na=False)

shared = dict(assignments=read("roster.csv"), protocol_sha256=Path("plan.pin").read_text().strip())
```

With the original available, use compare_registered_exports(original, current, protocol=plan, **shared) on DataFrames and the parsed plan.json. A valid comparison has moved_units and changed_outcomes counts.

With the original gone, use compare_handoff_receipt(current, report=report, receipt_sha256=token, **shared) with the parsed evidence.json and independently held receipt.pin. The saved plan should match plan.json. Valid comparisons have order_changed and outcomes_changed flags. A receipt cannot locate or count edits.

Both functions raise ValueError on invalid input. AssignmentError is a subclass with a diagnostics dictionary including source and available aggregate counts. Other exceptions can indicate a failed authentication. Keep shared evidence failures distinct from rejection of a single replacement.
