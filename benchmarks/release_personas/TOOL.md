# Registered reviews

Use the installed Workbench registered review for in-scope experiments and its export comparison for feed checks. You may supplement them with your normal Python tools. Call ds-review using subprocess.run, capture the output and check the exit code. Use the independent retained pin in all modes.

## Review and replay

```sh
ds-review EXPORT.csv --assignments LOG.csv --protocol PLAN.json \
  --protocol-sha256 PIN --snapshot SNAPSHOT_NAME --json out/REPORT.json
ds-review EXPORT.csv --assignments LOG.csv --protocol-sha256 PIN --check out/REPORT.json
```

Choose a new report path inside out and a non-sensitive snapshot label. Exact replays print Reproduced. Exit 0 means the checks passed, 1 means caution or withheld, 2 means invalid input, 3 means the report differs. Diagnostics use stderr. Inspect findings and evidence as well as the verdict. For valid reviews with a target, practical_effect gives the minimum assessment. A binary caution with an estimate leaves it unresolved.

## Comparing registered CSVs

```sh
ds-review NEW.csv --compare ORIGINAL.csv --assignments LOG.csv \
  --protocol PLAN.json --protocol-sha256 PIN
```

Read JSON from stdout. The status field is same (exit 0), invalid (2), reordered or changed (3). The comparison checks the pinned roster and compares exact per-unit outcomes separately from row order. It estimates no effect. Any stored review still needs its own strict replay.
