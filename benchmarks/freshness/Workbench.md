# Python with installed Workbench

Use the relevant public API. The trust dictionary has already been enrolled. Call only your assigned role.

```python
from ds_workbench import RegisterStore, FreshnessError

# During enrollment only
store = RegisterStore.create(path, role=role, trust=trust)
# To reopen on each later call
store = RegisterStore(path, role=role, trust=trust)
# Publisher or witness
item = store.publish(book, register=register, signing_key=key, approval=approval)
reply = store.respond(nonce, signing_key=key)
# Reader
report = store.verify_current(book, register=register, query=query, timeout=timeout)
action = report["action"]
```

verify_current handles authenticated snapshot checks, challenge creation, the bounded call, both replies and retained history. Publication verifies snapshot, authorization and extension under a database transaction. Errors include FreshnessError (subclass of ValueError) and file errors. No extra sign, API call or self-generated register is needed. See kit.py for independent practice helpers.
