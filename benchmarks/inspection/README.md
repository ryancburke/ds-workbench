# Which checks can I inspect?

[Study plan and decision key](PLAN.md) · [Paired inputs](inputs.json) · [Session records and interview summaries](results.json) · [Questions](interview.md) · [Independent comparator](team_checks.py)

**Adding a short output example did not produce a clear gain.** In 24 fresh simulated notebook sessions, five used Workbench, eight used the team's Python functions, and eleven wrote their own checks. Only I10 called `.explain()` in filed code. V01 reported trying it during exploration, then filed pandas code. The finance task revealed the biggest gap. All eight reviewers preferred the small Python archive and its ordinary dictionary of numbers.

| Sessions | Workbench | Team Python | Custom pandas | Both toolkits |
|---|---:|---:|---:|---:|
| Calls only · I | 3 | 4 | 5 | 0 |
| Calls and sample output · V | 2 | 4 | 6 | 0 |
| Join correction | 2 | 0 | 6 | 0 |
| Dashboard refresh | 3 | 0 | 5 | 0 |
| Finance after expiry | 0 | 8 | 0 | 0 |
| GPT-6.3 Astra | 5 | 4 | 3 | 0 |
| GPT-6.2 Astra | 0 | 4 | 8 | 0 |

Rows are alternative breakdowns of the same 24 sessions. Paired desks matched model, task and listing order. Only three of twelve pairs differed in tool choice (01, 02, 10). Inline help mattered in the interviews. All five who used Workbench reported reading its help. No finance participant ran both verifiers. Choosing the smaller archive first could settle the decision before Workbench was tried.

## What the filed work supports

- **Join.** All eight rejected the balanced correction with two switched labels and gated the existing totals function. Only the final file reached aggregation. The first file had four surplus rows and two label conflicts, including one outside the schedule. The repeated standard site also had a wrong label. V07 counted conflicts in labels **or** amounts. This gave the same two IDs on these inputs. It would be a different check on other data.
- **Refresh.** All eight waited for the final file. The timing split, correction defects and UTC deadlines agreed with the key. Everyone using Workbench computed the effective cutoff separately. I11 also reconstructed all timing and reconciliation flags in pandas and asserted agreement.
- **Finance.** All eight used the team verifier and computed the Welch multiplier again in SciPy. They separated the gross criterion from the net hurdle, shifted both bounds and withheld expansion. The lower bound fell from $0.809 to $0.109 per assigned site against a $0.65 floor. Retained summaries cannot validate the expired outcome rows. Extra manual ledger checks described in interviews were not always in submitted code, for example I12. The verifier itself checks the ledger.

Each session used one fresh context with one task and both options installed, plus the choice to write ordinary Python. Workbench and the independent Python toolkit were held fixed. Participants could consult public inline help. They received the same interview **after** the scripts and briefs were frozen. All 24 preserved the inherited code and replayed successfully in fresh offline IPython sessions. We inspected the scripts and briefs against the decision key. Replay checks generated files, including any generated brief. A separately authored brief remains a frozen human-readable artifact. A successful replay alone says nothing about decision quality.

## What to change

1. **Keep the same accessor.** V01 tried `audit.table` after seeing `ds.preview("roster").table` and hit an AttributeError. Others calculated the intersection by hand, or wanted row balance and unexpected conflicts visible together.
2. **Put the effective cutoff next to the deadlines.** V02, V11 and I11 wanted the earlier of the source guarantee and extract minus reporting lag, alongside the by-arm counts.
3. **Show the evidence boundary beside the numbers.** Finance wanted both ledger labels, named variance contributions, the effect of fees, and a short list of verified inputs and missing evidence. Give reviewers ordinary pandas values to check independently.

The [product changes](../../docs/INSPECTION.md) following these interviews are a separate build. No new preference result is inferred from compatibility replays. The synthetic tasks are tightly specified, the models are related, the directory separation was instructional, and the sample output changed both visible calls and screen space. These sessions measure neither human speed nor adoption. The frozen human pilot was excluded.

## Audit

Run `python -m benchmarks.inspection.audit` from the repository root to regenerate the inputs, check commitments and count classifications. With the optional study bundle, run `python -m benchmarks.inspection.audit /path/to/unpacked-study` to check frozen scripts, briefs, interviews and replay manifests without executing participant code. Classifications reflect review of substantive calls. Imports and an executable `.explain()` call are recorded separately. The archive uses synthetic data. Keep its illustrative extracts fixed to the [study version](PLAN.md).
