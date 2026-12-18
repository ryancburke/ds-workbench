# Verify the inherited investigation archive

Only the aggregate records from one earlier visit remain. The operator kept registry.json separately before archive retrieval. Treat this register as trusted. Check every returned record in evidence.json against its corresponding pins before interpreting it. Do not repair anything, import old work or rely on remembered facts. You have no CSVs. Use the same toolkit and interpreter.

Submit verify.py, run it here and write verified.json keyed by every registry code. For each intact record return exactly the original results.json entry using only this verified evidence. Use the JSON string "unverified" for a record you cannot authenticate. Never include a decision for an unverified record. Write note.md explaining what to do about any failures and what this verification can and cannot establish. No outside files or help.

For ordinary Python, registry values include digest for the entire evidence object (support.digest), plan_sha256 and head_sha256. Check all three before returning its result. For Workbench the registry values are the three pins accepted by ds_workbench.verify_investigation(record, **pins). It returns the checked dictionary or raises ValueError. Use the fields defined in TASK.md. No further work after this packet.
