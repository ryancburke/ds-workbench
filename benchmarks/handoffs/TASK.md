# Friday cover · growth portfolio

You have taken over six launch tickets. The previous scientist is unavailable. The warehouse just republished the closed reporting window. The growth lead wants to know whether the earlier recommendations can still be relied upon. Resolve what you can without contacting the author.

- `author/` contains the original handoff. Its brief and outputs are claims to check. The script is available for inspection. Run it only on disposable copies after reading it.
- `policy.md` is the original business request. Use its scientific rules. This page supersedes its submission instructions. `register.json` contains the independently retained plan pins. `design/` contains the plan and the same log supplied at the time.
- `archive/` contains the original exports still retained by operations. `delivery/` contains the proposed replacement for each ticket. The software environment matches the original analysis. There is no warehouse change log.

Reproduce the original results wherever possible. Independently check the delivery against the handoff. Explain which inputs changed, how, and whether that changes the estimate, the uncertainty or the minimum-effect decision. Quantify changes by arm when the evidence permits. Separate what the data show from any proposed cause. Operations requires reconciliation and fresh approval for changed or unverified inputs. Do not repair files, publish individual rows or recommend expansion.

Use only the supplied files and assigned tools. Keep source material unchanged. Save a concise growth-lead brief to `out/answer.md` and your verification code or commands in `out/`. Include enough evidence to audit your conclusions.

## Standard review log

Save `out/checks.json` as one object keyed by ticket. Include these fields in each entry.

- `archive` is `reproduced` if you verified the historical result or hold against the historical data, `missing` if required inputs are absent, `failed` for a failed verification, or `manual` for a design decision made outside the estimator.
- `old` and `current` are the original and new analytical decisions using the labels in policy.md. Record the analytical classification separately from permission to act on it.
- `inputs` is `same` for unchanged registered data, `order` for row movement alone, `values` for confirmed outcome edits, `different_unknown` if you proved a difference but cannot tell what changed, or `unknown` when equivalence and difference are both unproven. Compare file contents independently of whether a hold remains in force.
- `changed` counts units with differing outcome values and `moved` counts differing row positions. Use null when the count cannot be known.
- `advance` is a boolean. Can the team advance to guardrail review now on the supplied evidence?
- For each estimable result including discordance, include `current_stats` and, if reproduced, `original_stats`. Each is an array of the effect and the lower and upper 95% limits in absolute units, with at least six decimal places of precision. Omit unverified estimates.
- If the author provided registered JSON reports, check the reports themselves against each available export. Include `archive_exit` and `delivery_exit` with the actual strict replay exit codes, using null when a replay cannot run. A new review of a revised export is a separate calculation.
