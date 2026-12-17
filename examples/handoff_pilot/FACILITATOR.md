# Facilitator guide · private

**Do not send this folder or the repository to participants.** Recruit with INVITE.txt only. Give a completed copy of INFORMATION.md before anyone decides. Fill in the organiser, contacts, access, platform, compensation and deletion date on a separate copy. The kit verifies its original templates. Keep the consent record, contact details and code lookup separate from study outputs. Never place human data in Git.

## Before the first visit

1. Read [PROTOCOL.md](PROTOCOL.md) and [setup.md](setup.md). Arrange two independent scoring readers. Rehearse on a disposable extraction. Freeze a clean copy of this kit and its SHA-256 separately. No study data is prefilled.
2. Enrol four pairs in order. One working scientist writes two handoffs and a different scientist reviews them later, without contact. Each does one hour. Toss a coin for roles. Give people only their slot, no answers or future materials. You can finish a pair before another volunteers. Keep the participants away from recruitment, keys and each other’s debrief.
3. Use START-HERE.html locally on the facilitator’s screen. Its schedule mirrors schedule.csv. Match **pair, role and period**. Author and reviewer orders can differ. The ticket connects one author packet with one reviewer packet. Use observations.csv for timing and observer checks. It is the only operational CSV you edit before masking. Never sort a single column.
4. Preload each round privately into a fresh environment. Unzip the chosen packet and copy the trusted pin files into that directory through a separately controlled channel. Only open access when timing starts. Participants see the assigned reference card alone during orientation. Hide earlier work, other cases, the master kit and personal notifications.

## Read aloud and run

| Minutes | Action |
|---|---|
| 0–4 | Confirm the information sheet, questions, consent and access needs. “We are testing how the workflow supports you. You can stop at any point. I’ll time the work and observe only this workspace. Work quietly if you prefer. Please use only the assigned environment, supplied reference and local help. Say ‘submitted’ when your saved answer is final.” |
| 4–7 | Open only the first reference sheet. Orient to the prepared editor and interpreter. Give no case-specific advice. |
| 7–27 | Reveal round one, start the 20-minute timer, observe and record. Stop on first saved submission or deadline. Freeze the files immediately. |
| 27–30 | Ask “How confident are you in the conclusion, from 1 to 5?” Record the reviewer rating or na. Remove access to the first workspace and change environments. No feedback. |
| 30–33 | Show only the other reference for three minutes. |
| 33–53 | Reveal round two and repeat. |
| 53–60 | Record confidence before any discussion. Ask the debrief questions. Confirm permission to retain the work. |

If someone finishes early, record the seconds and move on without granting extra time on the next task. The timer never writes files. Copy its elapsed seconds into the log before resetting. If unavailable, use a stopwatch. No pauses, hints, forced narration or coaching. You may repeat the task verbatim. Log content help even if inadvertent. Keep observed friction, editor, prior experience, technical interruptions and actual order in private coded notes. No recording or transcription.

## From one person to the next

**Author.** Use authors/TICKET.zip and custody/TICKET/plan.pin. Keep the author’s code and source data out of the handoff. At submission take their evidence.json, note.txt and separately supplied receipt.pin exactly as written. Place these in intake/TICKET/. Never create a missing file or correct the digest. Preserve an untouched private first copy. Check manually for personal details, raw rows, per-account material, instructions to execute code, or unexpected files. Accept only aggregate plain text and JSON. Do not execute anything supplied.

**Between visits.** In the extracted kit root, replace T123 below with the actual ticket. Use the prepared facilitator Python. Seal each author round once, even an empty attempt. This creates a fresh review ZIP and stores a well-formed submitted receipt in custody/TICKET/. A missing or malformed pin stays unavailable. The sealed record captures the input hashes and automated evidence check. An authenticated JSON result alone cannot pass the review.

```bash
.plain/bin/python desk.py seal T123
.plain/bin/python desk.py verify
```

If material is unsafe or over 64 KiB, use `seal T123 --withhold` **instead**. Do not put sensitive files into the kit. The reviewer still sees the trial with no handoff. Reject an unsafe upload, explain that no private data can be accepted and follow the agreed removal procedure. Keep the failure in the denominator. Preserve the kit and sealed records under facilitator control. A checksum stored alongside editable files alone does not establish independent custody.

**Reviewer.** Verify the kit just before delivery. Use only reviews/TICKET.zip and the files present under custody/TICKET/ via the independent channel. Never distribute private/, sealed/, intake/ or authors/. Explain only “Here is everything that survived.” Observe checks and the fresh calculation before submission. Freeze the first answer. Place a scoring copy at answers/TICKET/answer.txt. Remove only identifying details, method or ticket names from this copy. Preserve the reasoning and any mistakes. Record any redactions privately. Never transfer either scientist’s notebook or program.

## Observation codes

Every ticket has one row. Preserve all headers and codes. Times are integer seconds rounded up. Enter 0 or 1 for binary fields.

| Column | Entry |
|---|---|
| author_end, review_end | submitted, timeout, stopped, missed or withdrawn. Stopped means an attempted task where retention is permitted. Missed means no attempt occurred. When the author never started, mark both missed. |
| author_s, review_s | 1–1200, exactly 1200 at timeout. Record actual time even if the answer is wrong. |
| author_help, review_help | 1 for a content hint, external assistance or guidance on the solution. A repeated instruction or editor setup alone is 0. |
| checks_seen | 1 only when the reviewer demonstrably checked the independently held plan and receipt, verified the assignment roster, uniqueness, complete finite outcomes, and compared sequence and amounts separately on all eligible files. Quoting a report is insufficient. |
| refit_seen | 1 only when the reviewer visibly recomputed the planned all-assigned contrast and interval on a compatible replacement and compared against the historical evidence. |
| confidence | Reviewer’s answer from 1 (very unsure) to 5 (very confident), or na if declined. |
| deviation | 1 for a wrong tool, reused files, wrong order, extra time, technical obstruction, advance access or other material departure in either role. Document privately. |

Enter no timing or assistance for a missed role. If the review did not start, leave checks_seen through deviation blank. On withdrawal stop sharing, recover copies and remove both linked tasks and responses. Mark both roles withdrawn on both rows and leave other fields blank except ticket. If masking or analysis already happened, discard the affected scoring packets and outputs and regenerate from retained permitted records in a fresh copy. Do not use any withdrawal material.

## Grade only after all visits

1. Run `.plain/bin/python desk.py blind` once. The command checks the observation log, first handoffs and review packets, and freezes scoring inputs. Check the resulting marking/ folder privately for accidental identifying information before distribution. Never open the sealed checks or route list for the readers.
2. Give each reader a separate copy of the masked text files, KEY.md, RUBRIC.md and only their own blank reader1.csv or reader2.csv. No schedule, logs, participant scripts, timing or author files. Use the same key and answers. Return grades separately. Keep the originals and put both completed files in marking/.
3. Run `.plain/bin/python desk.py score`. If a disagreement is reported, reconcile the disputed cells against the masked answers as described in RUBRIC.md. Fill only those cells in marking/resolve.csv and rerun. Missing grades stop scoring. Keep the first RESULTS.md private with all original judgments.
4. Compare verification failures with explanation failures and total workload. Inspect every unsafe claim. Report the paired counts, denominator, timing limitations, deviations and case/order patterns together. Do not publish quotes or individual records. Remove private working copies, consent links and backups by the agreed date.

## Debrief

Ask “What did you actually verify? What had to be taken on trust? What would you need before using the result? What was hardest to explain? Which step took most time? Where would you override a result, and how would you preserve your reason?” Record specific obstacles separately from scores. Reveal case answers only after all testing is over.
