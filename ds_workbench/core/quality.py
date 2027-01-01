"""Local data-quality profiling for pandas notebooks and optional assistant skills."""

import numpy as np
import pandas as pd


_PLACEHOLDERS = {"", "n/a", "na", "null", "none", "nan", "-", "--", "?", "unknown", "#n/a", "missing"}


def build_profile(df: pd.DataFrame) -> dict:
    """Profile every row in the supplied DataFrame without modifying it.

    All percentages use the number of rows supplied. Numeric summaries and 3×IQR
    fences use finite values only. Infinities are counted separately from nulls.
    Placeholder strings are candidates for review and remain in the data.
    """
    if not isinstance(df, pd.DataFrame):
        raise TypeError("Pass a pandas DataFrame to profile.")
    if df.empty:
        raise ValueError("Data quality needs at least one row and one column.")
    if df.columns.nlevels != 1 or not df.columns.is_unique:
        raise ValueError("Use unique, single-level column names. Check the join suffixes.")

    columns = {}
    for col in df.columns:
        s = df[col]
        try:
            unique = int(s.nunique())
        except TypeError as exc:
            raise TypeError(f"Column {col!r} needs scalar values. Flatten nested data before profiling.") from exc
        nulls = int(s.isna().sum())
        info = {
            "dtype": str(s.dtype),
            "null_count": nulls,
            "null_pct": round(nulls * 100 / len(df), 2),
            "unique_count": unique,
            "unique_pct": round(unique * 100 / len(df), 2),
        }
        if pd.api.types.is_complex_dtype(s):
            raise TypeError(f"Column {col!r} has complex numbers. Use real-valued columns for numeric checks.")
        if pd.api.types.is_numeric_dtype(s) and not pd.api.types.is_bool_dtype(s):
            values = s.dropna().astype(float)
            finite = values[np.isfinite(values)]
            if len(finite) != len(values):
                info["nonfinite_count"] = len(values) - len(finite)
            if len(finite):
                q1, q3 = finite.quantile([0.25, 0.75]).tolist()
                iqr = q3 - q1
                outliers = int(((finite < q1 - 3 * iqr) | (finite > q3 + 3 * iqr)).sum())
                info["stats"] = {
                    "min": round(float(finite.min()), 4),
                    "max": round(float(finite.max()), 4),
                    "mean": round(float(finite.mean()), 4),
                    "std": round(float(finite.std()), 4) if len(finite) > 1 else None,
                    "p25": round(q1, 4),
                    "p75": round(q3, 4),
                    "outlier_count": outliers,
                    "outlier_pct": outliers * 100 / len(df),
                }
        elif pd.api.types.is_datetime64_any_dtype(s):
            dates = s.dropna()
            if len(dates):
                now = pd.Timestamp.now(tz=dates.dt.tz)
                info["date_range"] = {
                    "min": str(dates.min()), "max": str(dates.max()),
                    "future_count": int((dates > now).sum()),
                }
        else:
            info["top_counts"] = [int(v) for v in s.value_counts(dropna=False).head(10)]
            text = s.dropna().astype(str)
            stripped = text.str.strip()
            info["all_digits"] = bool(len(text) and stripped.str.isdigit().all())
            info["case_variants"] = int(stripped.nunique() - stripped.str.casefold().nunique())
            info["case_styles"] = {"upper": int(stripped.str.isupper().sum()),
                                   "lower": int(stripped.str.islower().sum()),
                                   "title": int(stripped.str.istitle().sum())}
            placeholders = int(stripped.str.lower().isin(_PLACEHOLDERS).sum())
            if placeholders:
                info["placeholder_count"] = placeholders
                info["effective_null_pct"] = round((nulls + placeholders) * 100 / len(df), 2)
            padded = int((text != stripped).sum())
            if padded:
                info["whitespace_padded_count"] = padded
        columns[col] = info
    return {
        "shape": {"rows": len(df), "columns": len(df.columns)},
        "duplicate_rows": int(df.duplicated().sum()),
        "columns": columns,
    }
