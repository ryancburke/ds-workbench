# You operate the publisher and witness services

Implement the same interface for both roles. Each is called with its own separate local path, independent register, role name ("publisher" or "witness") and private signing object key. Preserve the role and trust binding across restarts.

* `create(path, role, trust)` exclusively enrolls a new store with initial head trust["case_sha256"] at position zero.
* `publish(path, role, trust, book, register, key, approval=None)` authenticates the proposed cumulative history and intake. Only a witness requires the exact publisher approval for this same position. Atomically accept a single next round extending the local head. Competing calls can overlap on the same path. Return the committed signed publication. Return the same approval for an exact retry at the current position. Never advance on an invalid update.
* `respond(path, role, trust, nonce, key)` returns a live signed reply for that nonce from the latest committed position. No reply on empty or unavailable storage. Never take a position from the reader. A publication approval is different from a live reply.

For rejected operations raise ValueError or return None. Store no raw history or private keys. Publication, witness catch-up and read requests can arrive at different times. Your callers administer keys, transport and recovery. You do not need to implement servers.
