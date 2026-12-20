"""
Statistics for two independent arms and a common-start DiD design.
Treatment is a 0/1 array throughout. Undefined inference raises ValueError.
"""
from __future__ import annotations

import math

import numpy as np

Z_95 = 1.959963984540054   # two-sided 95%
Z_80_POWER = 0.8416212335729143


def two_sided_p(z: float) -> float:
    return math.erfc(abs(z) / math.sqrt(2))


def srm(n_treated: int, n_control: int, expected_treated_share: float = 0.5) -> dict:
    """Sample-ratio mismatch: chi-square test (1 df) of the observed split vs the design."""
    if min(n_treated, n_control) < 0 or n_treated + n_control == 0 or not 0 < expected_treated_share < 1:
        raise ValueError("Check assignment counts and expected_treated_share (strictly between 0 and 1)")
    n = n_treated + n_control
    exp_t, exp_c = n * expected_treated_share, n * (1 - expected_treated_share)
    chi2 = (n_treated - exp_t) ** 2 / exp_t + (n_control - exp_c) ** 2 / exp_c
    p = math.erfc(math.sqrt(chi2 / 2))
    test = "Pearson chi-square"
    if min(exp_t, exp_c) < 5:
        test = "exact binomial"
        from scipy.stats import binomtest
        p = binomtest(int(n_treated), int(n), expected_treated_share).pvalue
    return {"n_treated": int(n_treated), "n_control": int(n_control),
            "observed_treated_share": float(n_treated / n),
            "expected_treated_share": expected_treated_share,
            "chi2": float(chi2), "p_value": float(p), "test": test}


def _estimate(effect: float, se: float, method: str, *, df=None, _steps=None, **extra) -> dict:
    if not math.isfinite(effect) or not math.isfinite(se) or se <= 0:
        raise ValueError(f"{method} needs finite variation to estimate uncertainty")
    z = effect / se
    critical, p = Z_95, two_sided_p(z)
    if df is not None:
        from scipy.stats import t as student
        critical = float(student.ppf(.975, df))
        p = float(2 * student.sf(abs(z), df))
        extra["df"] = float(df)
    if not all(map(math.isfinite, (p, effect - critical * se, effect + critical * se))):
        raise ValueError("Inference is numerically unstable. Check outcome scaling.")
    if _steps is not None:
        _steps.update(critical=critical, margin=critical * se, statistic=z)
    return {"method": method, "effect": effect, "se": se,
            "ci_low": effect - critical * se, "ci_high": effect + critical * se,
            "p_value": p, **extra}


def _arms(y, t):
    y, t = np.asarray(y, dtype=float), np.asarray(t)
    if y.ndim != 1 or y.shape != t.shape or not np.isfinite(y).all() or not np.isin(t, [0, 1]).all():
        raise ValueError("Expected finite outcomes and aligned 0/1 assignments")
    if min(np.sum(t == 1), np.sum(t == 0)) < 2:
        raise ValueError("At least two independent observations per arm are required")
    return y, t


def risk_interval(events_t, n_t, events_c, n_c):
    """Newcombe method 10 limits for two independent proportions."""
    return _risk_limits(events_t / n_t, n_t, events_c / n_c, n_c)


def _risk_limits(p, n_t, q, n_c, *, _steps=None):
    """Share the exact Wilson limits with the inspector without reconstructing event counts."""
    def wilson(rate, n):
        z2 = Z_95 ** 2
        centre = (n * rate + z2 / 2) / (n + z2)
        half = Z_95 * math.sqrt(n * rate * (1 - rate) + z2 / 4) / (n + z2)
        return max(0., centre - half), min(1., centre + half)

    lp, up = wilson(p, n_t)
    lq, uq = wilson(q, n_c)
    if _steps is not None:
        _steps.update(treated=(lp, up), control=(lq, uq))
    return p - q - math.hypot(p - lp, uq - q), p - q + math.hypot(up - p, q - lq)


def _risk_difference(a, b, se):
    """Newcombe method 10 interval and a separate two-sided Fisher exact test."""
    from scipy.stats import fisher_exact

    counts = [[int(x.sum()), len(x) - int(x.sum())] for x in (a, b)]
    p, q = float(a.mean()), float(b.mean())
    low, high = risk_interval(counts[0][0], len(a), counts[1][0], len(b))
    return {"method": "difference_in_means", "effect": p - q, "se": se,
            "ci_low": low, "ci_high": high,
            "p_value": float(fisher_exact(counts).pvalue), "mean_treated": p, "mean_control": q,
            "interval_method": "Newcombe-Wilson", "test": "Fisher exact (two-sided)"}


def _centered_arm(values):
    # The value closest to zero in the arm's range keeps the residuals
    # one-sided for same-sign data without amplifying mixed-sign outliers.
    origin = max(float(values.min()), min(0., float(values.max())))
    residual = values - origin
    return origin, float(residual.mean()), float(residual.var(ddof=1))


def _arm_summary(values):
    """Keep the rounding remainder of the mean, never the centering observation itself."""
    origin, offset, variance = _centered_arm(values)
    mean = origin + offset
    return dict(count=len(values), mean=mean, sample_variance=variance,
                mean_correction=math.fsum((origin, offset, -mean)))


def _welch(*, treated, control, _steps=None):
    """Calculate the registered contrast from two arm summaries."""
    nt, nc = treated["count"], control["count"]
    a, b = treated["sample_variance"] / nt, control["sample_variance"] / nc
    se = math.sqrt(a + b)
    if se == 0 or not math.isfinite(se):
        raise ValueError("Continuous outcomes need finite, non-zero within-arm variation")
    df = 1 / ((a / (a + b))**2 / (nt - 1) + (b / (a + b))**2 / (nc - 1))
    effect = math.fsum((treated["mean"], -control["mean"],
                        treated["mean_correction"], -control["mean_correction"]))
    if _steps is not None:
        _steps.update(treated_term=a, control_term=b)
    return _estimate(effect, se, "difference_in_means", df=df, _steps=_steps,
                     interval_method="Welch", test="Welch t (two-sided)",
                     mean_treated=treated["mean"], mean_control=control["mean"])


def diff_in_means(y: np.ndarray, t: np.ndarray, *, outcome_type: str = "auto") -> dict:
    """Risk difference for binary outcomes, Welch inference for continuous outcomes."""
    y, t = _arms(y, t)
    yt, yc = y[t == 1], y[t == 0]
    if outcome_type not in {"auto", "continuous", "binary"}:
        raise ValueError("Choose binary or continuous outcomes")
    is_binary = np.isin(y, [0, 1]).all()
    if outcome_type == "binary" and not is_binary:
        raise ValueError("Binary outcomes must be coded as 0 or 1")
    if is_binary and outcome_type != "continuous":
        se = math.sqrt(yt.var(ddof=1) / len(yt) + yc.var(ddof=1) / len(yc))
        return _risk_difference(yt, yc, se)
    return _welch(treated=_arm_summary(yt), control=_arm_summary(yc))


def ols_effect(y: np.ndarray, t: np.ndarray, X: np.ndarray | None, method: str = "regression_adjustment") -> dict:
    """Coefficient on t from OLS of y on [1, t, X] with HC1 robust standard errors."""
    y, t = _arms(y, t)
    cols = [np.ones_like(y), t.astype(float)]
    if X is not None and X.size:
        Xc = X - X.mean(axis=0)
        cols.extend(Xc.T)
    D = np.column_stack(cols)
    beta, cov = cluster_ols(y, D, None)
    return _estimate(float(beta[1]), math.sqrt(cov[1, 1]), method, df=len(y) - D.shape[1])


def cuped(y: np.ndarray, t: np.ndarray, pre: np.ndarray) -> dict:
    """CUPED: subtract theta * (pre - mean(pre)) to cut variance, then difference in means."""
    theta = float(np.cov(y, pre, ddof=1)[0, 1] / pre.var(ddof=1)) if pre.var() > 0 else 0.0
    est = diff_in_means(y - theta * (pre - pre.mean()), t)
    est.update(method="cuped", theta=theta)
    return est


def propensity_scores(t: np.ndarray, X: np.ndarray, iters: int = 50) -> np.ndarray:
    """Logistic regression of t on X (IRLS, lightly ridge-regularised for stability)."""
    Xs = (X - X.mean(axis=0)) / np.where(X.std(axis=0) > 0, X.std(axis=0), 1.0)
    D = np.column_stack([np.ones(len(t)), Xs])
    beta = np.zeros(D.shape[1])
    ridge = 1e-4 * np.eye(D.shape[1]); ridge[0, 0] = 0
    for _ in range(iters):
        p = 1 / (1 + np.exp(-np.clip(D @ beta, -30, 30)))
        W = p * (1 - p)
        H = (D * W[:, None]).T @ D + ridge
        step = np.linalg.solve(H, D.T @ (t - p) - ridge @ beta)
        beta += step
        if np.abs(step).max() < 1e-8:
            break
    return 1 / (1 + np.exp(-np.clip(D @ beta, -30, 30)))


def ipw(y: np.ndarray, t: np.ndarray, ps: np.ndarray, n_boot: int = 200, seed: int = 0) -> dict:
    """Normalised (Hajek) inverse-propensity-weighted ATE, propensities clipped to
    [0.01, 0.99]; bootstrap standard error over rows with fixed propensities."""
    def ate(idx):
        yy, tt, pp = y[idx], t[idx], np.clip(ps[idx], 0.01, 0.99)
        w1, w0 = tt / pp, (1 - tt) / (1 - pp)
        return float((w1 * yy).sum() / w1.sum() - (w0 * yy).sum() / w0.sum())
    n = len(y)
    effect = ate(np.arange(n))
    rng = np.random.default_rng(seed)
    boots = [ate(rng.integers(0, n, n)) for _ in range(n_boot)]
    return _estimate(effect, float(np.std(boots, ddof=1)), "inverse_propensity_weighting")


def overlap(ps: np.ndarray, t: np.ndarray) -> dict:
    """How much of each group sits where the other group is nearly absent."""
    extreme = (ps < 0.05) | (ps > 0.95)
    return {"share_outside_0.05_0.95": round(float(extreme.mean()), 4),
            "treated_ps_range": [round(float(ps[t == 1].min()), 3), round(float(ps[t == 1].max()), 3)],
            "control_ps_range": [round(float(ps[t == 0].min()), 3), round(float(ps[t == 0].max()), 3)]}


def smd(x: np.ndarray, t: np.ndarray) -> float:
    """Standardised mean difference of a covariate between groups (|d| > 0.1 is imbalance)."""
    xt, xc = x[t == 1], x[t == 0]
    pooled = math.sqrt((xt.var(ddof=1) + xc.var(ddof=1)) / 2)
    delta = float(xt.mean() - xc.mean())
    return delta / pooled if pooled > 0 else (math.copysign(math.inf, delta) if delta else 0.0)


def mde(se: float) -> float:
    """Minimum detectable effect at alpha 0.05 (two-sided) and 80% power."""
    return (Z_95 + Z_80_POWER) * se


# ── Sensitivity to unmeasured confounding ─────────────────────────────────────

def e_value(effect: float, ci_low: float, ci_high: float, outcome_sd: float) -> dict:
    """E-value (VanderWeele & Ding) via the standardised-difference approximation RR ≈ exp(0.91·d):
    how strongly an unmeasured confounder would have to be associated with both treatment and
    outcome (as a risk ratio) to fully explain the estimate away. For the CI, the bound nearer
    the null; 1.0 when the interval already includes zero."""
    def ev(d: float) -> float:
        rr = math.exp(0.91 * abs(d))
        return rr + math.sqrt(rr * (rr - 1))
    if outcome_sd <= 0:
        return {"e_value": None, "e_value_ci": None}
    near_null = 0.0 if ci_low <= 0 <= ci_high else min(abs(ci_low), abs(ci_high))
    return {"e_value": round(ev(effect / outcome_sd), 3),
            "e_value_ci": round(ev(near_null / outcome_sd), 3) if near_null else 1.0}


# ── Difference-in-differences ─────────────────────────────────────────────────

def cluster_ols(y: np.ndarray, D: np.ndarray, clusters: np.ndarray | None) -> tuple[np.ndarray, np.ndarray]:
    """OLS coefficients and covariance; cluster-robust (CR1) when clusters are given, else HC1."""
    n, k = D.shape
    if n <= k or not np.isfinite(D).all() or not np.isfinite(y).all():
        raise ValueError("Regression needs finite data and positive residual degrees of freedom")
    # Use the same scaled decomposition for the fit and the sandwich influence.
    # Forming D.T @ D squares the condition number and can discard contrasts.
    scale = np.linalg.norm(D, axis=0)
    if np.any(scale == 0) or not np.isfinite(scale).all():
        raise ValueError("Design contains an empty or unscalable column")
    u, s, vt = np.linalg.svd(D / scale, full_matrices=False)
    if s[-1] <= s[0] * np.sqrt(np.finfo(float).eps):
        raise ValueError("Design is rank deficient or ill-conditioned. Check redundant columns and missing cells.")
    inverse = ((vt.T / s) @ u.T) / scale[:, None]
    beta = inverse @ y
    resid = y - D @ beta
    if np.linalg.norm(resid) <= np.finfo(float).eps * max(n, k) * np.linalg.norm(y):
        raise ValueError("No residual variation for regression inference")
    influence = inverse.T * resid[:, None]
    if clusters is None:
        return beta, (influence.T @ influence) * n / (n - k)
    else:
        _, idx = np.unique(clusters, return_inverse=True)
        g = idx.max() + 1
        if g < 2:
            raise ValueError("Cluster-robust inference requires independent clusters")
        scores = np.zeros((g, k))
        np.add.at(scores, idx, influence)
        return beta, (scores.T @ scores) * g / (g - 1) * (n - 1) / (n - k)


def did(y: np.ndarray, treated: np.ndarray, post: np.ndarray, clusters: np.ndarray | None) -> dict:
    """2x2 difference-in-differences: coefficient on treated×post in y ~ 1 + treated + post + treated×post."""
    y, treated = _arms(y, treated)
    if post.shape != y.shape or not np.isin(post, [0, 1]).all():
        raise ValueError("Post indicator must be aligned and binary")
    for arm in (0, 1):
        for period in (0, 1):
            mask = (treated == arm) & (post == period)
            support = mask.sum() if clusters is None else len(np.unique(clusters[mask]))
            if support < 2:
                raise ValueError("DiD requires at least two independent units per group in both periods")
    D = np.column_stack([np.ones_like(y), treated, post, treated * post]).astype(float)
    beta, cov = cluster_ols(y, D, clusters)
    df = len(np.unique(clusters)) - 1 if clusters is not None else len(y) - 4
    return _estimate(float(beta[3]), math.sqrt(cov[3, 3]), "difference_in_differences", df=df)


def event_study(y: np.ndarray, treated: np.ndarray, period: np.ndarray, ref_period,
                clusters: np.ndarray | None) -> list[dict]:
    """Treated-vs-control gap in each period relative to ref_period (the last pre-period), with
    period fixed effects. Pre-period gaps near zero support parallel trends."""
    periods = [p for p in sorted(np.unique(period)) if p != ref_period]
    period_fe = [(period == p).astype(float) for p in periods]
    inter = [((period == p) & (treated == 1)).astype(float) for p in periods]
    D = np.column_stack([np.ones_like(y), treated.astype(float), *period_fe, *inter])
    beta, cov = cluster_ols(y, D, clusters)
    first = 2 + len(periods)
    out = []
    for j, p in enumerate(periods):
        b, se = float(beta[first + j]), float(math.sqrt(max(cov[first + j, first + j], 0.0)))
        out.append({"period": p, "gap_vs_ref": b, "se": se, "p_value": two_sided_p(b / se) if se > 0 else 1.0})
    return out


def pre_trend(y: np.ndarray, treated: np.ndarray, time_index: np.ndarray, pre: np.ndarray,
              clusters: np.ndarray | None) -> dict:
    """Differential linear trend before treatment: slope of treated − control per period,
    from y ~ 1 + treated + t + treated×t on pre-period rows."""
    m = pre.astype(bool)
    if len(np.unique(time_index[m])) < 2:
        raise ValueError("At least two pre-periods are required for a slope")
    t = time_index[m].astype(float)
    D = np.column_stack([np.ones(m.sum()), treated[m], t, treated[m] * t]).astype(float)
    beta, cov = cluster_ols(y[m], D, clusters[m] if clusters is not None else None)
    se = float(math.sqrt(max(cov[3, 3], 0.0)))
    return {"differential_slope_per_period": float(beta[3]), "se": se,
            "p_value": two_sided_p(beta[3] / se) if se > 0 else 1.0}
