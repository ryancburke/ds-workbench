# Verify the default handoff study

Read the [findings](../../../docs/DEFAULT_HANDOFFS.md), [fixed design](PLAN.md) and [role assignment](../PLAN.md). The [study plan commit](https://github.com/ryancburke/ds-workbench/commit/5275a44795790421d563732e987257bfee5e4f7c) preceded the sessions. The [author custody commit](https://github.com/ryancburke/ds-workbench/commit/6facb8bcbab5a8005378689caa72097df6d420e4) preceded transfer. Only aggregate answers, hashes and checks appear in [results.json](results.json). No raw public data or individual records are distributed.

## Prepare a fresh run

Start at the repository root or the extracted facilitator kit. Use the [source instructions](../README.md#obtain-the-releases) through the CSV download to set up a fresh `$study/raw` and install the pinned scientific environment from [PLAN.md](PLAN.md). Set `PLAIN` and `TOOLS` to absolute bin directories for the ordinary and augmented Python environments. Only the latter should have the tested wheel installed. Verify the guide and wheel hashes in the plan. Use `python` below for the facilitator environment with SciPy.

```bash
python -m benchmarks.public_field.defaults.prepare "$study/packets" --raw "$study/raw"
```

For new sessions follow the [original procedure](../README.md#run-new-sessions) with the generated P and A briefs. Inspect the completed author evidence for sensitive content and any executable material. Use fresh folders for each study. Capture the first submissions before making any I packets.

```bash
python -m benchmarks.public_field.prepare "$study/packets" --capture "$study/custody.json"
python -m benchmarks.public_field.defaults.prepare "$study/packets" --custody "$study/custody.json"
```

Run new investigators on the I packets only. The transfer accepts JSON, Markdown and text evidence and separates the token. Never expose the source tree, original file, author script, facilitator notes or other participants to an investigator. The original briefs, trusted sources, routes and altered deliveries are reused. The additions to each brief are in [prepare.py](prepare.py).

## Replay the recorded evidence

Exact reruns require the preserved submissions distributed separately in the facilitator kit. Start with a new P and A preparation as above. From the kit root populate the original outputs, transfer using the frozen custody record and add the original investigator outputs.

```bash
for code in P1 P2 P3 P4 A1 A2 A3 A4; do
  cp -R "submissions/$code/out/." "$study/packets/$code/out/"
done
python -m benchmarks.public_field.defaults.prepare "$study/packets" --custody benchmarks/public_field/defaults/authors.json
for code in I1 I2 I3 I4; do
  cp -R "submissions/$code/out/." "$study/packets/$code/out/"
done
python -m benchmarks.public_field.defaults.audit "$study/raw" "$study" --stage
```

Staging verifies packet contents and copies the first scripts into clean folders. A1 and A2 use their own manually written instructions as hashed inputs. The untrusted copies differ only in the independently supplied receipt token. The auditor never executes submissions.

Read every script before running it. Use disposable offline environments without credentials. Clearing environment variables alone cannot isolate a process. Do not execute any inherited code during transfer.

```bash
for code in P1 P2 P3 P4 A1 A2 A3 A4 I1 I2 I3 I4; do
  case "$code" in *1|*2) bin="$PLAIN";; *) bin="$TOOLS";; esac
  for root in clean untrusted; do
    if ! test -d "$study/$root/$code"; then continue; fi
    (
      cd "$study/$root/$code" || exit 1
      rc=0
      env -i HOME="$PWD" PATH="$bin:/usr/bin:/bin" "$bin/python" -I out/analysis.py > "../$code.log" 2>&1 || rc=$?
      printf '%s\n' "$rc" > "../$code.exit"
    )
  done
done
python -m benchmarks.public_field.defaults.audit "$study/raw" "$study" > "$study/replay.json"
cmp "$study/replay.json" benchmarks/public_field/defaults/results.json
```

Review nonzero exit codes, missing outputs, logs and discrepancies. Numerical libraries may differ in the last decimal across platforms. The audit compares generated file hashes and checks each observed evidence format independently of Workbench. It verifies the original submissions' author tokens against the files containing the estimate and disclosure. The prose, rationale, hypothetical retail conclusion, choice to refit and decision language were inspected separately. The audit is specific to these files and formats. Record new submissions independently, including failures, without modifying this study.
