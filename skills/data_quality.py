import json
import pandas as pd
from skills.result import SkillResult
from skills.api_retry import api_call, get_client, skill_entry, tool_input
from skills.models import THINKING_ADAPTIVE, role


_TOOL = {
    "name": "report_data_quality",
    "description": "Report structured data quality findings for a dataset",
    "input_schema": {
        "type": "object",
        "properties": {
            "summary": {"type": "string"},
            "findings": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "column": {"type": "string"},
                        "issue_type": {
                            "type": "string",
                            "enum": [
                                "null_rate", "duplicate_rows", "inconsistent_format",
                                "outlier", "low_cardinality", "high_cardinality",
                                "type_mismatch", "referential_integrity", "schema_issue",
                            ],
                        },
                        "severity": {"type": "string", "enum": ["critical", "warning", "info"]},
                        "description": {"type": "string"},
                        "recommendation": {"type": "string"},
                        "affected_rows_pct": {"type": "number"},
                    },
                    "required": ["column", "issue_type", "severity", "description", "recommendation"],
                },
            },
        },
        "required": ["summary", "findings"],
    },
}


# Strings that mean "missing" but aren't counted by isnull()
_PLACEHOLDERS = {"", "n/a", "na", "null", "none", "nan", "-", "--", "?", "unknown", "#n/a", "missing"}


# Points deducted per finding. The score is computed from the findings rather than asked of the
# model, so the same findings always give the same score (model arithmetic varied by ±10).
SCORE_DEDUCTIONS = {"critical": 20, "warning": 8, "info": 2}


def quality_score(findings: list) -> int:
    """0-100 data quality score: 100 minus a fixed deduction per finding severity."""
    deducted = sum(SCORE_DEDUCTIONS.get(f.get("severity"), 0) for f in findings)
    return max(0, 100 - deducted)


def build_profile(df: pd.DataFrame) -> dict:
    profile: dict = {
        "shape": {"rows": len(df), "columns": len(df.columns)},
        "duplicate_rows": int(df.duplicated().sum()),
        "columns": {},
    }
    for col in df.columns:
        s = df[col]
        info: dict = {
            "dtype": str(s.dtype),
            "null_count": int(s.isnull().sum()),
            "null_pct": round(float(s.isnull().mean() * 100), 2),
            "unique_count": int(s.nunique()),
            "unique_pct": round(float(s.nunique() / max(len(df), 1) * 100), 2),
        }
        if pd.api.types.is_numeric_dtype(s) and s.dtype != bool:
            non_null = s.dropna().astype(float)
            if len(non_null):
                q1, q3 = float(non_null.quantile(0.25)), float(non_null.quantile(0.75))
                iqr = q3 - q1
                info["stats"] = {
                    "min": round(float(non_null.min()), 4),
                    "max": round(float(non_null.max()), 4),
                    "mean": round(float(non_null.mean()), 4),
                    "std": round(float(non_null.std()), 4),
                    "p25": round(q1, 4),
                    "p75": round(q3, 4),
                    "outlier_count": int(
                        ((non_null < q1 - 3 * iqr) | (non_null > q3 + 3 * iqr)).sum()
                    ),
                }
        elif pd.api.types.is_datetime64_any_dtype(s):
            non_null = s.dropna()
            if len(non_null):
                now = pd.Timestamp.now(tz=non_null.dt.tz) if non_null.dt.tz else pd.Timestamp.now()
                info["date_range"] = {
                    "min": str(non_null.min()), "max": str(non_null.max()),
                    "future_count": int((non_null > now).sum()),
                }
        else:
            vc = s.value_counts(dropna=False).head(10)
            info["top_counts"] = [int(v) for v in vc]
            text = s.dropna().astype(str)
            stripped = text.str.strip()
            info["all_digits"] = bool(len(text) and stripped.str.isdigit().all())
            info["case_variants"] = int(stripped.nunique() - stripped.str.casefold().nunique())
            info["case_styles"] = {"upper": int(stripped.str.isupper().sum()),
                                   "lower": int(stripped.str.islower().sum()),
                                   "title": int(stripped.str.istitle().sum())}
            placeholders = int(text.str.strip().str.lower().isin(_PLACEHOLDERS).sum())
            if placeholders:
                info["placeholder_count"] = placeholders
                info["effective_null_pct"] = round(
                    (int(s.isnull().sum()) + placeholders) / max(len(df), 1) * 100, 2)
            padded = int((text != text.str.strip()).sum())
            if padded:
                info["whitespace_padded_count"] = padded
        profile["columns"][col] = info
    return profile


def _maybe_sample(df: pd.DataFrame, n: int = 50_000) -> tuple[pd.DataFrame, str | None]:
    if len(df) <= n:
        return df, None
    sampled = df.sample(n, random_state=42).reset_index(drop=True)
    return sampled, f"Sampled {n:,} of {len(df):,} rows for analysis"


@skill_entry("data_quality")
def assess(df: pd.DataFrame, table_name: str = "dataset", session=None) -> dict:
    try:
        return _assess(df, table_name, session)
    except Exception as exc:
        return SkillResult({"error": str(exc)}, skill="data_quality")


def _assess(df: pd.DataFrame, table_name: str = "dataset", session=None) -> dict:
    if df.empty or not df.columns.is_unique:
        raise ValueError("Data quality needs rows and uniquely named columns")
    full, n_rows = df, len(df)
    df, sample_note = _maybe_sample(df)
    profile = build_profile(df)
    if sample_note:
        profile["profile_sample_rows"] = len(df)
        profile["shape"]["rows"] = n_rows
        profile["duplicate_rows"] = int(full.duplicated().sum())
        sample_note += ". Duplicate count and all-null checks use the complete table."
    col_names = list(profile["columns"].keys())

    _prompt = f"""You are a senior data engineer reviewing dataset '{table_name}' before ML training.

Profile (column statistics may be sampled, duplicate count uses every row):
{json.dumps(profile, indent=2)}

Work through each step below. For every candidate you find, reason about whether it is a genuine
quality problem — don't just list it. Think through the domain implications.

STEP 1 — NULL RATES
Check null_pct for every column, and effective_null_pct where present: it also counts
placeholder strings ('', 'N/A', 'null', ...) that mean missing but aren't stored as null.
For each column where either rate > 5.0:
  • State the exact rate.
  • Reason: is this on a critical column (identifier, join key, widely-used feature) or peripheral?
  • Severity: >20% on a key column → critical; 5–20% → usually warning;
    very peripheral features at 5–8% may warrant only info.

STEP 2 — DUPLICATE ROWS
Read the top-level "duplicate_rows" field. State the count and its percentage of {n_rows} rows.
If > 0, assess the training impact: exact duplicates bias model weights toward over-represented patterns.

STEP 3 — FORMAT CONSISTENCY
For every string/object column, inspect case_variants and case_styles. The counts may overlap.
Flag columns where:
  (a) The same concept appears with different casing in that column's own values
      (e.g. "high" AND "High" AND "HIGH" all in the same column), OR
  (b) Different values each use a different casing convention, meaning the column has no consistent
      style at all (e.g. "BERLIN"=ALL CAPS, "Madrid"=Title Case, "lisbon"=lowercase —
      several conventions in one column).
Do NOT flag: all-lowercase different words ("air", "sea", "rail"),
all-Title-Case sets, datetime/numeric/boolean columns.
Also flag columns with whitespace_padded_count > 0: values like 'X' and 'X ' become separate
categories even though they look identical.
For each flagged column, reason: will this cause downstream encoding inconsistency?

STEP 4 — NUMERIC OUTLIERS
For every numeric column where outlier_count > 0 (pre-computed via 3×IQR fence),
work through all three questions:
  Q1 Rate: outlier_count / {n_rows} rows — is this above 1%?
  Q2 Volume: is outlier_count ≥ 10?
  Q3 Plausibility: are the extreme min/max values realistic for what this column measures?
     Think about the column's domain. A value ~30σ above the mean is rarely real; a seasonal
     spike of 3× the mean often is. Negative ages or durations are impossible, and a $0 price
     in a paid-only service is suspicious.
Severity: warning if any of Q1, Q2, Q3 triggers; info if all three say "probably fine".

STEP 5 — IDENTIFIER INTEGRITY
Find columns whose name suggests an identifier (contains 'id', 'key', 'code', 'ref', 'uuid').
Flag any where unique_pct < 95% — duplicate identifiers indicate referential integrity problems.

STEP 6 — DATES AND SENTINELS
For datetime columns, check date_range: future dates (future_count > 0) or dates before the
system could have existed are impossible values. For numeric columns, a min or max that is a
round code (-1, 0, 999, 9999) far outside the rest of the distribution is usually a sentinel
for "unknown", not a measurement. Flag either as a warning when it affects more than ~1% of rows.

STEP 7 — TYPE MISMATCHES
Find object/string columns where all_digits is true.
These may be numeric columns stored as strings. Reason: identifier stored as text (acceptable)
or numeric feature that will cause errors unless cast?

CALIBRATION — anchor your severity reasoning against these illustrative cases (from other
datasets; judge this dataset on its own profile):

FORMAT:
  shipping_mode: {{"air": 140, "sea": 95, "rail": 60}}
    → All lowercase, different words. Consistent style. No finding.
  ticket_priority: {{"high": 88, "High": 41, "HIGH": 12}}
    → Same concept, three casing variants. inconsistent_format, severity=warning.
  warehouse: {{"BERLIN": 70, "Madrid": 66, "Oslo": 61, "lisbon": 58}}
    → No consistent convention across values. inconsistent_format, severity=warning.
  airline: {{"Lufthansa": 120, "Iberia": 110, "Finnair": 90}}
    → All Title Case. Consistent. No finding.

OUTLIERS:
  delivery_days: 4 outliers / 2000 rows (0.2%), max=21, mean=3.1
    → Low rate, low volume, a plausible delay. info at most.
  patient_age: 9 outliers / 600 rows (1.5%), min=-3, max=212, mean=47, std=18
    → Q1 triggers (1.5% > 1%). Q3 triggers (negative and 212-year ages are impossible). warning.
  fare: 52 outliers, min=0.0, mean=38.5
    → Q2 triggers (52 ≥ 10). Q3 triggers (a $0 fare on a paid route is suspicious). warning.

FINAL ASSESSMENT
After all seven steps:
1. Write a 1–2 sentence overall verdict.
2. List confirmed findings in this format:
   column | issue_type | severity | brief justification
   (The overall score is computed from the findings' severities, so you don't need to state one.)"""

    # Pass 1: systematic sweep + domain reasoning with extended thinking
    pass1 = api_call(
        get_client().messages.create,
        **role("reasoning"),
        max_tokens=14000,
        thinking=THINKING_ADAPTIVE,
        messages=[{"role": "user", "content": _prompt}],
    )
    analysis = next((b.text for b in pass1.content if b.type == "text"), "")
    if not analysis.strip():
        raise RuntimeError("data_quality Pass 1 returned no text — aborting to avoid empty structured output")

    # Pass 2: extract and format the reasoned analysis into structured output
    response = api_call(
        get_client().messages.create,
        **role("structured"),
        max_tokens=4096,
        tools=[_TOOL],
        tool_choice={"type": "tool", "name": "report_data_quality"},
        messages=[{
            "role": "user",
            "content": (
                f"Format this data quality analysis for '{table_name}' into structured output.\n\n"
                f"Analysis:\n{analysis}\n\n"
                "Formatting rules:\n"
                f"- Use ONLY column names from this list: {col_names}\n"
                f"- For duplicate_rows findings, use '{table_name}' as the column field\n"
                "- Match severity exactly to what the analysis concluded\n"
                "- Include affected_rows_pct wherever the analysis provides a percentage\n"

                "- Format only what the analysis identified — do not add or remove findings"
            ),
        }],
    )
    tool_args = tool_input(response, _TOOL["name"])
    findings = tool_args.get("findings")
    if not isinstance(findings, list) or not all(isinstance(f, dict) and f.get("severity") in
                                                  {"critical", "warning", "info"} for f in findings):
        raise ValueError("Data quality returned missing or malformed findings")
    for col in full.columns[full.isna().all()]:
        if not any(f.get("column") == col and f["severity"] == "critical" for f in findings):
            findings.append({"column": col, "issue_type": "null_rate", "severity": "critical",
                             "description": "All rows are missing.", "affected_rows_pct": 100.,
                             "recommendation": "Reconcile the source or remove this column.", "source": "computed"})
    tool_args["overall_score"] = quality_score(findings)
    tool_args["score_source"] = "computed"
    result = SkillResult(tool_args, skill="data_quality")
    result["profile"] = profile
    if sample_note:
        result["sample_note"] = sample_note
    if session is not None:
        session.register("data_quality", result)
    return result
