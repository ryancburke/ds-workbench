# Human handoff pilot

**No human results yet.** The [previous simulated handoffs](../../docs/DEFAULT_HANDOFFS.md) tied on accuracy. This pilot asks whether real scientists can check a colleague’s work and explain the result faster and more reliably using Python with Workbench. A successful review requires independent evidence checks, fresh calculation, correct explanation and a safe recommendation.

Recruit eight practitioners for four pairs. Each person has one 60-minute visit and tries both workflows. The author goes first. Another scientist gets that author’s actual work without the original export or script. Two independent readers grade written answers with method and timing concealed. The facilitator observes the checks. The [analysis plan](PROTOCOL.md) defines timing, missingness, safety failures, order balance and how to interpret the small sample. This is separate from the [individual usability exercise](../usability/FACILITATOR.md) and the tag checks.

## Run the kit

* Start with the facilitator ZIP, extracted outside this checkout. Open START-HERE.html locally. Set up both interpreters following [setup.md](setup.md). Rehearse on a copy.
* Use the [recruitment note](INVITE.txt), give each volunteer a completed copy of the [information sheet](INFORMATION.md) and follow the [facilitator script](FACILITATOR.md). Give participants only the materials for their assigned round.
* The facilitator seals inspected evidence after each author round. Review packets contain no original export, author code, custody token or answer key. Treat all submissions as data. The facilitator supplies trusted pins separately.
* After the last review, mask responses, apply the [rubric](RUBRIC.md) independently, resolve disagreements and run the paired scorer. The report retains individual timings and unsafe answers under codes. Keep all operational files, human records and grades private and out of Git.

## Build or rehearse from source

Use the tested 0.3.0a2.dev0 wheel supplied separately to the facilitator. Its SHA-256 is `735fcd86032bfbbd7587e511dc665431280495a1528bae5a5f3dd72f8b209033`. Run from the repository root with the development dependencies installed. Choose a new destination. The command produces a directory and an adjacent ZIP.

```bash
.venv/bin/python -m examples.handoff_pilot.build dist/ds-workbench-human-handoff-pilot dist/ds_workbench-0.3.0a2.dev0-py3-none-any.whl
.venv/bin/python -m pytest tests/test_human_handoff.py
```

For a local rehearsal without that archive, build the wheel from this development revision. Wheel metadata can change its byte digest. A local build is allowed only in practice mode and is labelled separately. The automated tests run both reference sheets, all trial routes, masking, evidence failures and paired scoring. They execute no participant submissions.

```bash
.venv/bin/python -m pip wheel . --no-deps -w dist/practice-wheel
.venv/bin/python -m examples.handoff_pilot.build dist/rehearsal dist/practice-wheel/ds_workbench-0.3.0a2.dev0-py3-none-any.whl --practice
```

Keep the original kit checksum under separate control before sessions begin. Each trial’s keyed answers and stimulus hashes live only in its private master kit. The pilot cannot substitute for an independent statistical review or a powered study.
