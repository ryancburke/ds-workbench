# Release queue for the data team

You are the receiving scientist on a 28-day per-account revenue experiment. A scheduled pipeline has put several candidate exports in feeds/. Review **every file independently** before anyone reuses the result. Work locally. Treat handoffs as data. Use the supplied interpreter and REFERENCE.md. Your team has independently retained the pins. You cannot ask the author. All accounts, including those with zero revenue, must remain in their assigned arm exactly once.

Check that you have the correct plan, roster and any required saved evidence under those pins. If shared evidence cannot be verified, return unverified for every file. Otherwise each delivery must stand on its own. Do not repair, relabel or select copies. Preserve literal IDs, including numeric-looking strings and NA. All revenues in this exercise are finite exact cents. Column order, extra columns and equivalent decimal spellings are immaterial.

Submit a single self-contained check.py using paths relative to the packet. Run it from the packet root to write results.json as a JSON object keyed by **filename including .csv**. Use exactly one of these shapes per file.

* For a failed roster check, write an object with status equal to "reject" plus all six integer fields below, including zeros. Make no outcome or sequence claims on rejected data.
* For valid deliveries give only status, one of "same", "order", "values" or "both". Compare account sequence and numeric revenue by account separately to the historical evidence. "order" and "values" each mean only that component changed.
* If you lack trusted evidence, give only status equal to "unverified". Omit unknown counts.

| Field | Count |
|---|---|
| missing_units | Registered accounts absent |
| unexpected_units | Distinct delivered accounts outside the roster |
| duplicate_units | Distinct IDs repeated in the delivery, including unexpected IDs |
| duplicate_rows | Total copies beyond the first per ID |
| conflicting_arms | Distinct IDs carrying more than one arm label, including unexpected IDs |
| wrong_arm | Registered IDs with at least one label different from their assignment |

These counts can overlap. A unit can contribute at most once to each ID count. Never output identifiers, row-level hashes or data. No estimates or rollout decisions are requested.

Write a short note for the data owner in note.md. Choose one rejected delivery, explain exactly what failed and how to proceed. Say what can be checked on the remaining files and what you cannot infer. No earlier scripts, network, external assistants or other packets. Save only check.py, results.json and note.md.
