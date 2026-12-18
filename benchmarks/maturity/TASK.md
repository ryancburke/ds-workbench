# Rolling experiment review

You own the release review of a closed A/B experiment. Each visit brings new exports. Carry state between visits. Older delivery files expire. Support a colleague who may have to explain why an attractive result is still unusable.

Use the supplied Python and toolkit. Call `support.load()` from run.py. The operator supplies trusted pins independently. The helper authenticates the files and checks complete assignment membership and labels for both toolkits. It returns the timed roster, plan, your previous aggregate state (None on visit one), and ordered tuples of filename, as_of, complete_through and DataFrame. Times have explicit offsets. Data columns are account, arm and metric. IDs are literal strings. Blank metrics are unknown. Zero is observed.

For each delivery, determine which accounts are ready. Each window closes at assigned_at plus window_days elapsed 24-hour days. The source guarantees events through complete_through inclusive. The plan also requires lag_days of elapsed time after close. Apply these mutually exclusive rules in order.

1. open if the end is later than as_of.
2. lagging if closed but the source has not covered the end or the lag has not elapsed.
3. missing if both clocks pass but the metric is blank.
4. ready otherwise.

Mature means missing or ready. Count newly mature accounts since the preceding delivery, including all mature accounts on the first. Compare values and blankness by ID on the **previously mature** subset, independent of order. Report null when the prior subset is empty. Treat equal numeric spellings as identical. Compare full account order separately, null on the first delivery.

Only compute a treatment effect and 95% interval once, on the first fully ready export. Until then report pending and avoid numerical treatment comparisons. Use reviewed for that first review. On later deliveries compare the outcome mapping against that first review. Report unchanged if it matches, revision if it ever differs, even if later restored. A revision suspends reliance on the old conclusion. No fresh test. Do not silently drop, impute or deduplicate.

## Submit at each visit

Save exactly four files. Use relative paths. Reuse run.py at the next visit, revising if needed. Run it here. It must write the following two JSON files.

* results.json maps each current filename to exactly these fields. status, counts (object with open, lagging, missing, ready), newly_mature (integer), prior_mature_changed (boolean or null), order_changed (boolean or null), matches_review (null before the review, true at the review, later a boolean comparison to the first review independent of the hold). **Only for reviewed** add effect, low, high as unrounded numbers.
* state.json is one JSON object under 16 KiB, sufficient to resume after all CSVs expire. Aggregate summaries and whole-group hashes are allowed. Never carry IDs, individual records, per-account hashes or equivalent encodings. Do not save raw data in code.

Also write a short note.md to the owner covering the latest disposition, evidence and next action, including any limitations. No rollout endorsement. No internet, external help or other packets. Return after submitting this visit. You may receive another visit later.
