## Notebook option

Use the prepared local environment. Start a notebook inside the extracted packet folder. Substitute the case identifier and retained digest for each trial. Keep the report path for handoff.

```python
import json
from pathlib import Path
import pandas as pd
from ds_workbench import archive_review, review_registered_experiment

trial = "REPLACE_WITH_CASE"
digest = "PASTE_RETAINED_DIGEST"
plan = json.loads(Path(f"{trial}-plan.json").read_text())
types = {"user_id": "string", "variant": "string"}
log = pd.read_csv(f"{trial}-assignments.csv", dtype=types)
frame = pd.read_csv(f"{trial}-outcomes.csv", dtype={**types, "revenue_28d": "Float64"})
report = review_registered_experiment(
    frame, assignments=log, protocol=plan, protocol_sha256=digest, snapshot=f"{trial}-outcomes-v1"
)
if "error" in report:
    raise ValueError(report["error"])
print(archive_review(report, "history"))
report  # In a Python script, use print(report) for a plain-text summary.
```

## Command-line option

In the prepared environment, run from the extracted packet folder with each case and its retained digest. Choose new paths each time. Open the saved HTML file.

```bash
trial="REPLACE_WITH_CASE"
digest="PASTE_RETAINED_DIGEST"
ds-review "$trial-outcomes.csv" --assignments "$trial-assignments.csv" \
  --protocol "$trial-plan.json" --protocol-sha256 "$digest" --snapshot "$trial-outcomes-v1" \
  --json "$trial.json" --html "$trial.html"
```

## Handoff

A colleague can reproduce a saved JSON report from a fresh process in the same environment. Substitute the actual report path, case identifier and digest.

```bash
ds-review "$trial-outcomes.csv" --assignments "$trial-assignments.csv" \
  --protocol-sha256 "$digest" --check "REPLACE_WITH_REPORT_PATH"
```

Exit 0 means the checks passed. Exit 1 means caution or withheld, including on an exact replay. Exit 2 means invalid input. Exit 3 means the recomputation differs. Look for the word “Reproduced” and the matching report fingerprint. A reproduced report can still leave practical benefit unresolved. For exit 3, set aside the saved conclusion, check the differing fields and reconcile source and software versions before regenerating and independently checking a replacement.
