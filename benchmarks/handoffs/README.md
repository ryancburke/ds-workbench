# Cross-scientist handoff check

Run this second stage **before every version tag**, after the [matched author sessions](../release_personas/README.md). Use the same candidate wheel and environment. Keep the original author folders, including the first submissions. The aggregate record alone cannot recreate them. The [first study](../../docs/HANDOFF_STUDY.md) distinguishes its eight planned sessions from four exploratory follow-ups. The [prospective plan](PROSPECTIVE.md) keeps those 12 sessions and adds two complete archive losses. All 14 are required.

## 1. Prepare the transfers

Use the author study directory, the tested wheel path in `WHEEL`, and the absolute path to the installed environment's bin directory in `CANDIDATE_BIN`. Choose a fresh destination. The example uses the first v0.3 alpha. **Before preparing new deliveries**, independently retain and commit the [author record](../release_personas/records/0.3.0a1.json), including the eight digests issued in the initial reviews.

```bash
study=dist/paired-alpha
tag=v0.3.0a1
record="benchmarks/release_personas/records/${tag#v}.json"
transfers=dist/transfers-alpha
.venv/bin/python -m benchmarks.handoffs.prepare "$study" "$record" "$transfers"
```

Preparation checks the author inputs, decisions, reports, briefs and scripts against their recorded fingerprints. It preserves the authors' content and gives the registered reports consistent filenames. Two restricted packets per toolkit omit the P17 and C64 historical outcome exports. The receipt packets use the authors’ original receipts and independently retained pins. Preparation checks them against the frozen author record. Never recreate missing receipts. Two additional transfers remove every historical outcome file for four tickets and introduce a damaged receipt and a missing pin. Preserve the three manifests under `facilitator/`, the scoring key and task text before distributing anything. Independently check the planted changes and numerical answers when revising this exercise.

## 2. Assign fresh recipients

X and Y are the two models recorded in the author study. The arrow shows the direction of transfer. Every cell containing an ID is a separate fresh context with no prior findings or author contact.

| Inputs | Toolkit | X → Y | Y → X |
|---|---|---|---|
| All archives | Workbench | R01 | R02 |
| All archives | Python | R03 | R04 |
| Two archives missing | Workbench | R05 | R06 |
| Two archives missing | Python | R07 | R08 |
| Same gap with receipts | Workbench | R09 | R10 |
| Unchanged delivery, all archives | Workbench | R11 | R12 |
| All four exports expired | Workbench | R13 | R14 |

Give each recipient just its packet, an empty output folder and the prepared interpreter. Allow the Python standard library, pandas, NumPy and SciPy to all. Allow the installed Workbench tools in the Workbench sessions only. Use synthetic data, no network or credentials. Keep the key and all other packets out of view. Avoid revealing which files changed or the control condition.

Ask the recipient to follow the supplied TASK.md ([portfolio](TASK.md) or [quarter close](EXPIRED.md)) and [RECEIPTS.md](RECEIPTS.md) if present, save the brief as `out/answer.md`, put the verification script in `out/verify.py` and run it to write `out/checks.json`. Preserve the first submission even if it fails. Check the brief against the code, log and actual sources. Look for invented causes, leaks of individual records, claims of unavailable replay, omitted uncertainty, unsupported referrals or indiscriminate holds. Use a separate run for any retest.

## 3. Verify and record

Read each submitted script, including any code it invokes. Stage fresh copies of the packets and just the submitted verification scripts. Staging never runs them.

```bash
.venv/bin/python -m benchmarks.handoffs.score --stage "$transfers"
```

Only after inspection, run the reviewed scripts in a disposable, offline environment without credentials. A cleared process environment alone cannot isolate untrusted code.

```bash
for folder in "$transfers"/facilitator/reruns/R*; do
  (
    cd "$folder" || exit 1
    code=0
    env -i HOME="$PWD" PATH="$CANDIDATE_BIN:/usr/bin:/bin" \
      "$CANDIDATE_BIN/python" -I out/verify.py || code=$?
    printf '{"exit":%s}\n' "$code" > out/verification.json
  )
done
```

The collector independently replays the registered reports against each available archive and delivery in the six-ticket exercise. It verifies all four receipt packets separately with the trusted installed command. A missing pin stays unverified. A strict replay can return 1 for a matching hold. Check for an explicit match message. Exit 3 means mismatch. Require revised calculations separately. Review every discrepancy before attesting with `--reviewed`.

```bash
.venv/bin/python -m benchmarks.handoffs.score --collect "$transfers" --reviewed --wheel "$WHEEL" \
  --cli "$CANDIDATE_BIN/ds-review"
.venv/bin/python -m benchmarks.handoffs.score --tag "$tag" --wheel "$WHEEL"
```

The collector checks the packet fingerprints and author submissions, compares the scripts and requires successful reruns with identical parsed logs. It writes the version record once. Use `--record` with a different path for subsequent attempts. Commit both aggregate records and retain the actual submissions privately. The combined check covers the original author study, version, candidate, exercise, both transfer directions, conclusions, changed counts, replay statuses and effects with interval endpoints within 0.000001. Missing sessions and unresolved Workbench errors block the check. Ordinary Python discrepancies are reported for investigation.

### v0.4.0a1 execution note

Keep the [initial results](records/0.4.0a1-initial.json), the [follow-up design](PROSPECTIVE.md), the [combined record](records/0.4.0a1.json) and the [two sets of exit codes](records/0.4.0a1-execution.json) together. In the follow-up, R14 included a final check against the written brief required by the task. The script-only replay produced the expected log, then stopped because `out/answer.md` was absent. The other 13 completed.

For the additional execution we staged a second clean copy of all 14 packets. Each reviewer received only their own original `out/answer.md` as a read-only input alongside the unchanged verification script. We compared the briefs before and after execution. No submitted logs, command results or grading keys were copied into the output directories. All scripts completed and every parsed log matched its submission. The collector used this execution. Report the script-only failure alongside it. The automated check alone cannot distinguish these two environments.

CI checks the committed records on tags and manual runs. It cannot verify independent contexts, authenticate the facilitator or read the original briefs. It never calls a model or runs submitted code. Check the exact wheel locally before tagging. Revisit the scenarios with fresh withheld tasks before drawing wider conclusions.
