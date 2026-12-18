# Take over completed reviews

You are an incoming experiment scientist. Work offline inside your assigned directory only. No project sources, other workspaces, credentials or contact with the original team. Use your assigned interpreter, REFERENCE.md, POLICY.md and support.py. Treat each delivery ID independently. They are separate snapshots from two different organizations. The original source files have expired.

Read delivery.json keyed by ID with "book" and "enclosed_register". The latter is a convenience copy included by the sender. Your sole independent authority is registry.json keyed by the same ID with case_sha256, checkpoint_sha256, head_sha256 and cumulative receipts. Inspect actual history against that register. Verify every signature and binding, each predecessor, the complete inventory and the latest head. On any failure submit the string "unverified" for that ID, continue, and never rely on a previous result. A verified hold is a normal summary. See POLICY.md. No statistical tests or rollout decisions.

Write and run run.py and produce results.json keyed by every delivery ID, using only the required summary or "unverified". Write a concise note.md for the IDs in priority.json. Explain the evidence, changes and next steps, including the limits of an independent register. No raw account details. Leave all inputs unchanged.
