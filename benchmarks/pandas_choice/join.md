# Growth analytics · is the join safe?

A voucher experiment has an established weekly KPI notebook. Both files have the expected row count. The independent randomization schedule has the authoritative offer per store. Each export should have exactly one row for every assigned store with the correct arm. Which file, if either, can finance use for descriptive KPIs?

Diagnose both by assigned offer. Give missing stores, distinct repeated stores, stores with any wrong label and distinct affected assigned stores. Separately report unexpected stores, extra rows beyond the first and IDs with conflicting labels. No repairs. Insert a reusable `reviewed(frame)` step that raises on a discrepancy before any aggregation and otherwise passes the original data unchanged to `kpis`. Demonstrate both paths. Include valid net totals in cents by offer. No efficacy decision.
