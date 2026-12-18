# Python with Workbench

Use the installed public API. The custodian already issued the signature. Replay it with support.RecordedSeal, which only returns that signature. Workbench must verify it. Still perform the independent raw file check from TASK.md.

```python
from ds_workbench import close_round, verify_collection
from support import RecordedSeal
row = p["incoming"]
book = close_round(p["book"], row["submissions"], **p["previous"],
                   signing_key=RecordedSeal(row), closed_at=row["closed_at"],
                   submission_receipts=p["intake"])
report = verify_collection(book, **p["current"])
```

A verification failure raises ValueError. An intact hold is a normal report. It has action, issues, selected (null or a dictionary with export), open_objections (each entry includes reviewer, round and receipt) and history. Use str(report) for a summary. Do not fall back to a previous round.
