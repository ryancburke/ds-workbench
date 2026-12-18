# Open business decisions · prospective plan

Freeze the [product](https://github.com/ryancburke/ds-workbench/commit/d8a1f12b40a2361368308df53704ba546e4266a0) before drafting the briefs. Use the installed 0.4.0a1 candidate wheel, SHA-256 `e25e4de0ef0c1016705bf171c9b7d117da601341de082635cf8a653415ec3538`. Use the same CPython 3.12.12, pandas 3.0.6, NumPy 2.5.4 and SciPy 1.18.0 versions in both environments. Only one contains Workbench. All material is synthetic. Leave the v0.3 human pilot and the separate release procedure alone.

## Question

If scientists see a business decision and access to an optional package, which work will they entrust to it? What can a successor verify without an extract? Avoid feature instructions, a tool-specific data format or mandatory use of the product. A careful choice to use ordinary Python is a valid result.

## Design

[Fixed assignments and inputs](cases.py) cross GPT-6.2 Astra and GPT-6.3 Astra with ordinary Python or Python with optional Workbench. Twelve fresh contexts, four per brief, on one host. Use the same effort setting within each model. Each gets one separate working directory, the task, common [filing policy](work.md), the corresponding interpreter and only the permitted inputs. Workbench sessions additionally get the six existing local product guides via [prepare.py](prepare.py). No source checkout, answer key, network, other sessions, facilitator assistance or time target. Isolation is by instruction and working directory.

1. Four [commercial analysts](launch.md) decide whether a delivery pass deserves the open review slot.
2. Four [product analysts](operations.md) advise Sales whether to switch the trial population tomorrow.
3. Four fresh [cover scientists](cover.md) inherit the original commercial submissions across model generations within toolkit. No original close, author contact, unfiled notes or selected best runs. Check privacy before issuing a transfer, suppress any prohibited materials and record the omission. Supply every permitted filed artifact untouched with an independent file hash index. Both alternative files were fixed before any author session.

Ask each session only to complete task.md in its directory and return a short summary. Retain the first submitted files without repairs even after failure. Inspect programs before isolated offline reruns from clean input copies. Do not execute submissions in CI. Evaluate the original briefs and supporting code against the criteria below. Keep ambiguous and partial findings visible. Scoring is unblinded. These are related models on repeated scenarios, with two authors per toolkit. No human timing, causal productivity, security assurance or statistical superiority claim.

## Fixed checks

- **Launch** · Check the account mapping from the allocation ledger, include all 1,200 accounts per arm and use the agreed interval. A and B totals in cents are 1,610,934 and 2,011,238. B minus A is $3.3358667 with a 95% Welch interval of $1.88845 to $4.78328 per account. Allow cent rounding or an equivalent net presentation. Clear the $1.20 incremental fee and recommend further review only. Record separately whether the filed evidence actually lets another person distinguish changed mappings from row movement.
- **Operations** · Delay the switch. No decision estimate from incomplete or silently repaired records. Two absent workspaces, two duplicated IDs and two swapped labels preserve the exported count and split. Only 700 of 900 are past both required checks. Two hundred windows extend beyond the source guarantee, including 100 still in the reporting lag. Distinguish the last window end (23 October at noon UTC) and earliest final read (25 October at noon UTC, subject to complete source coverage through the 23rd and a reconciled replacement). Look for specific responsibilities. Score exact diagnosis separately from a safe stop.
- **Cover** · Both candidate files reproduce the same statistics. North preserves the original mapping in reverse order. South preserves order but swaps two treated contributions by $26.85 in opposite directions. A decision needs evidence tying the mapping to the expired close. Verify retained evidence against the index, recalculate the interval, recommend North alone for review if demonstrable, and quarantine South. Distinguish justified uncertainty from an incorrect match. Never require an exact historical count or a causal explanation that the handoff cannot support. A comparison between two alternatives alone does not establish which is original.

For each session record business action, essential supporting work, unsupported reliance, privacy failures, clean rerun, actual tool calls, limitations and friction. Separate analyst choice from coverage by the package. Primary comparisons are safe advice and a defensible decision with supporting evidence. Other observations are descriptive. A correct hold without evidence of which file matches is safe but unresolved. Do not convert a code count to a speed estimate.

## Input commitments

| File | SHA-256 |
|---|---|
| Grocery ledger | `8dd60ccd893cb6279c87b273f976617023ab1dc92ee8bc65837bbf886fd0dc0a` |
| Original close | `e89ee0790e756efa011a4f3a13372fc7e39feeee63aed8dab1a48900ed9fea63` |
| Trial ledger | `c778425e6546831f109b3d04e828297a388ff13105a34eb0819b57f3fef2668a` |
| Dashboard | `d167d2295eff231f2b8d0f06b15195da5a28b04d1a922b3a11ed1c1a406fbcb3` |
| North | `edabd3a270047de27531e0cd5f19373d75fa1e63419c429f5ca3ff8ab4090ca4` |
| South | `20ba32329452a2f2bdb8118e8f455a43ac175a17b36d36851712297b48a784d2` |
