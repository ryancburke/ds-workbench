"""Small, read-only screens for pandas notebooks. No model, registration or assignment log."""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import inspection
from .core.joins import join_stats
from .core.leakage import leakage_profile
from .core.quality import build_profile
from .notebook_view import Card


class DataCheck:
    """Inspect .findings for next steps, .table for all metrics and .explain() for rules.

    These are diagnostics, not a training or release decision. Recheck after edits.
    """

    def __init__(self, label, title, detail, action, findings, table, steps):
        self.findings = pd.DataFrame(findings, columns=["where", "observation", "next_step"])
        self.table = table
        self._steps = inspection._table(steps)
        self._card = Card(label, title, detail, action, caution=bool(findings))

    def _as_example(self, code):
        self._card.label = "Synthetic example · " + self._card.label
        self._card.code = self.code = code
        return self

    def explain(self) -> pd.DataFrame:
        """Return the quantities and rules behind this screen."""
        return self._steps.copy()

    def __bool__(self):
        raise ValueError("These are diagnostics. Inspect .findings and .table before deciding.")

    def _preview(self):
        data = self.table if self.findings.empty else self.findings
        more = f"Showing 6 of {len(data):,}. " if len(data) > 6 else ""
        return data.head(6), more + "Use .findings for next steps, .table for all metrics and .explain() for rules."

    def __repr__(self):
        data, note = self._preview()
        return f"{self._card}\n{data.to_string(index=self.findings.empty)}\n{note}"

    def _repr_html_(self):
        data, note = self._preview()
        return (self._card._repr_html_()
                + '<div style="overflow:auto;margin:8px 0">'
                + data.to_html(escape=True, border=0, index=self.findings.empty)
                + f'</div><small>{note}</small>' + inspection.details(self.explain()))


def _frame(df):
    if not isinstance(df, pd.DataFrame):
        raise TypeError("Pass a pandas DataFrame.")
    if not df.columns.is_unique or df.columns.nlevels != 1:
        raise ValueError("Use unique, single-level column names. Check the join suffixes.")


def _keys(on):
    if isinstance(on, str):
        return [on]
    if not isinstance(on, (tuple, list)) or not on or len(set(on)) != len(on):
        raise ValueError("Use a column name or a nonempty list of distinct column names.")
    return list(on)


def check_quality(df: pd.DataFrame, *, key=None) -> DataCheck:
    """Scan all rows for missing, repeated and unusual values, without modifying df.

        ds.check_quality(df)
        df.pipe(ds.check_quality, key=["account", "day"]).findings

    Optional key names the column(s) expected to identify a row uniquely.
    The index is ignored. Use reset_index() first to check an index as a key.
    """
    profile = build_profile(df)
    repeated = profile["duplicate_rows"]
    findings, rows = [], []
    steps = [("rows", len(df), "All supplied rows, including duplicates"),
             ("duplicate_rows", repeated, "Repeated rows beyond the first, ignoring the index"),
             ("outlier_fence", 3, "Outside Q1 − 3 × IQR or Q3 + 3 × IQR, using finite values"),
             ("missing_pct", "%", "Null count divided by all rows, excluding text placeholders")]
    if key is not None:
        keys = _keys(key)
        missing = [k for k in keys if k not in df]
        if missing:
            raise ValueError(f"Key columns missing from the table: {missing}")
        subset = df[keys]
        empty = subset.isna().any(axis=1)
        repeats = int(subset.loc[~empty].duplicated().sum())
        label = ", ".join(map(str, keys))
        steps.extend([("missing_key_rows", int(empty.sum()), "At least one key field is null"),
                      ("duplicate_keys", repeats, "Extra rows with the same complete key")])
        if empty.any():
            findings.append((label, f"Incomplete keys · {empty.sum():,}", "Check the source identifiers before joining."))
        if repeats:
            findings.append((label, f"Extra rows for repeated keys · {repeats:,}", "Confirm what one row should represent."))
    if repeated:
        findings.append(("Table", f"Duplicate rows · {repeated:,}", "Check for repeated loads before dropping rows."))

    for name, info in profile["columns"].items():
        stats = info.get("stats", {})
        row = dict(column=name, dtype=info["dtype"], missing=info["null_count"],
                   missing_pct=info["null_pct"], distinct=info["unique_count"],
                   placeholders=info.get("placeholder_count", 0), infinite=info.get("nonfinite_count", 0),
                   padded=info.get("whitespace_padded_count", 0), case_variants=info.get("case_variants", 0),
                   outliers=stats.get("outlier_count"), outlier_pct=stats.get("outlier_pct"),
                   future_dates=info.get("date_range", {}).get("future_count"))
        rows.append(row)
        for field, text, action in (
            ("missing", "Missing values", "Check the denominator. Sums skip missing values."),
            ("infinite", "Infinite values", "Check arithmetic and zero denominators."),
            ("placeholders", "Possible missing-value markers", "Confirm which strings mean missing."),
            ("padded", "Values with outer whitespace", "Check formatting before matching keys."),
            ("case_variants", "Extra spellings differing in case", "Check whether case is meaningful."),
            ("future_dates", "Dates in the future", "Check the date field and time zone."),
            ("outliers", "Values outside the 3 × IQR fences", "Inspect units and the distribution."),
        ):
            if row[field]:
                findings.append((name, f"{text} · {row[field]:,}", action))
        if row["distinct"] == 1 and len(df) > 1:
            findings.append((name, "One distinct non-null value", "Check for an unintended filter."))

    return DataCheck("Data quality", f"{len(df):,} rows · {len(rows):,} columns",
                     f"Duplicate rows {repeated:,} · Findings {len(findings):,}",
                     "Review the flagged values before cleaning." if findings else
                     "No listed issues found. Confirm the expected units and row definition.",
                     findings, pd.DataFrame(rows).set_index("column"), steps)


def check_join(left: pd.DataFrame, right: pd.DataFrame, on, how="inner", *, semantics="pandas") -> DataCheck:
    """Preview a pandas merge on shared column names without building the expanded table.

        ds.check_join(orders, customers, on="customer_id", how="left")
        left.pipe(ds.check_join, right, on=["store", "day"], semantics="sql")

    pandas matches null keys. SQL excludes them. Match percentages count each
    input row at most once, even when it produces several output rows.
    """
    _frame(left)
    _frame(right)
    keys = _keys(on)
    s = join_stats(left, right, keys, how, semantics=semantics)
    rows = []
    for side in ("left", "right"):
        n, matched = s[side + "_rows"], s["matched_" + side + "_rows"]
        rows.append(dict(side=side, rows=n, matched=matched, unmatched=n - matched,
                         match_pct=s[side + "_match_pct"], null_keys=s[side + "_key_null_rows"],
                         extra_key_rows=s[side + "_key_duplicates"]))
    findings = []
    if not s["matched_left_rows"]:
        findings.append(("Keys", "No rows match", "Check the key columns, types and formats."))
    elif rows[0]["unmatched"]:
        n = rows[0]["unmatched"]
        impact = "will be dropped" if how in ("inner", "right") else "will have no right-side match"
        findings.append(("Left", f'{n:,} {"row" if n == 1 else "rows"} {impact}',
                         "Check coverage before aggregating."))
    if s["matched_right_rows"] and rows[1]["unmatched"] and how in ("right", "outer"):
        findings.append(("Right", f'Rows without a left-side match · {rows[1]["unmatched"]:,}',
                         "Check coverage before aggregating."))
    if s["pandas_null_pairs"]:
        findings.append(("Null keys", f'{s["pandas_null_pairs"]:,} pairs match only in pandas · '
                         f'{s["pandas_result_rows"]:,} pandas rows vs {s["sql_result_rows"]:,} SQL rows',
                         "Check whether rows with missing keys should match."))
    if s["many_to_many_keys"]:
        findings.append(("Both", f'Many-to-many keys · {s["many_to_many_keys"]:,}',
                         "Check the row definition on both sides before summing."))
    elif s["extra_left_matches"]:
        findings.append(("Right", f'Extra matches for left rows · {s["extra_left_matches"]:,}',
                         "Check repeated right keys. Use validate='many_to_one' if they must be unique."))
    if how in ("right", "outer") and s["extra_right_matches"]:
        findings.append(("Left", f'Extra matches for right rows · {s["extra_right_matches"]:,}',
                         "Check repeated left keys. Use validate='one_to_many' if they must be unique."))
    label = "pandas" if semantics == "pandas" else "SQL"
    if s["pandas_null_pairs"]:
        action = "pandas matches null keys. SQL leaves them unmatched. Confirm which rule you need."
    elif not s["matched_left_rows"]:
        action = "No keys match. Check the key columns and types before merging."
    elif s["extra_left_matches"]:
        action = (f'Repeated right keys add {s["extra_left_matches"]:,} extra '
                  f'{"match" if s["extra_left_matches"] == 1 else "matches"}. '
                  'Summing left-side amounts after this join can double-count them.')
    elif how in ("right", "outer") and s["extra_right_matches"]:
        action = "Repeated left keys can inflate totals from the right table. Check them before summing."
    elif findings:
        action = "Inspect the unmatched keys before using the merged data."
    else:
        action = "Confirm the keys identify the same thing in both tables."
    # A left join can retain every row while leaving most of them unlinked.
    # Keep the coverage warning visible alongside the row-count assessment.
    verdict = "review_needed" if findings and s["verdict"] == "safe" else s["verdict"]
    return DataCheck(f"{label} {how} join · {', '.join(map(str, keys))}",
                     f'{s["result_rows"]:,} expected {"row" if s["result_rows"] == 1 else "rows"}',
                     f'{s["matched_left_rows"]:,} of {len(left):,} left rows and '
                     f'{s["matched_right_rows"]:,} of {len(right):,} right rows match.',
                     action,
                     findings, pd.DataFrame(rows).set_index("side"), [
                         ("result_rows", s["result_rows"], f"Expected output using {label} rules"),
                         ("pandas_result_rows", s["pandas_result_rows"], "Nulls match in the same key positions"),
                         ("sql_result_rows", s["sql_result_rows"], "Nulls never match"),
                         ("left_rows_dropped", s["left_rows_dropped"], "Left rows absent from the result"),
                         ("extra_left_matches", s["extra_left_matches"], "Matches beyond the first per left row"),
                         ("extra_right_matches", s["extra_right_matches"], "Matches beyond the first per right row"),
                         ("many_to_many_keys", s["many_to_many_keys"], "Matched keys repeated on both sides"),
                         ("fan_out_factor", s["fan_out_factor"] if s["matched_left_rows"] else None,
                          "Matched output pairs divided by matched left rows"),
                         ("verdict", verdict, "Review any flagged coverage gap, even if the row count is unchanged.")])


def _gap(rates):
    if rates and len(rates) == 2:
        return round(max(rates.values()) - min(rates.values()), 2)


def check_leakage(df: pd.DataFrame, target: str) -> DataCheck:
    """Screen for target proxies locally. Review flagged features against the actual prediction time.

        ds.check_leakage(train, target="churned")
        train.pipe(ds.check_leakage, "revenue").table

    Binary targets support AUC, class-specific missing/zero rates and category
    checks. Other numeric targets use absolute correlation. No rows are sent
    anywhere. This screen cannot establish feature timing or rule out leakage.
    """
    _frame(df)
    if target not in df:
        raise ValueError(f"Target column {target!r} is missing. Supply target= with a column name.")
    if len(df.columns) < 2:
        raise ValueError("Include at least one feature alongside the target.")
    known = df[target].notna()
    # Ignore unlabeled rows for every statistic and align by position even for a repeated index.
    data = df.loc[known].reset_index(drop=True)
    y = data[target]
    try:
        levels = y.nunique()
    except TypeError as exc:
        raise TypeError("Use scalar target values. Flatten nested labels before checking leakage.") from exc
    binary = levels == 2
    if levels < 2:
        raise ValueError("Provide at least two distinct non-missing target values.")
    if binary and len(set(map(str, y.unique()))) != 2:
        raise ValueError("Normalize target labels that have different types but the same text.")
    if not binary and not pd.api.types.is_numeric_dtype(y):
        raise ValueError("Use a binary or numeric target. For multiclass labels, check one class at a time.")
    for name in data:
        if pd.api.types.is_complex_dtype(data[name]):
            raise ValueError(f"Use real-valued data for {name!r}.")
        if pd.api.types.is_numeric_dtype(data[name]) and np.isinf(data[name].dropna().astype(float)).any():
            raise ValueError(f"Check infinite values in {name!r} before screening for leakage.")
    try:
        features = leakage_profile(data, target)["features"]
    except TypeError as exc:
        raise TypeError("Use scalar feature values. Flatten nested columns before checking leakage.") from exc

    findings, rows = [], []
    for name, info in features.items():
        auc = info.get("single_feature_auc")
        corr = info.get("correlation_with_target")
        null_gap = _gap(info.get("conditional_null_pct"))
        zero_gap = _gap(info.get("zero_pct_by_class"))
        pure = len(info.get("single_class_values", {}))
        # Catch literal copies even when there are too few examples for an AUC.
        x = data[name]
        same = info["unique_count"] == levels and x.notna().all() and x.astype(object).equals(y.astype(object))
        signals = []
        if same:
            signals.append("Identical to target")
        elif auc is not None and auc >= .97:
            signals.append(f"AUC {auc:.4f}")
        elif corr is not None and corr >= .97:
            signals.append(f"Absolute correlation {corr:.4f}")
        if pure:
            signals.append(f"Categories seen in one class only · {pure}")
        for label, gap in (("Missing rate", null_gap), ("Zero rate", zero_gap)):
            if gap is not None and gap >= 40:
                signals.append(f"{label} differs by {gap:g} percentage points")
        if signals:
            findings.append((name, " · ".join(signals), "Verify this field existed before the prediction."))
        scored = bool(signals) or auc is not None or corr is not None
        rows.append(dict(feature=name, status="review" if signals else "scored" if scored else "unscored",
                         auc=auc, abs_correlation=corr, single_class_categories=pure,
                         missing_gap_pp=null_gap, zero_gap_pp=zero_gap, missing_pct=info["null_pct"]))
    table = pd.DataFrame(rows).set_index("feature")
    skipped = int(table.status.eq("unscored").sum())
    action = "Check prediction-time availability. Even a strong signal can be legitimate."
    if skipped:
        action += f" {skipped} unscored. Check sample size, constant fields and unsupported types."
    steps = [("labeled_rows", len(data), "Rows with an observed target"),
             ("excluded_rows", len(df) - len(data), "Rows without a target, excluded from all scores"),
             ("abs_correlation", .97, "Review absolute Pearson correlation at or above this value, using >10 pairs"),
             ("unscored", skipped, "No usable score or flagged signal. Unscored features need separate review.")]
    if binary:
        steps.extend([
            ("auc", .97, "Review AUC ≥ 0.97. Numeric ranks use either direction with ≥5 per class. "
             "Categories use five-fold rates for up to 50 levels."),
            ("single_class_categories", "≥1", "Category observed in one class with ≥max(5, floor(1% of labeled rows))"),
            ("rate_gap_pp", 40, "Review missing or zero rates differing by ≥40 percentage points. "
             "Zero rates are screened when 10–95% of feature values are zero.")])
    return DataCheck("Leakage screen", f"{len(findings):,} of {len(rows):,} features flagged for review",
                     f"{target} · {'Binary' if binary else 'Numeric, correlation only'} · {len(data):,} labeled rows · "
                     f"{len(df) - len(data):,} missing targets excluded", action, findings, table, steps)
