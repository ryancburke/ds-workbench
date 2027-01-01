"""Exact join statistics from per-key counts, without materialising the join.

SQL/Spark semantics default to no null matches. Use semantics="pandas" before DataFrame.merge.
Memory is O(distinct keys), so a many-to-many join that would produce billions of rows is
measured, not built.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

# Verdict thresholds
FANOUT_REVIEW, FANOUT_DANGER = 1.1, 2.0     # rows produced per matched left row
DROP_REVIEW, DROP_DANGER = 0.05, 0.20       # share of left rows an inner/right join drops

_JOIN_TYPES = {"inner", "left", "right", "outer"}


def _key_counts(df, keys, count_name):
    # Private column labels keep actual keys such as "size" and "left_count" usable.
    frame = df[keys].reset_index(drop=True)
    frame.columns = range(len(keys))
    groups = frame.groupby(list(frame.columns), sort=False, observed=True, dropna=False).ngroup()
    # Keep one original key per group. Rebuilding keys from a grouped index
    # can coerce objects (including all-null object columns) to floats.
    first = ~groups.duplicated()
    counts = frame.loc[first].copy()
    counts[count_name] = np.bincount(groups)[groups[first]]
    return counts


def join_stats(left: pd.DataFrame, right: pd.DataFrame, keys: list[str] | str, how: str = "inner",
               left_name: str = "left", right_name: str = "right", *, semantics: str = "sql") -> dict:
    """Predict join size, row coverage and fan-out from distinct keys.

    With semantics="sql", a null in any key prevents a match. With "pandas",
    nulls in the same position match if the other keys agree, as in DataFrame.merge.
    Match percentages count each input row once, even when it has multiple matches.
    """
    if how not in _JOIN_TYPES:
        raise ValueError(f"how must be one of {sorted(_JOIN_TYPES)}, got {how!r}")
    if semantics not in ("sql", "pandas"):
        raise ValueError('Choose semantics="sql" or semantics="pandas".')
    if isinstance(keys, str):
        keys = [keys]
    if not isinstance(keys, (list, tuple)) or not keys or len(set(keys)) != len(keys):
        raise ValueError("Supply one or more distinct join keys.")
    keys = list(keys)
    if not left.columns.is_unique or not right.columns.is_unique:
        raise ValueError("Join inputs need unique column names.")
    missing = [k for k in keys if k not in left.columns or k not in right.columns]
    if missing:
        raise ValueError(f"Join keys missing from a table: {missing}")
    if semantics == "pandas" and any(k in df.index.names for k in keys for df in (left, right)):
        raise ValueError("A join key is both an index name and a column. Use reset_index(drop=True) "
                         "if you intend to join on the column.")
    for key in keys:
        for a, b in ((left[key], right[key]), (right[key], left[key])):
            # pandas can also choose float64 as the common dtype for signed
            # integers paired with uint64. Distinct IDs may appear to match.
            mixed_sign = (pd.api.types.is_signed_integer_dtype(a)
                          and pd.api.types.is_unsigned_integer_dtype(b) and b.dtype.itemsize == 8)
            if (pd.api.types.is_integer_dtype(a) and pd.api.types.is_float_dtype(b)) or mixed_sign:
                if (a > 2**53).any() or (a < -(2**53)).any() or (mixed_sign and (b > 2**53).any()):
                    raise ValueError(f"Large integer IDs in {key!r} may lose precision with mixed key types. "
                                     "Load both keys with the same integer type or as strings.")

    # Merge just the counts so pandas resolves nulls and compound keys exactly
    # as it would in the row join. No source columns or expanded rows are needed.
    lc, rc = _key_counts(left, keys, "left_count"), _key_counts(right, keys, "right_count")
    # pandas can coerce distinct keys to the same value after its uniqueness check.
    lc["left_group"], rc["right_group"] = lc.index, rc.index
    columns = list(range(len(keys)))
    try:
        common = lc.merge(rc, on=columns, how="inner", validate="one_to_one")
        if not common.left_group.is_unique or not common.right_group.is_unique:
            raise ValueError("Key conversion merged distinct groups.")
    except ValueError as exc:
        types = ", ".join(f"{k!r} ({left[k].dtype} vs {right[k].dtype})" for k in keys)
        raise ValueError(f"Could not match the join keys. Check the left and right types for {types}.") from exc
    left_null = lc[columns].isna().any(axis=1)
    right_null = rc[columns].isna().any(axis=1)
    common_null = common[columns].isna().any(axis=1)
    left_null_rows = int(lc.loc[left_null, "left_count"].sum())
    right_null_rows = int(rc.loc[right_null, "right_count"].sum())
    pairs = common.loc[common_null]
    null_matches = (int(pairs.left_count.sum()), int(pairs.right_count.sum()),
                    int((pairs.left_count * pairs.right_count).sum()))
    if semantics == "sql":
        lc, rc, common = lc[~left_null], rc[~right_null], common[~common_null]
    l_common, r_common = common.left_count, common.right_count
    products = l_common * r_common
    return stats_from_counts(
        left_name=left_name, right_name=right_name, keys=keys, how=how,
        n_left=len(left), n_right=len(right),
        inner_rows=int(products.sum()),
        matched_left=int(l_common.sum()), matched_right=int(r_common.sum()),
        left_null_rows=left_null_rows, right_null_rows=right_null_rows,
        left_key_duplicates=int(lc.left_count.sum()) - len(lc),
        right_key_duplicates=int(rc.right_count.sum()) - len(rc),
        left_distinct_keys=len(lc), right_distinct_keys=len(rc), common_keys=len(common),
        many_to_many_keys=int(((l_common > 1) & (r_common > 1)).sum()),
        max_rows_from_one_key=int(products.max()) if len(common) else 0,
        semantics=semantics, null_matches=null_matches)


def stats_from_counts(*, left_name: str, right_name: str, keys: list[str], how: str, n_left: int, n_right: int,
                      inner_rows: int, matched_left: int, matched_right: int, left_null_rows: int,
                      right_null_rows: int, left_key_duplicates: int, right_key_duplicates: int,
                      left_distinct_keys: int, right_distinct_keys: int, common_keys: int,
                      many_to_many_keys: int, max_rows_from_one_key: int, semantics: str = "sql",
                      null_matches: tuple[int, int, int] | None = None) -> dict:
    """Join statistics from per-key counts — however they were computed (pandas here, SQL
    aggregates in a catalog adapter), the metrics and the verdict come from this one function."""
    if how not in _JOIN_TYPES:
        raise ValueError(f"how must be one of {sorted(_JOIN_TYPES)}, got {how!r}")
    if semantics not in ("sql", "pandas"):
        raise ValueError('Choose semantics="sql" or semantics="pandas".')
    unmatched_left, unmatched_right = n_left - matched_left, n_right - matched_right
    result_rows = inner_rows + (unmatched_left if how in ("left", "outer") else 0) \
                             + (unmatched_right if how in ("right", "outer") else 0)
    left_dropped = unmatched_left if how in ("inner", "right") else 0
    # Null matches contribute pairs but replace any rows preserved by an
    # outer join. Catalog aggregates alone suffice for a single key. With
    # composite keys and nulls on both sides the other count may be unknown.
    if null_matches is None:
        if not (left_null_rows and right_null_rows):
            null_matches = (0, 0, 0)
        elif len(keys) == 1:
            null_matches = (left_null_rows, right_null_rows, left_null_rows * right_null_rows)
    sql_rows = result_rows if semantics == "sql" else None
    pandas_rows = result_rows if semantics == "pandas" else None
    if null_matches is not None:
        nl, nr, pairs = null_matches
        delta = pairs - (nl if how in ("left", "outer") else 0) - (nr if how in ("right", "outer") else 0)
        if semantics == "sql":
            pandas_rows = result_rows + delta
        else:
            sql_rows = result_rows - delta
    stats = {
        "left_name": left_name, "right_name": right_name, "join_type": how, "join_keys": list(keys),
        "left_rows": n_left, "right_rows": n_right, "result_rows": result_rows,
        "semantics": semantics, "null_keys_match": semantics == "pandas",
        "sql_result_rows": sql_rows, "pandas_result_rows": pandas_rows,
        "pandas_null_pairs": null_matches[2] if null_matches is not None else None,
        "matched_left_rows": matched_left, "matched_right_rows": matched_right,
        "extra_left_matches": inner_rows - matched_left,
        "extra_right_matches": inner_rows - matched_right,
        "left_match_pct": round(100 * matched_left / n_left, 2) if n_left else None,
        "right_match_pct": round(100 * matched_right / n_right, 2) if n_right else None,
        "fan_out_factor": round(inner_rows / matched_left, 4) if matched_left else 1.0,
        "row_ratio": round(result_rows / n_left, 4) if n_left else 0.0,
        "left_rows_dropped": left_dropped,
        "left_rows_dropped_pct": round(left_dropped / n_left * 100, 2) if n_left else 0.0,
        "left_key_null_rows": left_null_rows,
        "right_key_null_rows": right_null_rows,
        "left_key_duplicates": left_key_duplicates,
        "right_key_duplicates": right_key_duplicates,
        "unmatched_keys_in_left": left_distinct_keys - common_keys,
        "unmatched_keys_in_right": right_distinct_keys - common_keys,
        "many_to_many_keys": many_to_many_keys,
        "max_rows_from_one_key": max_rows_from_one_key,
    }
    stats["verdict"], stats["verdict_reasons"] = join_verdict(stats)
    return stats


def join_verdict(stats: dict) -> tuple[str, list[str]]:
    """Flag no matches, null behavior, fan-out, data loss and many-to-many keys."""
    reasons: list[tuple[int, str]] = []
    if stats.get("matched_left_rows") == 0:
        reasons.append((1, "No rows match. Check the join keys, formats and source tables."))
    if stats.get("pandas_null_pairs"):
        reasons.append((1, f"Null keys match in pandas only. This join gives "
                           f"{stats['pandas_result_rows']:,} rows in pandas and "
                           f"{stats['sql_result_rows']:,} in SQL."))
    fo, drop = stats["fan_out_factor"], stats["left_rows_dropped_pct"] / 100
    if fo > FANOUT_DANGER:
        reasons.append((2, f"fan-out ×{fo:.2f} > {FANOUT_DANGER}"))
    elif fo > FANOUT_REVIEW:
        reasons.append((1, f"fan-out ×{fo:.2f} > {FANOUT_REVIEW}"))
    elif stats.get("extra_left_matches", 0):
        reasons.append((1, f"Extra matches for left rows: {stats['extra_left_matches']:,}"))
    if drop >= DROP_DANGER:
        reasons.append((2, f"drops {drop:.0%} of {stats['left_name']} rows"))
    elif drop >= DROP_REVIEW:
        reasons.append((1, f"drops {drop:.0%} of {stats['left_name']} rows"))
    if stats["many_to_many_keys"]:
        reasons.append((1, f"{stats['many_to_many_keys']} many-to-many keys"))
    if stats.get("join_type") in ("right", "outer") and stats.get("extra_right_matches", 0):
        extra = stats["extra_right_matches"]
        factor = 1 + extra / stats["matched_right_rows"]
        reasons.append((2 if factor > FANOUT_DANGER else 1, f"Extra matches for right rows: {extra:,}"))
    level = max((lvl for lvl, _ in reasons), default=0)
    return ["safe", "review_needed", "dangerous"][level], [text for _, text in reasons]
