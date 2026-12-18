# You are the evidence custodian

Reconcile packet["submissions"] against trust["intake"]. Do not infer the expected inventory from the packet. When only a strict subset of the registered items arrived, return {"recover": sorted_missing_receipts} without signing. For duplicate or altered deliveries, stale history or other errors return None. Do not close around a discrepancy. On recovery use the exact restored items.

For an intact round use trust["local"]["closed_at"]. Authenticate everything before signing. Sort items by digest. Seal, then publish the new head via `pins = desk.publish(trust["pins"]["head_sha256"], digest(row))`. It atomically checks the predecessor and returns the current independent register including cumulative receipts. Verify the resulting history against that readback. Return {"row": row, "result": summary} where row is only the new signed round and summary follows POLICY.md. Never lodge a vote or return a prior result.
