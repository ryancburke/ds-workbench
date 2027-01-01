# Roadmap

## Where we are

**Local alpha.** [v0.4.0a1](https://github.com/ryancburke/ds-workbench/tree/v0.4.0a1) is tagged. It covers a registered two-arm experiment through a colleague checking a later revision on a replacement device. The [v0.5 notebook workflow](docs/NOTEBOOK.md) is in development. Its use by working scientists remains untested.

| Milestone | Position | Evidence or next decision |
|---|---|---|
| v0.2 · Local review | Tagged | Run the registered CSV workflow and reproduce a report offline. |
| v0.3 · Reproducible handoff | Tagged alpha with subsequent development builds | Assignment diagnostics, statistical limits and portable receipts. Both historical R comparisons are regression checks. |
| v0.4 · Repeated review | Tagged alpha | Check maturity, investigate revisions, carry objections across signed rounds and [recover a reader](docs/FRESHNESS.md). Scope stays at one prespecified outcome per closed roster. |
| v0.5 · Everyday handoffs | In development | Can a colleague verify a replacement export after the original expires, without asking the author which files or checks to keep? |
| Independent scientific review | Open | A [separate reviewer](benchmarks/validation_v03/REVIEWER.md) controls at least 20 new blinded experiments. Check interval validity, missed blockers, incorrect directions and unnecessary withholding. Resolve discrepancies before a supervised pilot. |
| Practitioner testing | Recruitment | The [frozen v0.3 handoff study](examples/handoff_pilot/README.md) targets eight scientists in four pairs. Measure time to correct verification and explanation. Assess later builds separately so the original comparison stays interpretable. |
| Managed deployment | Later | Identity and access controls, protected shared records, retention, key management, incident handling and recovery still require design and testing. |

## v0.5 · everyday handoffs

In the [notebook study](benchmarks/notebook_choice/README.md), 9 of 12 simulated scientists offered Workbench used it for at least one step. All three authors who used the review saved a receipt. Their three successors identified the correct rebuild after expiry. Three others safely withheld both files. The authors decided what to retain, which limits comparisons between toolkits.

In the separate [blank notebook comparison](benchmarks/first_use/README.md), 2 of 12 fresh simulated scientists chose Workbench when the Python alternative included an independent check by assigned ID. After simplifying the first call, 4 of 12 new sessions chose it on the same inputs. Eight in the repeat skipped it altogether. All eight migration reviewers found the right export. These cohorts cannot establish a change in adoption or speed.

[Checks for existing pandas notebooks](docs/PANDAS.md) can stop a bad join, check elapsed time or preserve one numeric column for a successor. In the [pandas exercise](benchmarks/pandas_choice/README.md), 3 of 12 first sessions used Workbench, two used the team module and seven wrote their own code. With both examples visible and an updated build, 6 of 12 fresh sessions used Workbench. Every successor handled missing evidence. The models differed sharply in their choices. The follow-up also matched the requested status labels directly.

In [24 matched notebook sessions](benchmarks/inspection/README.md) with both builds fixed, three of twelve used Workbench with calls alone and two of twelve with sample output. All eight finance reviewers chose the team Python verifier. [Inspection tools](docs/INSPECTION.md) now expose overlapping defects, the effective cutoff and the scope and arithmetic of a verified review. In a separate repeat on this build, two of twelve chose Workbench. Both used the live tables. All four finance reviewers still chose team Python.

The [offline reader](docs/READER.md) opens a colleague’s saved report without Python. In [32 simulated reviews](benchmarks/report_reader/README.md), 26 opened the team's Python command first. All eight reviewers with conflicting assignment logs preferred Workbench afterward. They valued knowing what matched and what to request. Both readers supported the expected decision in their respective sessions. The exercise used text captures and every case required a hold.

In the [compact reader comparison](benchmarks/compact_review/README.md), 24 simulated scientists chose Python in the interview after inspecting both screens. Following a redesign, 11 of 12 fresh reviewers preferred Workbench. Initial reliance stayed at 4/12 in each matched group. All 36 recommendations correctly distinguished advancement for sign-off from a hold, including fees within a cent of the threshold. Screen interpretation is only one part of usability.

In [two consecutive pandas notebooks](benchmarks/notebook_return/README.md), none of four Workbench users or five team library users returned without a prompt. All 16 analysts wrote custom pandas on the second job. Every library user had picked the first example listed. In eight fresh sessions with a shared environment made explicit, one of two Workbench users and two of three team library users returned. All three reused a familiar function. Both analysts who needed to add timing to a roster check wrote the timing code themselves.

In the [reusable checks exercise](benchmarks/check_reuse/README.md), three of 13 initial Workbench users returned. In a separate [roster-first repeat](benchmarks/check_reuse/REPEAT.md), two of six returned. Reusing the same rules across versions of a single file was common.

[Prior notebook checks](docs/PANDAS.md#how-do-i-reuse-a-check-from-another-notebook) can be inspected without running the old notebook. In [16 new simulated pairs](benchmarks/notebook_history/README.md) with a copy of the previous notebook and a second approval required, 12 of 14 initial Workbench users returned. Eight ran a recovered rule. Nobody chose the team library. Both switches to custom pandas came when timing checks were no longer required. The groups saw different tasks and examples, so these numbers cannot measure improvement over earlier studies.

A [portable dashboard review](docs/PANDAS.md#how-do-i-keep-the-entire-dashboard-review) now saves the full version comparison, approval rules, timing and optional sum by arm. Five of eight simulated authors chose Workbench and three chose team Python. [All eight fresh successors](benchmarks/portable_reviews/README.md) inspected their JSON and rebuilt the decision in pandas. With a readable handoff, four of eight new successors ran the saved review. Two used each library. Both Workbench reuses occurred on the same timed GO task. These groups cannot establish human preference or comparative speed.

**Next product decision.** Can the scientist see exactly why a file passed or stopped without rebuilding the logic by hand? Show the selected version, required and observed evidence, all retained safeguards and the reason for withholding totals. Try a missing approval alongside a passing backup, a stale metric and conflicting requirements. Measure whether reviewers spot a wrong decision and whether they reuse the review on simpler tasks. Leave the existing practitioner pilot unchanged.

Keep asking the [post-task questions](benchmarks/first_use/interview.md) after filing. Distinguish tool use, attempts and stated preferences. Keep simulated feedback, human timing data and independent scientific evidence separate. The existing practitioner pilot stays frozen.

## v0.4.0a1 · trusted enrollment and recovery

The [new reader protocol](docs/FRESHNESS.md) checks a separately obtained current position against fresh replies from the publisher, witness and registrar. An old backup can detect a conflicting history. A lost reader can be replaced without a backup if enrollment can be re-established independently. Ordinary offline analyses need none of these services. The [recovery tests](tests/test_reader_recovery.py) also demonstrate the limit. A rollback of every independent record leaves no later evidence to detect.

## v0.4.0.dev4 · register freshness

The [live register check](docs/FRESHNESS.md) requires two independently pinned responses to a fresh challenge and checks the previously retained position at its original round. Competing writes, outages, witness lag and recovery were exercised on one host. The local protocol depends on trusted enrollment, current independently operated services and protected reader storage. Managed hosting, independent scientific review and the human pilot remain open.

## v0.4 development · 18 December 2026

[Repeated delivery checks](docs/FOLLOW_UP.md) now follow one closed roster across staggered outcome windows and reporting delays. The first complete delivery runs one registered review. Later changes suspend reliance on that result. The [staged model exercise](benchmarks/maturity/README.md) covered revenue and conversion. Both toolkits reached full accuracy.

In [eight mid-experiment takeovers](benchmarks/takeover/README.md), both toolkits detected revisions despite unchanged arm totals. Every incoming reviewer still wrote code to measure increases and decreases. Three scripts used the window length to infer units and failed when the horizons changed in a separate portability check.

The [revision investigation](docs/REVISIONS.md) now records measurement units and precision and compares changes by arm with the first review and the preceding delivery. [Fresh recipients](benchmarks/revisions/README.md) handled seven-, 14- and 28-day outcomes and verified saved evidence after exports expired. Both toolkits reached full accuracy, with shorter investigation scripts for Workbench.

[Revision resolution](docs/RESOLUTION.md) now checks an owner declaration against the registered candidates and every independent reviewer response. [Fresh analysts and archive recipients](benchmarks/resolution/README.md) got the same decisions with both toolkits using fewer lines for the Workbench resolution. The register is externally controlled. A resolution applies only to its checkpoint and cannot change history or approve rollout.

[Evidence collection](docs/EVIDENCE.md) recomputes the named source export by account before signing and checks submissions against independently retained receipts. Objections survive until explicitly answered by their authors in an eligible round. [Twelve simulated reviewers](benchmarks/evidence/README.md) correctly distinguished verified holds from unverifiable packets with both toolkits. Key enrollment and register currency still depend on external custody. Independent validation of maturity assumptions remains open. Sequential monitoring, open enrollment and automatic reanalysis remain outside the supported design.

## Release direction · 17 December 2026

The first product is a local review of a single prespecified outcome in a fixed-horizon randomised experiment. The primary user is a data scientist who needs a colleague to reproduce the estimate, see the uncertainty and understand why a result might be withheld. The v0.3 alpha includes a Python API, a CSV command, static HTML and replayable JSON. The development build embeds receipts by default for complete, reconciled registered reviews. [Start with the worked example](examples/experiment_review.ipynb).

### Release criteria

| Stage | Required evidence | Current position |
|---|---|---|
| Local alpha | Synthetic end-to-end runs, independent numerical checks, failed-rerun and stale-data tests, offline replay from the installed wheel | [v0.2.0a1](https://github.com/ryancburke/ds-workbench/tree/v0.2.0a1) tagged after local and hosted checks. See [validation](docs/VALIDATION.md). |
| Registered review | Freeze a design and log, reconcile participant IDs and arms before estimation, reproduce results independently and withhold unsupported decisions. | v0.3.0a1 matched the two existing 36-case R references. [Calibration](docs/SCIENTIFIC_VALIDATION.md) exposed two unsafe designs and required additional withholding. |
| Every version tag | Run two models through matched Workbench and ordinary Python tasks. Exchange their analyses in fresh sessions. Require correct decisions, replay, diagnosis of revisions and explicit limits when archives are missing. | [Prospective alpha results](docs/PROSPECTIVE_HANDOFFS.md) cover eight author sessions and 14 handoffs including expired archives. [Check both before tagging](benchmarks/handoffs/README.md). Tag CI checks the committed evidence again. |
| Supervised pilot | Freeze analysis plans and independently reviewed reference outputs for at least 20 held-out experiments. Include null, sparse, skewed and broken assignments. Resolve every incorrect direction, invalid interval and missed blocker before proceeding. | Pending [independent reviewer](benchmarks/validation_v03/REVIEWER.md) with a fresh holdout. Use synthetic inputs first. |
| Team use | Verify notebook ergonomics with at least five practitioners. Measure time to a correct review against their existing process, successful independent replay and reasons for overrides. Require a reproducible report for every completed case. | [Model pilot](docs/MODEL_USABILITY.md) completed. [Individual usability](examples/usability/FACILITATOR.md) and [paired human handoffs](examples/handoff_pilot/README.md) pending. |
| Managed deployment | Isolated user identities, access-control and retention tests, provider and data classification review, tenant-safe storage, incident response, dependency verification and rollback rehearsal. | Pending. Local files and the Dash app remain single-machine tools. |

**Product priorities.** Validate the narrow workflow before expanding the estimator set. The next gate is a blinded evaluation with a separate reviewer. Freeze at least 20 additional cases and reference answers under separate control before accessing product results. Compare every estimate, interval, direction and blocker. Track analyst time, overrides and independent replay failures. Resolve discrepancies before a supervised pilot. Then address paired and clustered assignment, sequential monitoring, multiple outcomes and equivalence testing separately, each with its own design contract and calibration suite. Keep recommendations and optimisation on hold until the review workflow earns repeat use.

**Decisions for this alpha.** Statistical estimates and decision statements are computed locally. An assistant can surface questions or propose exploratory work. It cannot certify the primary estimate. Unknown assignments, unresolved evidence or a failed check must never produce a positive decision conclusion.

## Earlier capabilities and milestones

The inventory below describes historical feature coverage in the repository. Benchmark cases and simulations establish implementation coverage only. They do not establish production readiness.

| Archetype | Status | Evidence |
|---|---|---|
| Binary classification (churn, fraud, attrition, conversion) | **Covered, tested** | 5 datasets; leakage, FE and model-selection cases, including disguised leakage and precision cases |
| Data quality, joins, EDA on tables | **Covered, tested** | 7 DQ cases incl. hidden missing values, sentinels, future dates; join and EDA lightly tested |
| Training-result review | **Covered, tested** | 4 experiment-tracker cases incl. a no-false-alarm case |
| Regression | Weakly tested | one case (sales forecasting) |
| Time-series forecasting, multiclass, clustering, anomaly detection | Advertised by the model selector, **untested** | no benchmark cases |
| Question → framing → data discovery → verification → plan | **Built (M0–M4), tested** | 12 framing cases, 5 scout cases with a keyword-search baseline, deterministic verification and planner tests; live end-to-end runs on a synthetic catalog |
| Causal inference: A/B tests, observational, difference-in-differences | **Covered, tested** | 7 cases with known true effects (SRM, bad control, confounding, underpowered, clean, DiD rollout, DiD pre-trend trap); Workbench section; simulation scenario |
| Recommendation and ranking | Not covered | Phase 2 |
| Optimisation (pricing, scheduling, allocation) | Not covered | Phase 3 |
| Text, images, geospatial | Not covered | not planned |

Known limits:
- **All benchmark data is synthetic.** The suite measures whether skills find problems we
  planted, not problems in your tables. The Data Scout's synthetic cases prove its guardrails,
  not its usefulness on a real catalog: that is what the pilot is for.
- **Most cases score 100 for every model tried**, so the suite catches regressions but can't
  yet separate good models from great ones (issue #4).

## Investigation workflow history

### From question to decision
An investigation workflow on top of the existing skills, so a data scientist gets help with
*which* data and *which* analysis, and an honest answer about whether the evidence supports
the decision. Architecture (agreed 21 Oct 2026): a **deterministic controller** with
structured model calls at the judgment points; the only agent loop is the Data Scout's
catalog search, bounded and read-only. Code enforces the rules; people make the calls that
carry responsibility. Notebook first; the Workbench and Sessions pages are the view.

| Milestone | What | Status |
|---|---|---|
| M0 | Approved-model routing (`ANTHROPIC_PROVIDER`), declared required checks, failed checks never dropped, quoted SQL names | shipped (#38) |
| M1 | **Problem Framer**: question → ProblemSpec (decision vs questions, typed, assumptions, gaps, answerability, assignment) | shipped (#39) |
| M2 | **Data Scout**: catalog interface, synthetic catalog, metadata-only shortlist; no invented tables, columns or joins | shipped (#40) |
| M3 | **Verification**: the tables a person selects, checked as aggregates (freshness, fill, join match and cardinality, causal timing) | shipped (#41) |
| M4 | **Planner**: steps per question type, method choice, analysis-table recipe and contract, `run_next` | shipped (#42) |
| M5 | **Decision synthesis**: decision readiness computed in code (separate from analytical readiness), a cited narrative, optional cost/ROI | shipped (#44) |
| M6 | **Unity Catalog adapter + pilot harness**: the catalog interface over Unity Catalog (read-only, allow-listed, service principal), contract-tested against the synthetic catalog; blinded Scout-vs-search pilot scoring | shipped (#45) |

Decisions taken: an organisation-approved Anthropic model (the client route is a setting);
pilot access through a read-only service principal on an allow-listed sandbox first, moving
to on-behalf-of-user before wider rollout; notebook first; cost and ROI inputs optional;
lineage optional; confirming the spec recommended, not required (`REQUIRE_CONFIRMED_SPEC`).

**Enterprise pilot.** The public repo stays organisation-agnostic: the adapter is generic, and
company vocabulary, allow-lists and caps live in private configuration. Evaluation: 15–25 real
past questions where data scientists know the right tables; compare the Scout with plain
catalog search for the same terms (recall@5, expert-rated relevance and suitability notes,
time to a shortlist, confident-but-wrong claims), rated blind.

The catalog pilot requires approval for the questions, data handling and identity model. Keep the blind relevance exercise separate from experiment validation. Preserve the baseline on Scout failures and report unrated tables and unknown costs explicitly.

### Phase 1 — Causal inference (shipped)
A `causal_inference` skill for randomised experiments (A/B tests) and observational data. It
leads with a verdict (VALID / CAUTION / NOT IDENTIFIED), then the estimate.
- **Computed in code:** sample-ratio mismatch, covariate balance and propensity overlap, power
  and minimum detectable effect, effect estimates with confidence intervals (difference in
  means, regression adjustment, CUPED, inverse propensity weighting).
- **The model's job:** choose the identification strategy, critique assumptions, and spot bad
  controls (covariates measured after treatment, the causal cousin of target leakage).
- **Benchmarks:** synthetic data with a known true effect, so estimates are graded exactly:
  sample-ratio mismatch, confounding, a bad control, an underpowered test, a clean test.
- **Shipped:** `causal_inference.analyze()` (A/B and observational, with an E-value for
  sensitivity to unmeasured confounding) and `causal_inference.did()` (difference-in-differences
  with an event study and pre-trend test); a Workbench section with an event-study chart; the
  "Did the Launch Work?" simulation scenario. 7 benchmark cases, all passing live.
- **Next:** reconcile repeated runs of the same experiment (asked for by the simulation judge),
  staggered rollouts (units adopting at different times), and doubly robust estimation.

### Phase 2 — Recommenders
A skill for interaction logs (user, item, time, rating or click). Computes sparsity, long-tail
share, cold-start share and a popularity baseline; recommends an approach (popularity → Spark
ALS → richer models) and a time-based evaluation protocol (recall@k, NDCG@k, coverage). The
trap it guards against: random splits that leak future interactions into training.

### Phase 3 — Optimisation
A skill that turns a problem description and data tables into a structured formulation
(variables, objective, constraints) that **our code** solves with an open-source solver
(HiGHS via SciPy), then reports feasibility, binding constraints and sensitivity. The model
never runs code. Benchmarks use small problems with known optima. Links to the other skills
through "predict, then optimise".

### Cost visibility
- **Shipped:** a usage ledger for every call (user, skill, run, model, tokens, latency, outcome,
  estimated cost; no content), a Costs page (by day, skill, user, model; cost per successful
  run; spend on failures), and a Delta export for the platform team.
- **Next:** reconcile the estimates with the Anthropic Usage & Cost Admin API; budgets and
  alerts per team or skill; write directly to Delta from the deployed app.

### Cross-cutting
- **Real-data pilot:** run the notebook flow on one or two real Databricks tables with a data
  scientist on a live question. The highest-value next step for trust in the tool.
- **Probe the untested archetypes:** one benchmark case each for forecasting (random-split
  leakage on time-ordered data), multiclass, clustering and anomaly detection.
- **Discriminating benchmarks:** cases where informed models disagree, e.g. ambiguous leakage
  timing or quality issues that need domain knowledge.
- **Cleanup:** remove the standalone pages' copies of the Workbench renderers.

### Open questions that shape the designs
1. Causal: answered — both randomised tests and non-randomised launches.
2. Recommenders: implicit (clicks, views) or explicit (ratings) feedback, and at what scale?
3. Optimisation: which problems (scheduling, pricing, allocation, routing), and is there a
   solver already in use?
