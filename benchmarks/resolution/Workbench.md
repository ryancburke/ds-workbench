# Python with Workbench

Use the installed public API to resolve each case. The request and evidence digests and current checkpoint are supplied by the register.

```python
from ds_workbench import resolve_revision
record = resolve_revision(request, evidence=evidence, **pins)
```

This checks the pins and applies the policy in TASK.md. The returned dictionary contains action, issues and selected. When present, selected is a dictionary with the export label under export. When the case is held, selected is None. A mismatch to the supplied pins raises ValueError. Preserve the entire returned dictionary per case in records.json. Never change the digest or scope. The object also has a plain-text summary.
