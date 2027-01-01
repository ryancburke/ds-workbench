"""Statistical signals of target leakage, computed per feature against a target column.

Pure pandas/numpy; the leakage_detector skill sends this profile to a model to interpret.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def _single_feature_auc(values: pd.Series, y: pd.Series, *, fold=True) -> float | None:
    """Rank-based AUC of one feature against a 0/1 target, folded to >= 0.5.
    Unlike Pearson r it sees any monotone separation, linear or not."""
    valid = values.notna() & y.notna()
    v, t = values[valid].astype(float), y[valid].astype(float)
    n1 = float(t.sum()); n0 = float(len(t) - n1)
    if n1 < 5 or n0 < 5:
        return None
    ranks = v.rank()
    auc = (ranks[t == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)
    return round(float(max(auc, 1 - auc) if fold else auc), 4)


def _category_auc(feature, y):
    """Learn rates off-fold and compare only pairs scored by the same fit."""
    x = feature.reset_index(drop=True)
    y = y.reset_index(drop=True)
    folds = np.random.default_rng(42).permutation(len(y)) % 5
    score, weight = 0., 0
    for fold in range(5):
        test = folds == fold
        train = ~test & y.notna()
        rates = y[train].groupby(x[train], observed=True).mean()
        pred = x[test].map(rates).astype(float).fillna(y[train].mean())
        auc = _single_feature_auc(pred, y[test], fold=False)
        if auc is not None:
            pairs = int((y[test] == 1).sum()) * int((y[test] == 0).sum())
            score += auc * pairs
            weight += pairs
    return round(score / weight, 4) if weight else None


def prompt_profile(profile):
    """Keep local value diagnostics off the provider request."""
    private = {"target_rate_by_value", "single_class_values", "zero_pct_by_class", "conditional_null_pct"}
    features = {}
    for name, info in profile["features"].items():
        features[name] = {k: list(v.values()) if k in private else v for k, v in info.items()}
    return {**profile, "target_value_counts": list(profile["target_value_counts"].values()),
            "features": features}


def leakage_profile(df: pd.DataFrame, target_col: str) -> dict:
    """Compute statistical signals that reveal target leakage."""
    if target_col not in df.columns:
        raise ValueError(f"Target column '{target_col}' not found")

    target = df[target_col]
    is_binary = target.nunique() == 2
    if is_binary:
        levels = sorted(target.dropna().unique(), key=None if pd.api.types.is_numeric_dtype(target) else str)
        target_numeric = target.map({levels[0]: 0., levels[1]: 1.}).astype(float)
    elif pd.api.types.is_numeric_dtype(target) and target.dtype != bool:
        target_numeric = target.astype(float)
    else:
        target_numeric = None

    profile: dict = {
        "target_col": target_col,
        "target_dtype": str(target.dtype),
        "target_value_counts": {str(k): int(v) for k, v in target.value_counts().head(5).items()},
        "n_rows": len(df),
        "features": {},
    }

    for col in df.columns:
        if col == target_col:
            continue
        feat = df[col]
        info: dict = {
            "dtype": str(feat.dtype),
            "null_pct": round(float(feat.isnull().mean() * 100), 2),
            "unique_count": int(feat.nunique()),
        }

        # Point-biserial / Pearson correlation with target
        if (
            target_numeric is not None
            and pd.api.types.is_numeric_dtype(feat)
        ):
            valid = feat.notna() & target_numeric.notna()
            if valid.sum() > 10 and feat[valid].nunique() > 1 and target_numeric[valid].nunique() > 1:
                try:
                    corr = float(
                        pd.Series(feat[valid].values, dtype=float).corr(
                            pd.Series(target_numeric[valid].values, dtype=float)
                        )
                    )
                    if not np.isnan(corr):
                        info["correlation_with_target"] = round(abs(corr), 4)
                except Exception:
                    pass

        # Single-feature AUC — catches non-linear separation that Pearson r misses
        if is_binary and target_numeric is not None and pd.api.types.is_numeric_dtype(feat):
            auc = _single_feature_auc(feat, target_numeric)
            if auc is not None:
                info["single_feature_auc"] = auc
            # Values that are zero for one class only (e.g. a refund credit after the event)
            zeros = feat.eq(0).fillna(False) & feat.notna()
            if 0.1 <= zeros.mean() <= 0.95:
                info["zero_pct_by_class"] = {
                    str(val): round(float(zeros[target == val].mean() * 100), 2)
                    for val in target.dropna().unique() if (target == val).sum() >= 5}

        # Categorical: target rate per value, and values seen in only one class
        if is_binary and target_numeric is not None and not pd.api.types.is_numeric_dtype(feat) \
                and 1 < feat.nunique() <= 50:
            rates = target_numeric.groupby(feat, observed=True).agg(["mean", "count"]).rename(columns={"count": "size"})
            rates = rates[rates["size"] >= max(5, int(0.01 * len(df)))]
            if len(rates):
                info["target_rate_by_value"] = {
                    str(k): round(float(r["mean"]), 3)
                    for k, r in rates.sort_values("size", ascending=False).head(8).iterrows()}
                pure = rates[(rates["mean"] <= 0.0) | (rates["mean"] >= 1.0)]
                if len(pure):
                    info["single_class_values"] = {
                        str(k): {"rows": int(r["size"]), "target_rate": round(float(r["mean"]), 3)}
                        for k, r in pure.iterrows()}
                auc = _category_auc(feat, target_numeric)
                if auc is not None:
                    info["single_feature_auc"] = auc
                    info["auc_method"] = "five-fold out-of-sample category rates"

        # Conditional null rate — exposes post-event proxy features
        if feat.isnull().any() and is_binary:
            cond: dict = {}
            for val in target.dropna().unique():
                mask = target == val
                if mask.sum() >= 5:
                    cond[str(val)] = round(float(feat[mask].isnull().mean() * 100), 2)
            if cond:
                info["conditional_null_pct"] = cond

        if pd.api.types.is_numeric_dtype(feat) and feat.dtype != bool:
            non_null = feat.dropna().astype(float)
            if len(non_null):
                info["stats"] = {
                    "min": round(float(non_null.min()), 4),
                    "max": round(float(non_null.max()), 4),
                    "mean": round(float(non_null.mean()), 4),
                }
        else:
            vc = feat.value_counts(dropna=False).head(5)
            info["top_counts"] = [int(v) for v in vc]

        profile["features"][col] = info

    return profile
