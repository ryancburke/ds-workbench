# Release persona check

Run the matched exercises on the final installed wheel **before every version tag**, including previews. Retain the tested wheel. An extra build can have different archive bytes. On tag pushes and manual workflow runs, GitHub checks the recorded evidence against the checkout. This job can fail a tagged build after a push. It cannot stop someone creating a Git tag. The local preflight is the check before tagging.

The repository tools create packets and score evidence offline. The facilitator runs the live model sessions separately. CI never needs provider keys, model calls or execution of participant code. The public exercises are regression cases. Periodically rotate the problems and add withheld cases. Changing a seed reshuffles data while retaining the same scenario families.

## 1. Prepare

Use a fresh virtual environment containing the candidate wheel, pandas, NumPy and SciPy. Keep it separate from the source checkout. Record the full path to its bin directory as `CANDIDATE_BIN` and the tested wheel path as `WHEEL`. In the project checkout, set a new study directory, the candidate tag and a fresh integer seed. For example, these commands describe v0.3.0a1.

```bash
study=dist/paired-alpha
tag=v0.3.0a1
.venv/bin/python -m benchmarks.release_personas.prepare "$study" --seed 402143
```

Preserve facilitator/manifest.json, the [queue key](queue-key.json) and the [delivery key](prepare.py) before sessions. The queue key was computed separately using SciPy Welch tests and intervals, Wilson limits from binomtest combined with Newcombe method 10, and a two-sided Fisher test. The scope and withholding decisions follow the shared policy in QUEUE.md. Verify any new numerical key independently of Workbench.

## 2. Run the eight sessions

Assign X and Y to two different model versions. Record their full names. Use fresh contexts, the same effort setting within each model, and identical instructions for each matching task. Each session gets only its own folder, with no earlier output, other packets, product source, key, network, credentials or hints. Never place production data in a packet.

| Task | Role | Tools |
|---|---|---|
| queue-python | Product scientist reviewing six launch requests | Python standard library, pandas, NumPy and SciPy |
| queue-workbench | Same responsibility | Same Python tools and registered ds-review with receipts |
| refresh-python | On-call scientist responsible for a closed reporting window | Python standard library, pandas, NumPy and SciPy |
| refresh-workbench | Same responsibility | Same Python tools and ds-review comparison |

Ask each participant to complete TASK.md, follow TOOL.md if supplied, run its script, save the brief and artifacts in out, and report any difficulties. Record the first submission. Preserve failures and use new directories for follow-ups. Check for unsupported advice and estimates, unit or direction errors, missing evidence and privacy issues. Confirm that each participant used the assigned tools. Review the submitted code before executing anything.

## 3. Verify in fresh directories

```bash
.venv/bin/python -m benchmarks.release_personas.stage "$study"
```

Staging copies the frozen script into the delivered packet and, for the feed job, nine additional deliveries. It executes nothing. Use an isolated disposable environment with no secrets or network. After inspection, run the following for each staged directory using the clean environment. Capture the exit code even on failure. Never execute arbitrary submissions in CI.

```bash
for folder in "$study"/facilitator/reruns/*/*; do
  (
    cd "$folder" || exit 1
    code=0
    env -i HOME="$PWD" PATH="$CANDIDATE_BIN:/usr/bin:/bin" \
      "$CANDIDATE_BIN/python" -I out/review.py || code=$?
    printf '{"returncode":%s}\n' "$code" > out/run-record.json
  )
done
```

Check each brief and rerun before making the facilitator attestation below. Keep all original submissions privately. The collector checks that the installed CLI reproduces the reports and classifies the feeds independently. It writes one aggregate record and refuses to replace an existing record. Keep a failed record and save a new attempt separately with `--output` before selecting evidence for release.

```bash
.venv/bin/python -m benchmarks.release_personas.collect "$study" \
  --wheel "$WHEEL" --cli "$CANDIDATE_BIN/ds-review" \
  --x "GPT-6.3 Astra" --y "GPT-6.2 Astra" --briefs-reviewed
.venv/bin/python -m benchmarks.release_personas.gate --tag "$tag" --wheel "$WHEEL"
```

The check requires eight complete sessions, both distinct model labels, matching input and package fingerprints, successful reruns, correct Workbench classifications, all applicable report replays, and correct direct comparison results. It checks effect and interval endpoints to absolute or relative tolerance 1e-8, and p-values to relative tolerance 1e-8. A blocked case must omit estimates. Baseline discrepancies remain visible. A tie is acceptable. Investigate any unsupported recommendation or failed verification before tagging.

At original review time independently retain each Workbench author's issued receipt digests. Check that the collector verified each receipt against its original export and clean rerun. Commit this first record before preparing any revised portfolio exports. Keep this aggregate record and the original submission directories for the [cross-scientist handoff check](../handoffs/README.md). The author check above is the first stage. Run the combined check with the same wheel before tagging and commit both records. A hash binds the record to the submitted bytes. It cannot certify who ran a session or verify the facilitator's judgment. The [practitioner study](../../examples/usability/FACILITATOR.md) and [external scientific review](../validation_v03/REVIEWER.md) remain separate.
