# Resolve a disputed export

A billing correction moved revenue between accounts. Both arm totals are unchanged. Finance offers two plausible files. Which version did the owner reconcile, did independent reviewers accept that exact declaration, and can the original analysis still be used?

```bash
.venv/bin/python examples/resolve_revision.py --out dist/billing
```

Open the HTML files in that folder. Each is a separate possible ending using synthetic data. The first five assume the adjusted file is the latest delivery. The last assumes a later delivery has restored the original values.

| File | Evidence | Next action |
|---|---|---|
| conflict | Two current owner declarations | Reconcile the competing versions with the owner. |
| incomplete | A ticket was lost after the panel voted | Recover the provenance and check each vote against that exact record. |
| dissent | One reviewer objects | Keep the hold and address the objection. |
| redeliver | Everyone supports the original but the latest delivery differs | Record the agreed version through the normal delivery process. Open a new case at the resulting checkpoint. |
| correction | Everyone supports a correction in the latest delivery | Retire the original result. Arrange a separately reviewed analysis of the corrected data. |
| restoration | The original mapping is back, its verdict was valid and the panel agrees | Return to the original review with all its limits. |

## Decide who controls the record

For a fixed set of exports and reviewers, [collect signed rounds](EVIDENCE.md) to carry objections forward, compare original source files and reconcile individual submissions with a separate register. Use this signed history for subsequent rounds. The single-round function below cannot detect evidence omitted before registration.

This local workflow implements a conservative rule for a measured v2 follow-up with a [verified investigation](REVISIONS.md) and a revision hold. A source owner declares one version. A separate analyst and at least two distinct independent reviewers are named before votes. Every named reviewer must accept. No majority, override or silent removal of a dissenter is supported.

Use a separately controlled, dated register for the source declarations, identities, decisions, reasons and latest digests. Check the people, their independence, the explanation, the actual upstream release, units and cutoff outside Workbench. A digest only checks agreement with registered bytes or canonical JSON. Workbench has no identity service, trusted clock or access to the register. Someone controlling both an artifact and its expected digest can replace both. If the record is incomplete or its currency is uncertain, retain the hold.

## 1. Freeze the proposed versions

Use original text for identifiers and exact decimals. Validate every proposed export against the timed roster. A bad roster stops the request. Each entry records completeness and the same order-independent account-to-outcome digest used in investigation. The original, previous and current exports can be candidates. File names, totals and timestamps alone never settle the dispute.

```python
from ds_workbench import prepare_resolution, protocol_digest, resolve_revision, verify_resolution

request = prepare_resolution(
    {"ledger": original, "adjustment": revised}, assignments=log,
    plan=plan, plan_sha256=plan_pin, checkpoint=latest, checkpoint_sha256=head,
    investigation=finding, investigation_sha256=finding_pin,
    analyst="science", owner="billing", reviewers=["audit", "operations"],
    opened_at="2026-03-20T14:00:00Z",
)
request_pin = protocol_digest(request)  # Register at issuance, before accepting any decisions.
```

Identifiers for people, exports, versions and tickets use 1–80 lowercase ASCII letters, digits, dots, underscores or hyphens, beginning with a letter or digit. Use pseudonymous references. Keep identifiers, rationales and source data in controlled storage. All timestamps include seconds and an explicit offset. Changing the panel, candidates or checkpoint requires a new request and fresh decisions.

## 2. Obtain the complete register

The example's `correction-evidence.json` shows the exact JSON shape. The issuing custodian retains `protocol_digest(evidence)` independently when closing the record. A recipient must retrieve that pin separately.

* **Envelope.** Include `request_sha256`, `closed_at`, `sources` and `reviews`. Use lists for the last two fields. Include all live declarations and responses. Zero or multiple declarations stop evaluation before panel votes can select a winner.
* **Declaration.** Supply the exact `request_sha256`, `owner`, `version`, `ticket`, `reason`, `export` label, `outcomes_sha256`, `complete_through` and `issued_at`. Verify the named mapping using the owner's source. Its outcomes must be complete. Its cutoff must cover the checkpoint cutoff and cannot postdate issuance. Issue the declaration at or after opening the case.
* **Each review.** Supply `reviewer`, `source_sha256` computed as `protocol_digest(declaration)`, `decision` (accept, object or abstain), `reason` and `reviewed_at`. Use a nonblank single-line explanation. Review after issuance and before closure, including the endpoints. Edits to the declaration invalidate prior votes. A duplicate response, unknown reviewer, missing vote or dissent blocks agreement.

Preserve prior rounds and disagreements in the external register. To revisit a dispute, document how it was addressed, open a fresh request with a new opening time and collect new decisions. Never filter a register to manufacture a unanimous round. Workbench cannot detect omissions made before registration.

## 3. Record what follows

```python
decision = resolve_revision(request, request_sha256=request_pin, checkpoint_sha256=head,
                            evidence=evidence, evidence_sha256=evidence_pin)
print(decision)
# Retain decision["resolution_sha256"] independently when saving the JSON.
restored = verify_resolution(saved, checkpoint_sha256=head, request_sha256=request_pin,
                             evidence_sha256=evidence_pin, resolution_sha256=decision_pin)
```

Display `decision` in a notebook or use `str(decision)` to get its plain-text summary. For automation, read `decision["action"]`, `decision["issues"]` and `decision["selected"]`. The JSON stores structured fields. After loading it, verify the record to recover the formatted display.

A held decision has issues and no selected export. Agreement establishes the panel's selected mapping for this case. Read the separate action. A mismatch to the latest mapping requires `record_delivery`. A confirmed correction already present requires `replace_analysis`. Confirming the original with an adverse or uncertain verdict yields `keep_limitations`. Only a valid original with matching confirmed and current mappings yields `resume_review`. Retrieve and verify the actual original review before using it. No action approves rollout, estimates an effect or rewrites a checkpoint. Existing revision flags remain in the history. Check the latest external register again after each delivery or new objection.

The request and evidence suffice to recompute the disposition after CSV expiry. The saved resolution and four independent pins suffice to check the archived outcome. Neither can recover lost rows. The [example](../examples/resolve_revision.py) simulates all roles and keeps the pins next to the files for teaching only.

## Command line

From the generated example directory, set the shell variables using the corresponding entries in `dissent-pins.json`. Use an independent register in real use. The three commands use fresh output paths.

```bash
ds-follow-up prepare-resolution --plan plan.json --plan-sha256 "$plan_pin" --assignments log.csv \
  --checkpoint adjusted.json --checkpoint-sha256 "$head" --investigation adjusted-investigation.json \
  --investigation-sha256 "$finding_pin" --analyst science --owner billing --reviewer audit --reviewer operations \
  --opened-at 2026-03-20T14:00:00Z --export ledger first.csv --export adjustment adjusted.csv --json request.json
ds-follow-up resolve request.json --evidence dissent-evidence.json --checkpoint-sha256 "$head" \
  --request-sha256 "$request_pin" --evidence-sha256 "$evidence_pin" --json decision.json --html decision.html
ds-follow-up verify-resolution decision.json --checkpoint-sha256 "$head" --request-sha256 "$request_pin" \
  --evidence-sha256 "$evidence_pin" --resolution-sha256 "$decision_pin"
```

Preparation prints the request digest. Resolution prints its own digest and exits 1 for every action needing attention, including the deliberate dissent above. Exit 0 indicates return to the original review. Verification exits 0 on a match even for held decisions. Invalid input, mismatched pins or an output error return 2.
