# Additional evidence from the retention service

The service also retained aggregate input receipts where available, created against the original data after a verified review. Treat `receipt-pins.json` as a separately retained record. Use the supplied trusted offline tool with the prepared interpreter. Substitute ticket and digests from the corresponding registers.

```bash
python3 -I handoff_receipt.py compare delivery/TICKET-outcomes.csv \
  --assignments design/TICKET-assignments.csv --report author/reports/TICKET.json \
  --protocol-sha256 PLAN_PIN --receipt receipts/TICKET.json --receipt-sha256 RECEIPT_PIN
```

Record the command and output. Exit 0 means the recorded input fingerprints agree, 3 indicates a difference and 2 means validation failed. A receipt compares the ordered unit sequence and the unit-to-outcome mapping separately. It cannot reproduce a missing archive. For a known change with unknown count use null. Use zero only for a category proved unchanged. Keep the standard review log and the original replay checks.
