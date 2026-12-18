# Peer handoff rehearsal records

**Simulations only.** See the [interpretation](../../docs/PEER_REHEARSAL.md), [plan](PLAN.md) and [incident and replication decision](DEVIATION.md). These files belong to two separate runs of the [human pilot](../../examples/handoff_pilot/README.md) using model participants. They are outside the release evidence and the human study. Do not copy records into a study kit.

## Reproduce the scoring

From the repository root, run the following offline. The replay uses the pilot's observation validator, agreement and adjudication logic, success rule, capped comparison and paired summary directly. It also checks the two clocks and prints role-specific execution counts. It runs no participant code and needs no API, study kit, wheel or model access.

```bash
.venv/bin/python -m benchmarks.peer_rehearsal.replay
.venv/bin/python -m pytest tests/test_peer_rehearsal.py
```

* `first/` retains all original attempts including the interruption. `timing/` is the separately planned replication. Each uses the frozen schedule with the ticket and reader labels replaced **after grading** by pair and reviewer period. For example, D1.1 is the first review in D1, which uses that author's second handoff. No masked ID or study answer appears here.
* `observations.csv` preserves the scorer inputs. The observer checked the executed scripts, outputs and written comparisons. Assistance and deviations also use participant reports and access logs. Confidence is the reviewer's own rating. The records cannot detect unobserved external activity.
* `timing.csv` has one row per attempted role and task. D2's missed reviews in the replication contribute no timing or grade rows. Orientation runs from reference release to file release. Task time runs from file release to the first submission signal. Each phase has a monotonic and wall-clock duration in milliseconds. Durations use nearest milliseconds except the monotonic task time, rounded up to preserve the original ceiling in seconds. First execution start and last finish are elapsed milliseconds in the task. Exit codes are in launch order. Multiple launches may reflect exploration, verification or recovery. A process can handle a bad input and exit zero. Execution offsets do not isolate reading, thinking or writing time.
* `bound` on the author row comes from the kit's seal check. The submission fingerprint is SHA-256 over the UTF-8 compact, sorted JSON map of submitted filenames to lowercase SHA-256 digests of the original file bytes. Hashes allow comparisons with retained synthetic submissions. They cannot establish custody or reasoning independently.
* `reader1.csv` and `reader2.csv` preserve independent grades. `resolve.csv` contains decisions for disagreements only. Positive items, unsafe claims and whole-handoff abstentions are separate. See the [rubric](../../examples/handoff_pilot/RUBRIC.md).

The raw material was checked in separate disposable kit extractions. At each transfer the observer compared first-submission hashes, verified the kit and sealed the handoff once. For each round we checked packet and card digests, pin delivery, first submission, unchanged inputs, role and order, execution windows and confidence collection. The two independent readers received separate masked directories without order, elapsed time, author material or observer records. A successful replay audits the published arithmetic. It cannot repeat the model sessions or reconstruct a participant's answer from a digest.
