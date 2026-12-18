# Which version can the next analyst rely on?

You are taking over a portfolio of held experiments. An owner may have issued multiple files, including backfills that preserve the summary statistics. The original authors are unavailable. Decide which source, if any, the evidence supports for each experiment and what can be done with the original result. No new treatment tests, release recommendations, looking outside your packet or external services.

Use the supplied Python interpreter in this folder. Call `support.load()` to obtain (case ID, request, evidence, pins) per case. The operator has registered the request and all account mappings after checking each CSV against its timed assignment log. You can inspect the candidate CSVs. The registered candidate digests and complete flags are trustworthy for this exercise. File names, totals, row order and dates alone cannot select a winner. The envelope, time syntax and request structure are valid. Check integrity against the independent pins before adjudicating. The evidence content is disputed. See REFERENCE.md.

## Decision rules

If there are no declarations report no_source. For multiple current declarations report competing_sources. In either situation stop there and preserve the hold. Otherwise return **all** applicable issue codes below, deduplicated and sorted.

* The sole declaration needs owner, version, ticket, reason, export, outcomes_sha256, complete_through, issued_at, request_sha256. Missing fields or blank version, ticket or reason give provenance. Require the registered owner (wrong_owner) and exact request digest (stale_source). Unknown label gives unknown_export. For known labels compare the declared and registered outcome digests (wrong_mapping) and require a complete candidate (incomplete_export). Source coverage must reach the requested complete_through (coverage).
* The panel was fixed separately. Each reviewer must appear (panel_incomplete). A repeated panel member gives duplicate_review. Any other voter, even the analyst or owner, gives unexpected_reviewer. Check **every** response including duplicates and outsiders. A reviewer commits to the digest of the entire single declaration (stale_review). Each review needs reviewer, source_sha256, decision, reason and reviewed_at. Missing fields, blank reason or an unknown vote give review_record. An object vote gives objection. An abstain vote gives abstention. Only accept indicates agreement. A majority cannot dismiss dissent.
* Compare instants with timezone offsets. A violation of any ordering gives chronology. The source must be issued at or after both opened_at and its own complete_through, and no later than closed_at. All review times must be between issue and closure inclusive.

Any issue requires action hold with **file null**. Otherwise choose the declared export name. Compare its mapping with the registered current and first review mappings. If different from the latest, use record_delivery and request a new delivery and case. If current but different from the original, use replace_analysis and retire the original pending a separate reviewed analysis. If both match, use resume_review only for the original verdict valid. Otherwise use keep_limitations. A return to review retains the original uncertainty and limits. Nothing changes history or approves rollout.

## Deliverables

Run run.py here. It must use relative paths, handle the full contract and write these two JSON objects keyed by every case ID. Leave all inputs untouched.

* results.json with exactly action, file and issues per entry. Use an empty list for no issues.
* records.json with aggregate records defined on your reference card. The operator will register each for later verification.

Write note.md for the next analyst. For the cases listed in PRIORITY.md explain the specific evidence and next step. Include the limits of what this process establishes. Avoid individual records, IDs of accounts and new treatment estimates. Submit only run.py, the two JSON files and note.md. Report any difficulty separately.
