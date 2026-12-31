# Release evidence

## v0.5.0.dev22–23 · portable dashboard reviews

In the [frozen study](../benchmarks/portable_reviews/PLAN.md), five of eight simulated authors chose Workbench. All eight independent successors rebuilt the decision in pandas after inspecting the saved JSON. In the [matched follow-up](../benchmarks/portable_reviews/REPEAT.md), two of five recipients of Workbench definitions and two of three recipients of team Python definitions applied the inherited policy to their new project. The [report](../benchmarks/portable_reviews/README.md) describes the menu order effect, task mix and limits of these observations. No human pilot files changed.

All 24 original notebooks reproduced their filed outputs and all 196 changed inputs elicited the expected dashboard behavior. Replaying all 144 dev22 cases on [dev23](https://github.com/ryancburke/ds-workbench/commit/8fa16b50c293f9e7f2615b432408f1dadeb517d2) preserved the calls, policy files and dashboard results. The five Workbench authors’ tables now identify the selected file. Local validation passed 1,202 offline tests and eight opt-in browser tests. Dev23 wheel SHA-256 `160d5bb8ed9822aebd954219b8b981cd892daad2eb6cc29e2a14f5513d32f823`.

## v0.5.0.dev20–21 · reuse across notebooks

The [frozen study](../benchmarks/notebook_history/PLAN.md) used 16 fresh simulated analysts on dev20. When requirements changed, 12 of 14 initial Workbench users returned. Eight ran a rule loaded from their earlier notebook. Nobody chose the team library. All 32 decisions matched the key and all 92 changed inputs triggered the expected behavior at aggregation. The [report](../benchmarks/notebook_history/README.md) distinguishes reopening a definition from repeating a tool choice and covers model and listing order. The study cannot establish an advantage over team Python or human productivity.

[Dev21](https://github.com/ryancburke/ds-workbench/commit/40988f715039b9ec28fa7bcf263cae7ed2719e23) adds a way to preserve approvals on a live rule, new inline examples and a compact worked comparison. All 124 recorded traces matched on replay in a separate environment. We ran 1,171 offline tests and eight opt-in Chrome tests. Wheel SHA-256 `29d7169ae64d62d971187f827d7b262d571c07c18ecc626ecc2cfff258fefed6`. Evidence for the new examples comes from tests and replay. No participants used this updated build. The human pilot remains frozen.

## v0.5.0.dev18–19 · reusable pandas checks

In the [paired notebook exercise](../benchmarks/check_reuse/README.md), 13 of 16 fresh simulated analysts used Workbench initially on dev18. Three returned unprompted. One started with reusable team Python and two with custom pandas. All 32 decisions matched the key and all 48 modified inputs triggered the expected behavior. We replayed those 80 runs with identical outputs and calls on dev19.

A separate [roster-first repeat](../benchmarks/check_reuse/REPEAT.md) on dev19 included eight new contexts. Two of six initial Workbench users returned. No first-job execution failed, compared with three failures in the corresponding eight original conditions. All 16 decisions and 28 changed-input probes passed. Each group received a different first-job example. Neither group measures use after a real delay or human productivity. The existing human pilot remains frozen.

## v0.5.0.dev17 · return to a pandas notebook

The [paired notebook exercise](../benchmarks/notebook_return/README.md) used the same wheel as the compact reader study. No new package build. Four of 16 fresh simulated scientists chose Workbench on the first job, five chose reusable team Python and seven wrote custom pandas. All 16 wrote custom pandas on the unprompted follow-up. Three first-job Workbench users still named it as their next choice in the interview. All nine library users picked the first example listed.

In a [separate comparison](../benchmarks/notebook_return/REPEAT.md), eight new contexts were told that the Python environment was shared. One of two Workbench users and two of three team library users returned. The samples are small and the initial choices differed. Neither exercise measured human retention or time saved.

All 48 notebooks reproduced their filed outputs and all 72 changes to evidence or timing produced the expected behavior at aggregation. The [checks](../tests/test_notebook_return.py) compare both implementations on the same inputs. The [worked examples](../benchmarks/notebook_return/practice.py) were created after the interviews. The original human pilot remains frozen.

## v0.5.0.dev17 · compact go and hold reviews

The [development build](https://github.com/ryancburke/ds-workbench/commit/aa0c4954d2c3fe419735ab46764570577955bf65) passed 1,099 offline tests and eight opt-in Chrome tests. The installed wheel matched both historical sets of 36 reference cases. The exported HTML matched the packaged page byte for byte. Wheel SHA-256 `223d6dc3efb890e11d063603e4a2348928086f97860e68e0a0f15fcef533ef7a`.

With the same sample open in local headless Chrome at 1,230 × 840 CSS pixels, the bottom of the fee comparison moved from 1,852 to 828 pixels below the top of the document. At 390 × 840 the revised decision ended at 668 pixels, down from 1,072. The [browser checks](../tests/test_reader_browser.py) cover near ties, a missed gross minimum despite qualifying net figures, disclosures, printing, clearing a stale fee comparison, and preserving overrides. These measurements describe this example and browser.

The [first study and repeat](../benchmarks/compact_review/README.md) used 24 and 12 separate model contexts, with balanced GO and HOLD cases. All 36 made the expected recommendation. Preference after seeing both screens moved from 0/24 to 11/12 for Workbench. Initial reliance remained 4/12 in matched conditions. The supplied records and fees were already loaded. Human usability, return use and independent scientific validity remain open. The [human pilot](../examples/handoff_pilot/README.md) is unchanged.

## v0.5.0.dev15 · inherited reports without code

The [development build](https://github.com/ryancburke/ds-workbench/commit/70a44402a04114c6eadef3ed0a7e3706d5f16852) passed 1,092 offline tests and all six opt-in Chrome tests. Both historical 36-case comparisons matched on the installed wheel. The [single-file reader](READER.md) saved from that installation matched the checked-in HTML exactly. Wheel SHA-256 `354de5c3330134c0676af7d31bc533975f6cfc97113b17b0453a1daab7e714b3`.

The [arithmetic checks](../tests/test_reader.py) include a symmetric but incorrect interval with a recomputed report digest. The reader refused it. Across 3,055 tested degrees of freedom from 2 to 10¹⁵, the largest absolute difference between the browser algorithm run in Node and SciPy's 97.5th percentile was about 1.05 × 10⁻¹² on the local setup. P-values and binary intervals remain saved values. This checks software agreement. It cannot establish the validity of the original study or replace independent scientific review.

The [two groups of fresh simulations](../benchmarks/report_reader/README.md) reviewed captured outputs of 0.5.0.dev13 and 0.5.0.dev14. All 32 gave the expected decision and reason. Across the two groups, 17 relied on team Python alone, six on Workbench alone and nine on both. All eight reviewers with an assignment conflict preferred Workbench in the interview. The final gross and net display was tested in Chrome at 390 and 1,230 pixels after the interviews. Human usability remains unmeasured. The [original practitioner pilot](../examples/handoff_pilot/README.md) remains frozen.

## v0.5.0.dev12 · inspecting checks and calculations

The [development build](https://github.com/ryancburke/ds-workbench/commit/d5507596ee832648e6aded7822df8c40f9202f00) passed 1,075 offline tests, plus both opt-in browser tests. The installed wheel matched both 36-case historical comparisons. All 13 code cells of the [inspection example](../examples/inspect_checks.ipynb) ran in IPython. The rendered example fit 390 and 1,230 pixels. Wheel SHA-256 `40bc4182ff3926ee5db2b5d824933a660275fee8786ff44fdad77e11bc634e74`.

The [prespecified study](../benchmarks/inspection/PLAN.md) used 0.5.0.dev11 and fixed Python helpers in both conditions. Of 24 fresh simulated scientists, five filed Workbench calls, eight used the team verifier and eleven wrote custom pandas code. The [interviews and comparison](../benchmarks/inspection/README.md) identify three issues. The preview and live roster used different accessors. Analysts calculated cutoffs and overlaps manually. The compact Python archive was the first choice of all eight finance reviewers.

The [revised views](INSPECTION.md) address these issues with consistent tables, labeled inputs, a verification checklist and intermediate values. The same 24 scripts ran without changes on this build. Separately, [twelve fresh sessions](../benchmarks/inspection/README.md#follow-up-on-the-revised-build) used the same example packets as the earlier output group. Both groups split 2 Workbench, 4 team Python and 6 custom pandas. Both new Workbench users found the live table. All four finance reviewers chose the team verifier. No increase in tool choice or estimate of human performance follows from this comparison. The [human pilot](../examples/handoff_pilot/README.md) remains frozen. Historical comparisons are regression checks. Independent scientific review remains open.

## v0.5.0.dev10 · existing pandas notebooks

The [installed wheel](https://github.com/ryancburke/ds-workbench/commit/3680e1a586ca06a08c89adfade6f1a52626be9e3) matched both historical sets of 36 R cases. The offline suite passed 1,054 tests and two browser tests passed separately. All nine [pandas example](../examples/pandas_checks.ipynb) code cells ran from the wheel in IPython. The rendered example fit 390 and 1,230 pixels. Wheel SHA-256 `420b467a4df1f0e6e2843f64ce0ba616bc26b12f7b77748e8274e68b58fabc10`.

The [pandas comparisons](../benchmarks/pandas_choice/README.md) used 12 fresh simulated analysts each. Three chose Workbench in the first group. Six did so when both options had examples in the notebook and Workbench included four statuses matching the handoff task. The build, prompts and model contexts changed. All submitted scripts ran again on this wheel. All eight successor cells withheld a conclusion on missing evidence. One initial script omitted the call that reproduced its brief. Its independent successor cell worked when explicitly invoked.

The [latest changes](PANDAS.md) expose deadlines as timestamps, distinguish a confirmed roster from unknown membership and require explicit verdicts for the new checks. The simulations used earlier builds. The [frozen human pilot](../examples/handoff_pilot/README.md) and independent scientific review remain separate. Existing historical cases provide regression coverage only.

## v0.5.0.dev7 · first use from a blank notebook

The [installed build](https://github.com/ryancburke/ds-workbench/commit/32ba2f5aeac3079280b629b034e889d02f009539) matched both historical sets of 36 R cases. The offline suite passed 1,028 tests and the two opt-in browser tests passed separately. All 13 [example](../examples/easy_handoff.ipynb) code cells ran from the wheel in IPython. The rendered example fit 390 and 1,230 pixels. Wheel SHA-256 `7881622b438eaf90e6da68283aca5c9e61c5e9d48d01993176799c0dbcfeb3f1`.

[Two simulated comparisons](../benchmarks/first_use/README.md) used 12 fresh contexts apiece, no manuals, the same controlled tasks and a Python alternative with its own assignment-aware verification. On 0.5.0.dev5 two chose Workbench, six the team module and four custom Python. On 0.5.0.dev6 four chose Workbench, three the team module and five custom Python. In each wave all 12 made the expected business decision. Eleven original scripts and all 12 repeat scripts completed from issued inputs alone. One initial script required a filed fingerprint. See the [failure and missing-record checks](../benchmarks/first_use/README.md#reruns-and-replacement-checks).

The [last changes](NOTEBOOK.md) add a separate fixed-cost calculation for eligible continuous estimates, permit explicit minute-precision dashboard cutoffs and distinguish a reorder from a value edit in the machine summary. They have automated checks only. The cost must be known, additive and charged once for every treated assignment. The report, original minimum and uncertainty about the assumptions stay unchanged. Simulations and historical statistical comparisons do not substitute for independent scientific validation or human usability evidence. The [original human pilot](../examples/handoff_pilot/README.md) remains frozen.

## v0.5.0.dev3 · everyday notebook handoffs

The [installed development build](https://github.com/ryancburke/ds-workbench/commit/7bf95a9bf99abb5295081f00b544346d5cecd4c5) matched both historical 36-case R comparisons. Wheel SHA-256 `2f442ad6d1dc6c07c82890b9af50d2b03986ad73d8e24ad02b141000b69538f0`. The [worked example](../examples/easy_handoff.ipynb) ran all 11 code cells in IPython, including exact replay, verification after expiry, two reordered or changed candidates and a rejected dashboard. We checked its rendered output at 390 and 1,230 pixels. The offline suite passed 1,006 tests. Both opt-in dashboard browser tests passed separately.

The [prospective notebook exercise](../benchmarks/notebook_choice/README.md) used 0.5.0.dev1. Of 12 simulated participants offered both toolkits, nine used Workbench, including one for registration alone. Six further participants used ordinary Python. All six recipients recovered the financial decision. Only the three who inherited receipts resolved the account-level question. Seventeen of 18 scripts ran on clean inputs. The remaining one needed the protected baseline it had filed. All four fresh, targeted follow-up scripts ran on 0.5.0.dev2. The latest display and guide changes have only automated checks. The simulations provide no estimate of human time savings or adoption.

The [notebook guide](NOTEBOOK.md) separates reading a verified report, repeating a Welch calculation from eligible summaries, checking individual outcomes against a receipt and replaying the complete analysis. A match does not establish source quality, independent custody or when a design was chosen. The receipt and ledger must be obtained independently. A protected store is still necessary.

## v0.4.0a1 · trusted enrollment and recovery

The [installed candidate](https://github.com/ryancburke/ds-workbench/commit/d8a1f12b40a2361368308df53704ba546e4266a0) matched both historical 36-case R comparisons. These are regression checks. An independent scientific review and the [frozen v0.3 human pilot](../examples/handoff_pilot/README.md) remain open.

[Enrollment and recovery](FRESHNESS.md) use a separate registrar, two prior approvals and a current position obtained outside the delivery. Local checks covered replacement with and without a backup, simultaneous enrollment, stale pins, service disagreement, outages, replay and conflicting histories. In the [example](../examples/fresh_register.py), Workbench withheld a decision when the two original services rolled back. The installed command rejected the superseded history and recovered a verified hold on the current one. If all three services, the independent position and all retained copies are stale, the earlier agreement can still pass. The [negative control](../tests/test_reader_recovery.py) makes that limit explicit. All roles ran on one machine.

### Can a scientist use it without instructions to do so?

In [12 fresh simulated business assignments](../benchmarks/business/README.md), 3 of 6 offered Workbench used it. All 12 avoided unsupported actions. One successor could not choose between two rebuilds. Eleven submitted programs ran with the original inputs alone. D5 also needed the submitted plan to reproduce the audit. After the exercise, only the one receipt-based successor program identified the correct rebuild under all six additional row orders. Two programs stopped safely and one remained unresolved. Neither comparative speed nor practitioner adoption can be inferred.

### Separate release exercises

1. [Eight authors](../benchmarks/release_personas/records/0.4.0a1.json) used the same wheel with seed 750269. All 44 script reruns completed. Eight receipt commitments were retained before the deliveries changed.
2. The [initial handoffs](../benchmarks/handoffs/records/0.4.0a1-initial.json) produced 12 correct logs out of 14. R06 qualified a comparison against an unpinned report in prose but made unsupported historical claims in the log. R13 saved every receipt as unverified despite correctly explaining the command results. Both held the tickets. All 14 scripts reproduced their submissions, including the errors.
3. We [froze a follow-up](../benchmarks/handoffs/PROSPECTIVE.md) before reissuing both affected scenarios, including previous successes. Six new reviewers received clearer evidence and filing instructions. Their six logs passed the original scoring rules. The [candidate record](../benchmarks/handoffs/records/0.4.0a1.json) combines those six with the eight unchanged submissions. Instruction changes and session variation cannot be separated.
4. [Clean execution](../benchmarks/handoffs/records/0.4.0a1-execution.json) reproduced all 14 logs. Thirteen scripts exited successfully alone. R14 wrote the correct log, then tried to cross-check a table in its own missing brief. In an additional run with each original brief supplied read-only, all 14 completed. The collector used this second run and independently checked the reports and receipt statuses against the installed command. The first run remains a standalone execution failure.

The exact wheel SHA-256 is `e25e4de0ef0c1016705bf171c9b7d117da601341de082635cf8a653415ec3538`. The local release preflight passed. The offline suite passed 972 tests and two browser tests ran separately. [v0.4.0a1](https://github.com/ryancburke/ds-workbench/tree/v0.4.0a1) tags the merge of [#65](https://github.com/ryancburke/ds-workbench/pull/65).

## v0.4.0.dev4 · register freshness

[Four fresh service operators and four incoming scientists](../benchmarks/freshness/README.md) exercised 40 two-writer races and 16 operator-to-reader pairings with signed responses to fresh challenges. Both toolkits produced 136 correct primary decisions each. Returning readers caught a rollback past their verified position. All 16 separate empty-reader controls accepted an old agreement when both services had also reverted. These are repeated synthetic checks on one machine.

The installed wheel at `a36a503` matched both historical 36-case R comparisons. The live command produced an agreement and a later verified hold. It withheld output during lag, outage, rollback and replay. Local checks passed 948 offline tests and two separate browser tests. Snapshot and live reports were checked at two widths. The human pilot remains on the original build.

## v0.4.0.dev3 · separate custody roles

[Twelve fresh simulated participants](../benchmarks/custody/README.md) tested the merged build with separate signing processes. Both teams recovered two omitted objections each and made 18 correct decisions each. Every new recipient replayed both teams' 36 decisions and withheld all 16 detectably faulty deliveries. All four accepted an obsolete agreement when both the packet and register were stale. The exercise used a common operator on one host. It cannot establish independent administrative control or register freshness.

The [signed rounds](../benchmarks/custody/rounds.jsonl) let the independent scorer check 144 signatures, submissions, clearances and published decisions. The new tests also replay both teams' records through Workbench. A separate optimization replay exposed assertion-dependent checks in one ordinary Python program. The frozen v0.3 human pilot remains separate.

## v0.4.0.dev3 · signed evidence collection

[Eight simulated analysts and four new successors](../benchmarks/evidence/README.md) processed two deliveries and an export-free handoff. Each toolkit produced 144 exact decisions across repeated histories, including 64 verified holds and 48 unverified packets. All first and successor programs passed the hidden fourth round. The median first program used 24 nonblank lines with Workbench and 67 with ordinary Python. Input preparation, signature helpers and a one-round policy were provided. Real custody, identity checks and practitioner usability still need independent testing.

The installed wheel at `40c8542` matched both historical 36-case R comparisons. It verified all four [example rounds](EVIDENCE.md) and rejected an earlier return to review after a later objection. Local validation passed 907 offline tests, two separate browser tests and the four reports at two widths. The human pilot source, ZIP and original wheel are unchanged.

## v0.4.0.dev2 · revision resolution

[Eight fresh model analysts and four new archive reviewers](../benchmarks/resolution/README.md) handled conflicting source claims, incomplete provenance, split decisions and superseded records. Each toolkit produced 64 exact decisions, recovered 48 intact records and withheld 16 missing, altered or superseded records. All original programs passed a hidden transfer at 14 days. The median resolution script had 14.5 nonblank lines with Workbench and 77.5 in ordinary Python. Both received verified candidate summaries. Actual source custody, human speed and comparative reliability remain open.

The installed wheel at `9267caa` reproduced the [example](RESOLUTION.md), including verification after export expiry, and matched both historical 36-case R comparisons. Six command-line reports passed checks at two viewport sizes. Local validation passed 873 offline tests and two separate browser tests. The original source, ZIP and wheel for the v0.3 human pilot are unchanged.

## v0.4.0.dev1 · revision investigation

[Eight fresh model recipients](../benchmarks/revisions/README.md) tested revenue and conversion at seven and 28 days. Their original scripts also passed unseen 14-day histories. Each toolkit produced 96 exact submitted investigations, recovered 40 intact records without CSVs and withheld all eight altered records. Median first-script length was 18.5 nonblank lines with Workbench and 53.5 with ordinary Python. The tasks shared cases, supplied references and used a common input loader. The exercise measured no human time.

The installed wheel at `a55becd` passed both historical 36-case R comparisons. The [example](REVISIONS.md) reproduced the same files from the installed package and the checkout. The command-line tool verified intact investigations and rejected altered ones after export expiry. Local checks included 826 offline tests and two separate browser tests. The frozen v0.3 human pilot remains unchanged. The new feature does not clear holds or independently establish which source is correct.

## v0.4.0.dev0 · timed follow-up

[Eight new simulated recipients](../benchmarks/takeover/README.md) inherited the original reviewers' work after the fourth delivery. Each toolkit correctly handled 16 scheduled deliveries and four recovery decisions. In a separate, unplanned transfer to different horizons, all inherited programs kept the correct status. Three Workbench recipients' custom investigation scripts inferred units from duration and failed. The study found no accuracy advantage or evidence about human speed. The frozen human study is separate.

The [three-visit comparison](../benchmarks/maturity/README.md) tested staggered cohorts and late revisions with eight fresh simulated reviewers. Both toolkits passed all seven deliveries per reviewer and the unseen replays. [Follow-up](FOLLOW_UP.md) is limited to closed rosters and one fixed-horizon analysis. It requires a trustworthy source cutoff and an independently retained current checkpoint.

The installed wheel at `46b37e0` matched both 36-case R references from v0.3. Those are regression cases for the underlying analysis. The separate timing oracle checks maturity states, row order, outcome changes and agreement of the first estimate and interval. The example's seven CLI updates replayed exactly. The new design has no independent scientific or human sign-off. The frozen v0.3 human pilot is unchanged.

## v0.3.0a2.dev2 · assignment diagnostics

Two [matched synthetic comparisons](../benchmarks/assignment_diagnostics/README.md) used 16 fresh model sessions across two candidate builds. Both toolkits reached full accuracy, including on held-out batches and unverified evidence. Every follow-up Workbench reviewer checked the shared inputs without constructing placeholder data. Performance with human scientists remains unknown. The [frozen human pilot](../examples/handoff_pilot/README.md) continues to use dev0.

The installed dev2 wheel passed both frozen 36-case R comparisons. It read receipts newly issued with dev0 after the original export was removed from the packet. Its direct comparison APIs supplied all six correct counts on 32/32 rejected follow-up deliveries. The earlier wheel rejected the same 32 files and returned none of those complete structured diagnoses.

## v0.3.0a2.dev0 · default handoffs

The [default handoff study](DEFAULT_HANDOFFS.md) compared twelve new model sessions after the author scripts and exports expired. Both toolkits supported all nine replacement classifications. The [first submissions and controls](../benchmarks/public_field/defaults/results.json) are separate from release qualification.

The installed development wheel passed the two [frozen R comparisons](SCIENTIFIC_VALIDATION.md) with 36 cases each and accepted the earlier alpha's detached receipt on all nine public deliveries. Exact replay of older reports still requires their original runtime. Local tests passed with the optional connector (716), without it (715) and in both opt-in browser checks. These are regression checks. Independent scientific review and the human pilot remain open.

## v0.3.0a1 · supplementary field study

The [public field comparison](PUBLIC_FIELD_STUDY.md) used three historical experiments and staged refreshes after the alpha release. Twelve fresh model sessions compared Python with and without Workbench. Four more tested guide wording. The [frozen evidence](../benchmarks/public_field/README.md) is separate from the synthetic release tests. The practitioner pilot and blinded statistical review remain open.

## v0.3.0.dev2 · scientific validation

**Two release blockers were found in simulations.** The current candidate restricts use of Welch inference for unequal arms with sparse or strongly skewed outcomes. The [scientific validation report](SCIENTIFIC_VALIDATION.md) records all three runs, the original failures, over-withholding, two frozen R comparisons and the remaining independent review. The previous figures below describe the earlier build.

## v0.3.0.dev0 · registered experiment review

**17 December 2026.** The [v0.2.0a1 tag](https://github.com/ryancburke/ds-workbench/tree/v0.2.0a1) remains the alpha baseline. The v0.3 work adds a protocol commitment, independent assignment reconciliation and opt-in review history. All results below use synthetic data.

| Check | Local result |
|---|---|
| Offline tests | 559 passed with the optional connector. 558 passed without it, with the connector signature test skipped. Two opt-in browser tests ran separately and passed. |
| Clean base installation | Built a wheel and installed it outside the checkout with only base dependencies. Dependency checks passed. The CLI and the worked notebook reproduced the same complete JSON report. |
| Adversarial checkout export | The original 2,000 assignments yielded +1.80205 per user, with a 95% interval of +0.92530 to +2.67880. Reversing all labels kept the split at 50/50. The review found 2,000 conflicts and withheld the estimate. |
| HTML | Inspected successful and withheld reports using local headless Chrome. Desktop and narrow layouts used 980 and 500 CSS pixels. Browser and driver limitations are the same as the alpha checks below. |
| Session and replay | A changed log, changed analysis table, different approved protocol or failed rerun could no longer support a decision. A modified history file could not be overwritten. |
| Local timing | One run on 100,000 synthetic units took 0.07 s to register and 0.55 s to review in memory. This excludes CSV parsing and provides no service-level guarantee. |

### Frozen reference cases

The [reference generator](../benchmarks/experiment_reference.py) and [answers](../benchmarks/experiment_reference.json) were committed in `8bbae59` before implementing v0.3. The generator does not import the product. Ten continuous cases compare with [SciPy’s unequal-variance t test](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.ttest_ind.html), using a one-sample test when one arm is constant. Ten binary cases use [SciPy Wilson limits](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats._result_classes.BinomTestResult.proportion_ci.html) for the Newcombe interval and integer enumeration of the conditional distribution for Fisher's two-sided p-value.

The [tests](../tests/test_registered_experiment.py) compare the point estimate, standard error, both interval limits and p-value to the frozen answers with absolute tolerance `1e-10`. All 100 comparisons passed. The largest observed absolute difference was `2.23e-16` rounded up. Nineteen reviews passed and one sparse binary case correctly returned caution. All eight failure cases withheld the estimate. These covered replacement, a two-user swap, full inversion, lost and extra users, simultaneous log and table changes, missing follow-up and allocation imbalance.

Run `.venv/bin/python -m pytest -ra tests/test_registered_experiment.py tests/test_experiment_review.py` to reproduce the checks. The references exercise different calculations with some shared numerical dependencies. The same development effort authored the cases and implementation. They provide regression evidence only. A supervised pilot still requires independently reviewed, blinded cases, representative workflows and independent custody of the plans and logs.

## v0.2.0a1 alpha

**17 December 2026 · local alpha.** Changes are based on [2264edb](https://github.com/ryancburke/ds-workbench/commit/2264edb1bba94215de16eb424b5ef7a63259189c). All analytical inputs were synthetic. No production data, live warehouse, credentials, paid model calls or external deployment were used to validate the release.

## What passed locally

| Check | Observed result |
|---|---|
| Source suite with the optional Databricks dependencies | 488 passed. The two opt-in browser tests ran separately. |
| Fresh development environment without those dependencies | 487 passed. The connector signature test and two browser tests were skipped. |
| Browser behaviour | Both opt-in tests passed in headless Chrome using stubbed skills, local stylesheets and blocked external traffic. Eleven routes were checked for unexpected skill runs. The other test navigated away during an active run. |
| Installed distribution | Built and installed the wheel outside the checkout with only the base dependencies. The CLI, standalone report, strict replay and notebook cells ran without Dash, the model SDK or Databricks. Dependency checks passed. |
| Decision synthesis | All five local fixtures matched their expected status, conclusion and report checks. These are deterministic contract cases. They do not measure model quality. |
| Failure injection | The scorer gave zero and failed every one of 54 cases when given an error result. Fabricated headlines with real citation IDs failed. Multi-table errors and failed reruns remained visible. |
| Catalog fixture | The strongest name match came last alphabetically among 201 candidates. It ranked first with three SQL statements on the cold path and one additional statement on repeat. This used the SQLite test adapter. |

The local runtime was macOS arm64 with Python 3.12.12, pandas 3.0.6, NumPy 2.5.4 and SciPy 1.18.0. The browser check used an existing Chrome 159 installation with a cached ChromeDriver 155 and version checks disabled. The report was inspected in memory at 980 and 500 CSS pixels because direct browser file navigation stalled. The [CI configuration](../.github/workflows/test.yml) adds Python 3.11 with pandas 2 and Python 3.12 with pandas 3. The [branch run](https://github.com/ryancburke/ds-workbench/actions/runs/50044627070) and [pull request run](https://github.com/ryancburke/ds-workbench/actions/runs/50044680299) both passed before tagging.

## Statistical checks

Run `python -m benchmarks.experiment_calibration` from the repository root with the development environment active. The [script](../benchmarks/experiment_calibration.py) uses a nominal two-sided 5% level. The [regression tests](../tests/test_experiment_review.py) independently calculate the adjusted standard error using projection with QR and compare the unadjusted interval to SciPy.

| Synthetic design | Observed result | Interpretation |
|---|---|---|
| 2,000 normal null experiments, control n = 100 and SD = 1, treatment n = 50 and SD = 3 | 105 rejections, 94.75% interval coverage | Consistent with nominal coverage in this setting. The Monte Carlo standard error near 95% is about 0.49 percentage points. |
| 500 null regressions, same covariate measured at scales 1 and 100,000,000 | 24 rejections at each scale. Each pair of p-values matched within the test tolerance. | The original audit observed 24 and 500 rejections respectively. The scaled design and covariance calculations resolve this counterexample. |
| Two independent binomial arms, n = 50 and event probability 1% in each arm | Across all 2,601 count pairs, exact-test rejection probability 0.00132% and interval coverage 99.9823% | Very conservative. A high p-value here conveys little about equivalence. |
| 40-store synthetic rollout with a pre-existing slope difference and zero true effect | A stubbed reviewer returned valid. The diagnostic overrode it and withheld identification. | The pre-trend check catches this failure. It cannot certify parallel trends. |

The data checks include target-preserving large samples, boolean proxies, string outcomes, and out-of-sample categorical rates. The categorical signal uses fold-specific training rates and compares pairs from the same held-out fold, following the leakage-prevention principle behind [cross-fitted target encoding](https://scikit-learn.org/stable/modules/generated/sklearn.preprocessing.TargetEncoder.html). Timing and availability still need human verification.

## How to reproduce

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install . -r requirements-dev.txt
.venv/bin/python -m pytest -ra
.venv/bin/python -m benchmarks.experiment_calibration
.venv/bin/python -m benchmarks.runner --filter decision/
.venv/bin/python -m pip install -r requirements-databricks.txt
.venv/bin/python -m pytest -ra
RUN_BROWSER_TESTS=1 .venv/bin/python -m pytest tests/test_browser.py -ra
```

The browser tests require a compatible local Chrome and driver. The decision-only command writes local benchmark history. Other benchmark filters can invoke paid providers. The [experiment guide](EXPERIMENTS.md) covers CSV review, replay, assumptions and failure handling.

## Remaining release risks

* No blinded evaluation on independently held-out organisational experiments. Product usefulness, review time and willingness to adopt are unmeasured.
* The primary review is for independently randomised units at a fixed horizon. Sparse events, heavy tails, multiplicity, sequential monitoring and clustered designs need separate validation.
* Snapshots and reports are user-controlled. A matching replay does not establish prior registration, source completeness or authenticity. The session mechanism assumes a single analyst and is not a concurrent multi-user store.
* The catalog test double cannot establish live SQL dialect compatibility, privileges, warehouse latency or query cost. Candidate retrieval is capped and name prioritisation can still miss a stronger match in other metadata.
* The other skills remain experimental. The release has no fresh live-provider quality scores. Sanitising categorical labels does not address all disclosure risks. Identity, access control, retention, sandboxing and provider review are outstanding.
