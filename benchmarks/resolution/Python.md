# Ordinary Python

Use the standard library and installed scientific libraries. The operator supplied the same frozen request, candidate mapping summaries, declarations and independent digests as for the other toolkit.

```python
from support import digest, stamp
assert digest(request) == pins["request_sha256"] == evidence["request_sha256"]
assert digest(evidence) == pins["evidence_sha256"]
assert request["checkpoint_sha256"] == pins["checkpoint_sha256"]
```

digest(obj) hashes compact sorted JSON with SHA-256. stamp(value) returns an offset-aware datetime. Apply the policy in TASK.md. Use request["candidates"][label] for complete and outcomes_sha256. Compare the selected mapping to current_outcomes_sha256 and review_outcomes_sha256 in the request.

Preserve each record in records.json as `{**pins, "result": answer}` where answer is the entry in results.json. The operator will retain a separate digest of this record.
