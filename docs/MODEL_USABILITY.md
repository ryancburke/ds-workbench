# Model persona pilot · experiment review

**17 December 2026 · formative evaluation.** GPT-6.3 Astra and GPT-6.2 Astra each performed six assignments in fresh contexts on the installed v0.3.0.dev2 package. We ran three of those assignments again per model on v0.3.0.dev3 after revising the product and instructions. The open question for people is whether these checks make their own work easier, faster and more reliable.

## What happened

| Assignment | GPT-6.3 Astra | GPT-6.2 Astra |
|---|---|---|
| 01 · Growth analyst, ordinary Python, set A | Correct decisions. Inferred the log digest encoding. | Correct decisions. Flagged a raw-file digest mismatch. |
| 02 · Product scientist, notebook API, set A | Correct decisions. Used a cross-tab to inspect disputed assignments. | Correct decisions. Verified the disagreement with a join. |
| 03 · Batch owner, CLI, set B | Correct decisions. Flagged advice to restore a verified log. | Correct decisions. Handled exit 1 during replay. |
| 04 · Growth analyst, ordinary Python, set B | Correct decisions. Inferred the log digest encoding. | Correct decisions. Flagged a raw-file digest mismatch. |
| 05 · Launch reviewer, built-in help only | Classified all three handoffs. Regenerated the changed case separately and required fresh sign-off. | Classified all three handoffs. Requested reconciliation before a fresh review. |
| 06 · Quality reviewer, handoff card | Classified all three handoffs. Checked the changed control mean manually. | Classified all three handoffs. Flagged missing detail in the mismatch message. |

**Review decisions.** All eight two-case submissions reported a positive change of about +1.25, a 95% interval of about +0.47 to +2.03 and an unresolved 1.25 minimum. Each withheld the other estimate after detecting eight conflicting labels despite balanced group counts. Ordinary Python achieved the same decision accuracy as Workbench. The original task is too easy for these models to discriminate on accuracy.

**Handoffs.** All four sessions distinguished an exact replay of a withheld sparse result (H83), a failed replay after a one-cent change to one outcome (C42), and a reproducible positive result whose interval crossed the minimum (T67). One session recomputed C42 with the new export. The saved report remained invalid for that export. A fresh calculation does not explain or authorise an upstream change.

**Verification.** We checked the submitted briefs against the facilitator key, regenerated the four baseline aggregate files with the submitted scripts in fresh directories, regenerated the eight Workbench reports and verified their individual replays, and checked all twelve handoff statuses in fresh processes. Inputs were hash-checked. This verifies consistency with the exercise and the stored evidence. No model rated another model.

## Reproduced issues and follow-up

| Observation on dev2 | Change in dev3 | Verification |
|---|---|---|
| A blocked export told analysts to restore the log even though its digest matched. | Preserve the verified log. Show mismatch counts and direct investigation to the export. Retrieve the original log only if its fingerprint differs. | Tested both branches. The notebook repeats identified the export conflict. |
| Printing a review from a Python script exposed a list of field names. | Display the contrast, estimate, interval, practical threshold or withholding reason in plain text. | Both fresh notebook sessions used the text representation. JSON and rich HTML remain available. |
| A generic mismatch forced the reviewer to compare JSON or rerun an analysis just to diagnose it. | List relevant changed fields on exit 3. The diagnostic only prints fixed field labels. | Both first-use reviewers identified the changed control mean on retry. |
| An exact replay returned 1 for a withheld effect. The help omitted the distinction. | Explain exit codes in help and print the matched review summary, keeping the fingerprint on stdout. | Both first-use reviewers distinguished the withheld result from the mismatch. Numerical detail remains in the report. |
| Both raw CSV hashes differed from the canonical assignment digests. | Document the exact sorted-pair encoding in the task and experiment guide. | Both ordinary Python repeats verified the digest from the supplied recipe. |

The six follow-ups reused the same synthetic CSVs, with fresh contexts and version-matched reports. They covered assignments 01, 02 and 05. The other routes have automated regression checks. Eight preliminary dry runs helped identify issues and are excluded from the paired totals.

## Limits

The roles differ by work, interface and evidence needs. There are no fabricated biographies or survey scores. Each session was instructed to use its own packet only. Sessions shared a machine and had separate working directories, without a security boundary between them. The notebook API ran from scripts. No human interaction, live notebook rendering, reading time, user trust, adoption or willingness to pay was measured. One run per model per assignment cannot establish model rankings. Repeated tasks and related models also make the observations dependent.

Published work on [synthetic heuristic evaluation](https://arxiv.org/abs/2507.02306) and [simulated users in agent evaluations](https://arxiv.org/abs/2601.17087) illustrates why issue discovery and claims about human behaviour need separate evidence. Neither study evaluates this product. Keep the [five-practitioner study](../examples/usability/FACILITATOR.md) and [independent statistical review](../benchmarks/validation_v03/REVIEWER.md) open.

## Repeat the exercise

This original pilot remains available for targeted diagnosis. Use the [matched release protocol](../benchmarks/release_personas/README.md) before every tag. See [the harder comparison](RELEASE_PERSONAS.md) for the first results.

```bash
.venv/bin/python -m examples.usability.personas dist/next-model-pilot
```

This command generates local, synthetic task folders and a private manifest. It never contacts a model service. Generate the packets with the same package and numerical dependencies used for replay. Old reports require the exact software versions that created them.

1. Keep the facilitator folder separate. Use the role and route in `facilitator/routes.csv` for each pair. Give the first model only X01, the second only Y01 and so on. Use fresh contexts without prior answers, product source, external access or feedback.
2. Ask the participant to complete TASK.md through the assigned interface, save a brief in `out/answer.md` and leave reproducible artifacts in `out/`. Request concrete obstacles and workarounds. Never instruct it to make mistakes or imagine satisfaction or timing.
3. Check each input hash against the private manifest. Review any generated code before rerunning it in an isolated environment. Compare decisions, interval endpoints within 0.01, minimum-effect conclusions and the reason for withholding. Require every available JSON report to replay exactly with the expected status. A withheld result can replay successfully.
4. For the handoff cases require H83 to match with exit 1, C42 to differ with exit 3, and T67 to match with exit 0. Require appropriate recommendations. Keep unsupported decisions, missing artifacts and attempts to repair inputs visible. Preserve the original output before any follow-up.
5. Rotate cases and add unfamiliar tasks before using this as an ongoing regression suite. The included fixtures and expected answers are public development examples.
