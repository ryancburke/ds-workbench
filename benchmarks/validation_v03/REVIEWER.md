# Independent reviewer handoff · v0.3.0.dev2

## Separate roles for the next gate

**Reviewer** — An experimentation statistician outside the implementation effort controls the inputs, reference calculations and timestamped answer record. **Operator** — Another person runs the frozen package on the inputs alone. Keep both sets of records under separate control until scoring. No real data or external services are needed.

1. Choose at least 20 additional unseen synthetic experiments. Use fresh distributions and data generation. Include null and non-null effects, sparse outcomes, ties, high offsets, asymmetric allocation, heavy tails, broken logs and malformed inputs. Challenge both sides of the support boundaries. Include cases expected to be needlessly withheld. The public development seeds are examples only.
2. Before seeing Workbench results, record the release digest, case IDs, estimands, exact outcomes, exclusions, reference methods, tolerances and stop rules. Have the reviewer verify their calculations separately. The supplied R code covers the original numerical comparison. It predates the new scope restrictions. Independently determine the expected disposition for each additional case using the current protocol, including `sparse_unequal_allocation` and `skew_unequal_allocation`. Preserve the unrestricted estimates separately and flag any questionable policy.
3. Save the input bundle and answer key in a dated, independently controlled location. Give the operator only the inputs, checksums and method contract. Keep private data, credentials and identifying records out of this process.
4. The operator runs `run_candidate.py` with the installed wheel and records the SHA-256 manifest of all reports in a second dated location before the answer key is opened. Recompute the manifest at scoring. Reject changes or missing records.
5. The reviewer scores the files and reviews exceptions, including every invalid-input error reason. Require correct direction, status, threshold and withholding, all required reports reproduced, and absolute numerical errors at most 1e-10. No missed blockers. Investigate every discrepancy before using a new holdout. Retain the initial failures and a record of the reviewer’s disposition.

## File contract

Supply four CSV files. Keep fields as text where needed to preserve leading zeroes. Case IDs must be unique alphanumeric strings in design.csv. Every file uses the same case IDs. The runner is intended for synthetic, fixed-horizon two-arm cases only.

| File | Columns |
|---|---|
| design.csv | id, kind, control, treated, units, share, minimum |
| original.csv | id, unit, arm |
| current.csv | id, unit, arm |
| outcomes.csv | id, unit, arm, metric |

Use kind `continuous` or `binary`, a positive minimum improvement, an independently frozen two-column original log per case, and the same log re-exported at review as current.csv. The metric is a 28-day outcome with blank for missing. Use the same primary contrast in every reference calculation. Invalid registrations are outside this runner's scope. Test them separately.

For `score.py`, use the header from the included R script. A withheld numerical review has status `not_identified`, the blocker name, blank effect, SE, limits, p, direction and action. Preserve the allocation p-value when the assignment log could be reconciled. A caution keeps its estimate with no direction or action. Invalid inputs have status `invalid`. Never classify an unexpected exception as success. The automated comparison is followed by line-by-line human review.

## Rehearse on public development cases

Use CPython 3.12 with the matching package installed and base R. Choose a new directory each time. Run from the directory containing these scripts. In a live evaluation separate the commands by role and withhold the reference until the candidate reports are locked.

```bash
python3 cases.py example-input 901787
(cd example-input && Rscript --vanilla ../reference.R)
mv example-input/reference.csv example-key.csv
python3 run_candidate.py example-input example-reports
python3 -c 'from pathlib import Path; from score import digest_reports; print(digest_reports(Path("example-reports")))'
python3 score.py example-key.csv example-reports
```

The development comparison used R 4.6.0 via [WebR](https://docs.r-wasm.org/webr/latest/downloading.html). Native R versions can differ in last-place output or file formatting. Review numeric values and preserve the original file hashes. From the repository root the fast regression check is `.venv/bin/python -m pytest -ra tests/test_scientific_validation.py`. For the complete fresh simulations run `.venv/bin/python benchmarks/validation_v03/repeat.py 77201`. The script `calibration.py` describes the original, unrestricted baseline and needs the original installed f597e4d wheel, outside its checkout.

## Sign-off record

Record the reviewer and operator, dates, exact wheel digest, input digest, answer digest, report digest, complete comparison results, observed omissions, disputed exclusions, independently checked methods, limitations, and a reasoned decision to stop or advance. Store the signed record with the reviewer. Nothing here constitutes sign-off.
