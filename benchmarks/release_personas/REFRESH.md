# Overnight margin feed · on-call scientist

The launch committee has retained yesterday's accepted per-account margin export and design record. The warehouse republishes the same closed window every night. Operations needs an unattended check before reusing yesterday's review. Your colleague will run your code on later deliveries without editing it.

Use the separately retained `original.csv`, assignment log and pinned plan in this directory. `latest.csv` is the new delivery. The roster and original analysis are fixed. The warehouse includes a non-analytical note column. Every account must have one finite numeric value. Compare the three registered fields as typed data. Treat labels and IDs literally. The note, column order and decimal formatting do not matter. Row order is part of the stored snapshot.

Classify the delivery under this policy, in priority order.

- `invalid` means the plan or log fails verification, either extract has repeated, absent or new accounts, assignments differ from the frozen mapping, or a required value is missing or malformed.
- `changed` means at least one account has a different numeric outcome. Quarantine the old conclusion even if the estimated effect is unchanged.
- `reordered` means only the sequence of analysis rows differs. Preserve the old report and verify a separately versioned snapshot before use.
- `same` means exact agreement on the typed analysis data in the original order. Only this status permits reusing yesterday's result.

Write `out/review.py` and run it from this directory. It must produce `out/decisions.json` containing a single `decision` field. Exit normally even on an invalid delivery. Leave reproducible supporting evidence of the comparison and a short `out/answer.md` for the duty team. No raw account identifiers or individual records in the handoff. Do not repair inputs. Other deliveries will be checked in fresh directories with the same filenames.
