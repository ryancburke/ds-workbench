# Read an inherited report offline

[Open the reader file on GitHub](../ds_workbench/reader.html), choose **Download raw file**, then double-click the saved HTML in a current desktop browser. Try **Explore a sample report** first. No account, installed package, local server or notebook is required. If the Workbench package is installed, `ds-reader` opens the same file. `ds-reader --save reader.html` saves a standalone copy to a new file.

**Use a reader you obtained from a trusted source.** Keep the sender’s handoff to one JSON data file. Never enter protected records into a page or program supplied by an untrusted sender.

## What to open

1. Choose or drop the registered review JSON. Check the experiment, outcome, snapshot, direction of comparison and window.
2. Read the estimate and 95% interval against the registered minimum. Check any hold or analyst override before interpreting the numbers. **Unverified** means the file passed its internal checks but lacks independent confirmation.
3. Get the two-column assignment CSV, `plan.json` and `receipt.sha256` **independently** of the report. Choose them together or separately with **Choose records**. The first is the full original assignment log. The other two come from the protected records directory used by [the notebook workflow](NOTEBOOK.md).
4. The first view shows each record beside its status. Confirm all three match. A discrepancy means stop and recover the original records. An override or earlier hold remains effective even if every file matches.
5. Expand **Arm counts & calculations** for the arm counts, means and intermediate values. Use **Full precision** for the original numbers. Check **Assumptions, design & fingerprints** before copying the **Reviewer’s note**. The reader shows the original units. The headline for a binary outcome uses percentage points.

The reader checks SHA-256 digests of the registered plan, saved report, receipt and sorted assignment mapping. A report can be internally consistent and still be the wrong report. Matching the supplied records cannot prove who controlled them, the quality of the original data, randomization or complete follow-up. No outcome rows are required or replayed.

## What does the calculation check cover?

For eligible continuous reports the reader uses the saved arm sizes, means, rounding corrections and variances to recalculate the difference, standard error, degrees of freedom and both 95% Welch limits. **Arm counts & calculations** shows a fresh t multiplier alongside the one implied by the saved limits. The p-value and binary interval are saved values. For exact aggregate replay use [the Python check](INSPECTION.md) with the original environment. A blocked review stays blocked.

The browser integrates the Student t density numerically and finds the 97.5th percentile by bisection. This fixed calculation requires at least two degrees of freedom. Each limit must agree to within 2 × 10⁻⁹ standard errors plus a floating-point allowance of 64 machine epsilons times the absolute effect. A mismatch stops the review. Calculations use the original saved bounds for subsequent threshold comparisons. Recalculation cannot authenticate the report or its input data.

For a matched, unblocked monetary review with retained summaries, compare two **known fixed fees** and a separate net floor. Each fee must apply once per assigned treated unit, including non-buyers. Enter fees in the same units as gross outcomes before costs. The reader subtracts each from the estimate and both limits. It compares each unrounded lower limit with the net floor. It also checks the largest qualifying nonnegative fee in steps of 0.01 and the next step up. The ceiling is omitted for very large amounts. This separate scenario does not change the report or authorize rollout.

The table lines up the saved gross result, original net and revised net. **Low − floor** measures the distance between the lower limit and that row’s requirement. Read the sign even when the values round to the same cent. A missed gross minimum stays visible when net passes. The fee ceiling applies only to the net requirement. Neither arithmetic nor the absence of a recorded hold grants rollout approval. Changing the evidence clears both the inputs and the comparison.

## Files and privacy

- Use the original sorted, unedited fixed-horizon v1 JSON from Workbench. A reserialized report may change numeric types or field order. The reader rejects unsupported encodings. Exploratory analyses and standalone plans are outside its scope.
- Supply UTF-8 files. Reports and plans are limited to 2 MiB each, the receipt to 1 KiB and the assignment CSV to 32 MiB. The CSV must contain only the original unit and treatment headers. IDs such as `001` and `NA` stay intact. If an integer exceeds the browser’s safe integer range, use the original typed ledger in Python. Notebook integer IDs are tried only if exact text matching fails and every ID is a lossless integer.
- The independent plan file is the protected notebook wrapper with its digest. For a CLI-only protocol and separately recorded digest use [the command line](../README.md#run-a-first-review) for the full check.
- Files stay local. Select **Close report** to clear the view. Selecting new evidence clears fee inputs. Reopen files to check for later changes. Printed reports and copied notes are separate artifacts. Check free text and small groups before sharing. Obtain the original JSON and protected records to verify any claim in a note.
