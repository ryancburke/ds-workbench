# A call before the account team meets

You cover product analytics at a software company. The VP wants to make the new reminder sequence standard for every trial. "Sales says it raised activation past our target. Can I tell the account team to switch tomorrow? If you disagree, tell me exactly what you need from whom, and when." Give the VP a defensible decision and leave useful instructions for whoever covers tomorrow.

## What operations sent

- `allocation.csv` is the permanent experiment-service ledger for the entire closed cohort. The service independently randomized each workspace in a planned 50/50 split. A is the standard sequence. B is the proposed sequence.
- `dashboard.csv` is today's CRM export, one intended row per workspace. The arm is the CRM's recorded sequence. Its 0/1 flag reports whether activation has been recorded in the workspace's first 14 days. The dashboard populates zero until an event arrives.
- All times are UTC. It is October 24, 2026 at 12:00. Data Engineering guarantees event completeness through October 21 at 12:00. The source contract budgets 48 hours of reporting lag after the end of each workspace's window.

The launch agreement calls for one final read of all 900 assigned workspaces. The lower bound of a two-sided 95% interval for the absolute gain in 14-day activation must exceed 3 percentage points before support readiness review. This is the only planned outcome. Sales is using an export from this morning.
