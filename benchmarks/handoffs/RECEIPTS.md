# Additional evidence from the retention service

The original scientist issued receipts during the registered reviews. Where available, the service separately retained digest pins in `receipt-pins.json`. Treat that file and register.json as independent trusted records. Verify each supplied receipt against the delivery using the installed command with the plan and receipt digests from the corresponding registers.

```bash
ds-review delivery/TICKET-outcomes.csv --assignments design/TICKET-assignments.csv \
  --report author/reports/TICKET.json --protocol-sha256 PLAN_PIN \
  --compare-receipt receipts/TICKET.json --receipt-sha256 RECEIPT_PIN
```

Record the command and output. Exit 0 means the recorded fingerprints agree, 3 indicates a difference and 2 means validation failed. A receipt compares the ordered unit sequence and the unit-to-outcome mapping separately. It cannot reproduce a missing archive. For a known change with unknown count use null. Use zero only for a category proved unchanged. Never derive a replacement pin from received material.

In `out/checks.json` add a `receipt` field per ticket with a supplied receipt. Copy the status from stdout (`same`, `order`, `values`, `values_and_order` or `invalid`). Use `unverified` when a separate pin is missing. Preserve the standard review log and original replay checks if requested in TASK.md.
