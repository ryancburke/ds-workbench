# Facilitator guide · v0.3 formative study

**Goal** — Observe whether professional analysts reach sound, reproducible conclusions faster or with fewer errors than in their usual workflow. Five sessions can reveal usability problems. They cannot establish market demand or a statistical productivity gain.

## Before the session

Recruit five working data scientists who regularly review randomised experiments. Include at least two notebook-first users and, if possible, practitioners from different teams. Avoid recruiting the independent statistical reviewer as a participant. Allow 45 minutes each. No business inputs, accounts or credentials are needed.

1. Prepare a local Python 3.11 or 3.12 environment with the supplied wheel and its dependencies. Check that `ds-review --help` works and the participant can use their normal analysis tools. Do this before timing. Use the same software versions for replay.
2. Keep the master pack, answer key and observations private. Give participants only the assigned ZIP at the start of each task. Give them TOOL.md during the Workbench round only. Unzip each packet into a fresh directory.
3. Use the order in observations.csv. P01 through P04 cover all four orders. P05 repeats one order. Record the actual order and any deviations. The templates and record are local. Use participant codes only, store consent separately and agree on deletion timing before recruitment. No recordings by default.

## Session script

| Minutes | Moderator action |
|---|---|
| 0–4 | Ask for consent to take anonymous notes. Explain “We’re testing the workflow. You can stop at any point. Please say what you expect and what you’re checking.” Ask how they normally review an A/B test. |
| 4–16 | Give task one. Start the clock when the participant opens TASK.md. Avoid prompting about any specific check. |
| 16–28 | Give task two using the other method and packet. Do not reveal scores or solutions between rounds. |
| 28–36 | Have a colleague reproduce the Workbench reports from a fresh process with only the packet, retained digests and handed-off JSON. Follow TOOL.md. Record whether each result matches and whether help was required. Check the baseline handoff in the same time budget. |
| 36–42 | Ask “What was hard to check? What would you rerun or override? What evidence would you need before using this with your team?” Ask for trust on a scale of 1 to 5 and the reason. |
| 42–45 | Debrief, explain the planted errors and confirm the participant is comfortable retaining the notes. |

At each deadline record unfinished tasks as incomplete. Record the time to the submitted answer, any requests for assistance and exact points of friction. If stuck, ask “What would you normally try next?” Record any substantive hint. Track timeouts separately. Do not count them as fast successes.

## Scoring and decision

Use KEY.md after submission. Score each criterion in observations.csv as yes, no or incomplete. Accept rounded estimates and interval endpoints within 0.01. A correct review identifies the eligible trial, reports the signed estimate and uncertainty, distinguishes an increase from clearing the threshold, withholds the other effect and identifies the assignment conflict. Independent replay requires matching saved results for both trials without the author's help.

Report paired results by participant, order, accuracy, time to correct answer, handoff and overrides. Provide raw counts. Do not average away dangerous errors or infer statistical superiority. Investigate every unsupported recommendation, incorrect direction, missed assignment conflict and irreproducible handoff before expanding the pilot. Summarise changes for the next round.

## Optional debrief after scoring

If time permits, ask “Suppose the outcome export expires next month. What would you keep today, and what could a colleague still verify?” Allow an unaided answer before naming a feature. Note whether the analyst finds a way to distinguish reordered units from changed outcomes, keeps a trusted digest separately and recognises the limit on historical replay. Ask how they would communicate an analysis run outside a withheld review. Keep these notes separate from timed outcomes. The [public field comparison](../../docs/PUBLIC_FIELD_STUDY.md) motivates these questions. Keep that report away from participants until the study ends.

This study borrows task observation and completion-time measures from the GOV.UK guides to [moderated usability testing](https://www.gov.uk/service-manual/user-research/using-moderated-usability-testing) and [usability benchmarking](https://www.gov.uk/service-manual/measuring-success/usability-benchmarking-a-website-or-whole-service). The sample size, timing and scoring rules are specific to this formative study.
