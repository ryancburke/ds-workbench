# Python with installed Workbench

Use the relevant public API from ds_workbench for your role. Read the parameter names carefully. All four signing and verification calls replay and validate the prior history. Mismatches raise ValueError. Pass desk as signing_key without calling sign yourself. pins is trust["pins"] in signing calls.

```python
item = sign_source(book, frame, assignments=log_frame, plan=plan, signing_key=desk,
                   reason=reason, **trust["local"], **pins)
item = sign_review(book, source, reviewer=your_role, signing_key=desk, decision=decision,
                   reason=reason, reviewed_at=when, addresses=refs, **pins)
new = close_round(book, submissions, signing_key=desk, submission_receipts=trust["intake"],
                  closed_at=when, **pins)
row = new["rounds"][-1]
report = verify_collection(new, **current_pins)
```

verify_collection requires at least one signed round. Use it after publication or as a recipient. It returns a dictionary with action, issues, selected (null or a dictionary with export), open_objections (each entry includes reviewer, round and receipt) and history. You still handle the independent transport, any receipt recovery and your own checks and decision. For CSVs use pandas.read_csv(path, dtype=str, keep_default_na=False).
