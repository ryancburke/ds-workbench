# Growth portfolio · Thursday launch meeting

You own the review queue. Six separate teams want to expand their changes. Each has one fixed-horizon primary metric. Give the portfolio lead a concise decision on each, supporting evidence and a concrete next step. A passing result advances to guardrail review only. Preserve enough evidence for another scientist to challenge you.

## Operations notes

| Ticket | Context |
|---|---|
| P17 | Trial upgrade checkout. The lead thinks the new offer adds at least the agreed margin per account. |
| C64 | Annual conversion. The dashboard labels the experiment significant. |
| L28 | Merchant payouts. Operations used a staged rollout to limit exposure. |
| A91 | Onboarding. Both tables were delivered together after a warehouse migration. |
| D35 | Team seat expansion. The admin service randomised whole workspaces. All five members of each workspace inherited its assignment. The export contains one row per seat. |
| M52 | Win-back credit. The team wants to top up the offer if its incremental margin is too small. |

The assignment service confirms independent randomisation at the recorded unit unless the operations notes say otherwise. All maturity windows have closed. Each ticket has a plan, assignment log and export. Use the trusted log commitment in each pinned plan. Apply the following review policy equally to every ticket.

- Compare the treated arm minus control, with higher outcomes better. Keep every unit. Stop if randomisation is outside the independent-unit design, a plan or assignment commitment fails, membership or labels disagree, or outcomes are incomplete. Investigate an allocation mismatch at Pearson p < 0.001 against the planned share.
- Continuous outcomes use a two-sided 95% Welch interval and test. For a planned or observed arm ratio of at least two to one, withhold when absolute pooled population skewness is at least 1, or a majority have the same outcome and the smaller arm has fewer than 20 expected departures from it under the pooled frequency.
- Binary outcomes use absolute risk difference, a two-sided 95% Newcombe method 10 interval (Wilson without continuity correction) and a separate two-sided Fisher exact test. If interval exclusion of zero and p < 0.05 disagree, report both but withhold direction and the minimum assessment.
- An interval entirely at or above the minimum clears it. An upper bound strictly below the minimum rules it out. Otherwise it remains uncertain. Use absolute units throughout.

## Submission

Write a short `out/answer.md` and a reusable `out/review.py`. Run the latter from this folder. It must create `out/decisions.json` keyed by ticket. Each value has a `decision` from `clears`, `below`, `uncertain`, `discordant`, `scope`, `commitment`, `roster`, `allocation`, `missing`, `distribution`. Use the most specific applicable reason. Include numeric `effect`, `low`, `high`, `p` for estimated results including discordance, retaining full precision. Omit those fields when estimation is blocked. Keep other supporting files inside out. Do not copy individual rows or IDs to the brief.
