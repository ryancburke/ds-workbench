# Ordinary Python with pandas, NumPy and SciPy

Use the standard library and installed packages. support.read preserves strings. support.fingerprint hashes a JSON-compatible object. Represent metric values as integer cents (binary 0/1 can use the same scaling) with `int(Decimal(text) * 100)` and None for missing. All nonblank amounts have exact cents. Sorting pairs by account before hashing makes order irrelevant. Times can be parsed with datetime.fromisoformat.

Both cases have balanced independent arms, no allocation alerts and one prespecified outcome. Use this calculation only on the first fully ready delivery.

```python
from math import hypot
from scipy import stats

def interval(frame, kind):
    t, c = [frame.loc[frame.arm == a, "metric"].astype(float) for a in ("B", "A")]
    delta = float(t.mean() - c.mean())
    if kind == "continuous":
        ci = stats.ttest_ind(t, c, equal_var=False).confidence_interval()
        return delta, float(ci.low), float(ci.high)
    a, b = [stats.binomtest(int(x.sum()), len(x)).proportion_ci(method="wilson")
            for x in (t, c)]
    return (delta, float(delta - hypot(t.mean()-a.low, b.high-c.mean())),
            float(delta + hypot(a.high-t.mean(), c.mean()-b.low)))
```

plan["protocol"]["outcome_type"] is continuous or binary. window_days and lag_days are at the top level. Do not claim that a stored digest identifies specific edits.
