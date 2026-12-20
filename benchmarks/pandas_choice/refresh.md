# Operations analytics · when can the dashboard close?

The team is refreshing one closed voucher cohort. Each tuple in `updates` supplies the frame, extract time and guaranteed source coverage cutoff, respectively. Follow each assignment for seven elapsed days, then allow two days for reporting. The cutoff must cover each window end. Equality is sufficient. The randomization schedule is authoritative. Expect one row per assigned store with the correct arm.

For both deliveries give mutually exclusive counts by assigned offer for windows still open, closed but waiting for source only, reporting delay only, both, or fully covered by time. Count the schedule once. Separately report missing, repeated, wrongly labeled and distinct affected assigned stores by offer, plus unexpected stores. Which dashboard can close? Give the earliest possible time and required source coverage for the whole cohort. Leave the outcomes out of the decision.
