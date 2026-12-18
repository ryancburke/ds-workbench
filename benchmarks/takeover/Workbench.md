# Python with Workbench

Use the installed ds_workbench package and scientific Python. The inherited program uses review_update. In results.json, matches_review compares to the original outcome mapping. prior_mature_changed and order_changed compare to the previous scheduled export. The status includes history.

For a proposed reconstruction use support.read to preserve literal strings. The authenticated review.json checkpoint includes the original report in its review field. With that pinned report and the roster, use the public comparison API without updating the experiment.

```python
from ds_workbench import compare_handoff_receipt, receipt_digest

comparison = compare_handoff_receipt(
    candidate, assignments=roster[["account", "arm"]], report=report,
    protocol_sha256=report["protocol_sha256"], receipt_sha256=receipt_digest(report))
```

The comparison checks the roster and returns outcomes_changed and order_changed independently. It can raise ValueError on an invalid assignment log or export. Use decimal.Decimal on strings for exact differences. The recovery file's receipt check never advances the checkpoint.
