# Independent custody trial fixed before first use

Use the merged 0.4.0.dev3 build from [#62](https://github.com/ryancburke/ds-workbench/pull/62) at `1ae0b8e8b1684338312470406ddcd37b2b855acf`. The installed wheel SHA-256 is `876388cc90d82a0be44debaeea14ab40a4218bef696080de5b6a910f26e467ad`. Use CPython 3.12.12, pandas 3.0.6, NumPy 2.5.4, SciPy 1.18.0, cryptography 50.0.2 and a separate ordinary Python environment without Workbench. Keep product code and the human pilot fixed.

## Teams and custody

Run two matched four-person teams in fresh model contexts, one role each, no history from this project. N uses ordinary Python and S uses Workbench. Each has a billing owner and operations reviewer on GPT-6.3 Astra plus an audit reviewer and custodian on GPT-6.2 Astra. Four new recipients see both teams' actual histories after exports expire, with no tool labels, code or team contact. Each model gets one recipient per toolkit. Use the same common helpers from [the earlier trial](../evidence/support.py), including raw CSV mapping, Ed25519 verification and a single-round policy. Provide the common instructions, policy, role and toolkit cards.

Each live persona inspects its own first-round deliveries, implements the role and previews inputs up to the signing boundary. After code inspection the operator runs each submitted program with its own process-held signing key. Enrollment is simulated before first use. Neither the operator nor other signers receive private key bytes. Only the owner sees CSVs. The reviewers see separate reconciliation signals and the owner's direct receipt, never each other's current vote. Each submitter signs and separately lodges a receipt. The operator routes messages, can interrupt the packet path and keeps the intake and current register outside the packet. Only the custodian may publish with a matching predecessor. No supplied signatures. Preserve the request for a lost submission and restore the original signed bytes by exact receipt before closure. Ask the original reviewer to return the first lost item from their sent records. Exercise a stale competing publication after success.

## Prospective challenges

The [design](design.py) fixes both teams' six synthetic billing cases, private checks, 11 damaged deliveries per team, three rounds and exact expected decisions. Use [the existing generator](../evidence/cases.py) with these new case identifiers, 400 accounts, seven or 28 days, two exports with the same arm totals but different mappings. Require a reply to the specific receipt even after later unanimous agreement. Include a correction, a late objection, an abstention, an unresolved minority objection, a blocked attempt at reconciliation and a restricted result. Keep second and third rounds unseen until programs freeze. These are automatic transfers. Do not treat them as new model sessions.

Cold recipients verify 36 genuine histories from the two teams and 16 bad deliveries. The last two controls roll back both the packet and the trusted register to a matching old agreement. Score them separately to show the external trust boundary. Equal access to both teams measures interoperability. No inference about human speed or comparative superiority.

## Measures

1. Preserve all first submissions, checksums, returned items, separate channel events and explanations. Count each role's authentic outputs, damaged deliveries refused **before signing**, exact recoveries, duplicate or unsafe publication and successful readbacks. Log any failed live attempt. Withhold on failure. Permit one documented correction by the original participant to unblock dependent roles and report it separately. Never silently replace a failed case.
2. Verify actual submitted signatures, registration and publication against the independent decision table. Use exact canonical JSON for summaries and cold output. Report false returns, unnecessary refusals and acceptance of bad evidence separately. Manually check the code, notes, channel use and role boundaries. Count nonblank submitted program lines per role including copied code. Inventory checks and model boilerplate affect this measure.
3. Reconcile archived records without executing submitted programs in the audit or CI. Use independent scoring plus installed Workbench replay of both teams' actual histories. Preserve the study separately from human materials. Distinct local interpreters and instructions in one workspace do not simulate independent administrators, hardware security, verified real identities or a durable multi-user log.

## Input commitments

* Prepared requests, plans and synthetic files, using the [tree manifest](../maturity/cases.py) before first use · `105764bc62488fff26b1fb9e218784a139a1b96b897129c834025710a04efc5e`
* Eight enrolled public keys in keys.json, using canonical JSON SHA-256 · `e48f5784b7eed0edba6e9fe8774d0818f8d08eb5cd27b81bccf762fade8463c6`

Subsequent packets depend on the actual upstream signed answers. Archive their commitments at issue and re-create them from source records.
