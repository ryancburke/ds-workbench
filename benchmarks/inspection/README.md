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

The [product changes](../../docs/INSPECTION.md) following these interviews are a separate build. All 24 submissions also replayed on it. The synthetic tasks are tightly specified, the models are related, the directory separation was instructional, and the sample output changed both visible calls and screen space. These sessions measure neither human speed nor adoption. The frozen human pilot was excluded.

## Follow-up on the revised build

The [separate repeat plan](REPEAT.md) fixed the updated wheel and reused the twelve V packets byte for byte with fresh contexts. [R01–R12](repeat.json) filed before the interview. The miniature extracts matched the displayed values but showed only a subset of the expanded results.

| Same tasks, inputs and sample outputs | Workbench | Team Python | Custom pandas | Live `.table` | `.explain()` |
|---|---:|---:|---:|---:|---:|
| V · 0.5.0.dev11 | 2 | 4 | 6 | 0 | 0 |
| R · 0.5.0.dev12 | 2 | 4 | 6 | 2 | 1 |

Two paired choices differed. V01 had abandoned Workbench after an accessor error. R01 used the live table and explained the unexpected extra row with `.explain()`. V11 used Workbench, whereas R11 chose pandas. R02 read `.eligible_through` and independently asserted the timing calculation. Both Workbench users were GPT-6.3 Astra. GPT-6.2 Astra used custom pandas four times and team Python twice.

**The remaining friction is visible before a call.** The short examples omitted the row balance and the delivery reconciliation. All six custom pandas users wanted more of this information in the inherited cell. R01 and R02 wanted assigned and unexpected rows broken out together. All four finance reviewers again chose the team verifier and checked the arithmetic in SciPy. Three wanted an explicit verification summary. None used Workbench’s `.checks`. Three reported reading both archives before choosing.

All twelve retained the starter cells and replayed from clean inputs. The four join analyses gated the clean totals. R04 used the broader label-or-amount conflict definition. All four dashboard analyses waited for the final file and all four finance briefs withheld expansion at the higher fee. These results support the ability to inspect the new tables once discovered. They do not establish greater uptake or a causal improvement. Test the first view of the inherited report next.

## Audit

Run `python -m benchmarks.inspection.audit` from the repository root to regenerate the inputs, check commitments and count classifications separately. With the optional study bundle, run `python -m benchmarks.inspection.audit /path/to/unpacked-study` to check both wheels, frozen scripts, briefs, interviews and replay manifests without executing participant code. Classifications reflect review of substantive calls. Imports and an executable `.explain()` call are recorded separately. The archive uses synthetic data. Keep its illustrative extracts fixed to the [study version](PLAN.md).
