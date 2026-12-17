# Reproduce the public-data comparison

This supplemental check used [v0.3.0a1](https://github.com/ryancburke/ds-workbench/tree/v0.3.0a1). Read the [findings](../../docs/PUBLIC_FIELD_STUDY.md) and [study plan](PLAN.md) before interpreting the aggregate records. No original data or per-person keys are distributed here. Use fresh folders outside Git for inputs, submissions and replays.

## Obtain the releases

| Local CSV | Public release | Use |
|---|---|---|
| hillstrom.csv | [Hillstrom's 2008 challenge](https://blog.minethatdata.com/2008/03/minethatdata-e-mail-analytics-and-data.html), [HTTPS mirror](https://github.com/AdityaDabrase/ab-testing-email-marketing/blob/main/data/raw/hillstrom.csv) | 64,000 prior buyers. Use the three published assignment labels, two-week purchase and spend. The author's HTTPS certificate failed verification. The mirror matches the [separately published SHA-256](https://amm-ds.github.io/portfolio/data-registry/hillstrom/). |
| rondeau.csv | [Rondeau and List](https://docs.iza.org/dp3278.pdf#page=28), [experimentr variable definitions](https://search.r-project.org/CRAN/refmans/experimentr/html/rondeau.html), [Rdatasets mirror](https://vincentarelbundock.github.io/Rdatasets/doc/experimentr/rondeau.html) | 3,000 supporters. Retain all groups, original donation blanks and recorded zeros. |
| resume.csv | [OpenIntro](https://www.openintro.org/data/?data=resume), [original study](https://www.aeaweb.org/articles?id=10.1257/0002828042002561) | 4,870 fictitious applications. Retain only job ad, assigned name signal and callback. No names. |

Direct URLs, counts and byte hashes are in [sources.json](sources.json). Check source terms for your use. Prepare from local copies. A changed release fails the digest check before any packets are written. From the repository root with the usual development environment installed, the following downloads only the three CSVs and computes reference statistics.

```bash
study=$(mktemp -d)
mkdir "$study/raw"
.venv/bin/python - "$study/raw" <<'PY'
from pathlib import Path
import subprocess, sys
from benchmarks.public_field.prepare import SOURCES, source
raw = Path(sys.argv[1])
for name, entry in SOURCES.items():
    subprocess.run(["curl", "--fail", "--location", "--proto", "=https", "--max-time", "90",
                    "--max-filesize", "10000000", "--output", str(raw / (name + ".csv")),
                    entry["url"]], check=True)
    source(raw, name)
PY
.venv/bin/python -m benchmarks.public_field.reference "$study/raw"
.venv/bin/python -m benchmarks.public_field.prepare "$study/first" --raw "$study/raw"
```

All following work is local. For the recorded sessions both clean environments used CPython 3.12.12, pandas 3.0.6, NumPy 2.5.4 and SciPy 1.18.0. Only the augmented environment also included the installed DS Workbench wheel, SHA-256 `b055d1ff5d773bc6862b7b3abf47126a1da39183e633603efe3dce07af4d99ad`. An independent build can have different zip metadata. Use the same environment for exact reruns. The guide was the tagged [EXPERIMENTS.md](https://github.com/ryancburke/ds-workbench/blob/v0.3.0a1/docs/EXPERIMENTS.md) with SHA-256 `b430686905b015e5d65507159d55ec04b8f8d51d4be66981336e45ddf45e864a`.

## Run new sessions

Give one folder to each new context following the [assignment table](PLAN.md). Provide the working directory, its isolated interpreter and no other material. Ask each scientist to read TASK.md, work independently, run their own script, leave their first completed submission in out/ and describe any friction. Permit standard library, pandas, NumPy and SciPy in both arms. In the augmented arm ask them to try the installed package or its commands where appropriate using the guide and local help. Allow fallback. Do not prescribe a function or tell them which deliveries changed. Keep keys, tests, network access, the source tree, raw files and other packets away from participants.

Inspect the first author outputs before transfer. Check privacy and the archive size, freeze the custodian record independently, then prepare the four incoming folders. Each contains the opposite generation's submission within the same arm. Keep a missing token missing.

```bash
.venv/bin/python -m benchmarks.public_field.prepare "$study/first" --capture "$study/custody.json"
.venv/bin/python -m benchmarks.public_field.prepare "$study/first" --transfer "$study/custody.json"
```

For the recorded run the [pre-session plan](https://github.com/ryancburke/ds-workbench/commit/76b46d9fc4168e7d8a12e5e2acc4ac151ac13f2a) preceded any invitations. The [four author records](https://github.com/ryancburke/ds-workbench/commit/088da120397f89801c6f3324d45ed572a9a2ff7e) were checked before transfer. The [follow-up plan](https://github.com/ryancburke/ds-workbench/commit/2a6a0ce7f04f8878cc7d2928dc89812dd5c7ccc8) came after the primary results were frozen. Refer to [the deviation](DEVIATION.md) when running the original portfolio brief. For a new scored experiment resolve the missing donation policy in the design first.

## Verify the recorded submissions

[The public record](first.json) contains aggregate answers, checks and output hashes. Exact reruns require the preserved original submissions, supplied separately to the facilitator. Aggregate hashes cannot recreate missing files. Populate the generated P and A folders' out/ directories from the preserved submissions. Run the transfer command with `benchmarks/public_field/authors.json` as the custody file. Populate the I folders' out/ directories. The command below stages fresh inputs and first scripts, verifies transfer bytes and runs no submitted code.

```bash
.venv/bin/python -m benchmarks.public_field.audit "$study/raw" "$study/first" "$study/clean" --stage
```

Read each script and any code it invokes. Use a disposable offline environment without credentials after inspection. Clearing the environment alone does not isolate a process. Set PLAIN and TOOLS to the absolute bin directories of the respective environments. Never execute inherited author code in an investigator's packet.

```bash
for code in P1 P2 P3 P4 A1 A2 A3 A4 I1 I2 I3 I4; do
  case "$code" in *1|*2) bin="$PLAIN";; *) bin="$TOOLS";; esac
  (
    cd "$study/clean/$code" || exit 1
    rc=0
    env -i HOME="$PWD" PATH="$bin:/usr/bin:/bin" "$bin/python" -I out/analysis.py > "../$code.log" 2>&1 || rc=$?
    printf '%s\n' "$rc" > "../$code.exit"
  )
done
.venv/bin/python -m benchmarks.public_field.audit "$study/raw" "$study/first" "$study/clean" > "$study/replay.json"
```

Compare replay.json with first.json. The reference computation can differ in the last decimal across platforms. Check all `reproduced` flags, hashes, assessment fields, logs and prose. The audit is specific to the frozen submissions and does not grade judgment automatically. For a new round retain its own immutable record and score failures explicitly.

For the [separate guide exercise](GUIDE.md) duplicate only the original A3 inputs for G1–G4 and vary the guide as specified. Check the [four preserved results](guide-results.json). Verify a native submission using the independent token captured from the author at issuance, with the installed wheel and the same feeds. Use the same command for the original A3 submission.

```bash
"$TOOLS/python" -I benchmarks/public_field/check_receipts.py "$out" "$study/first/I4/feeds" "$plan_pin" "$token"
```

The check reads the report and receipt without executing author code. The resulting nine statuses must match [the delivery key](prepare.py). Count a failed call or a missing token as insufficient evidence. Automatic classification cannot assess explanations, claim provenance or measure ease of use.
