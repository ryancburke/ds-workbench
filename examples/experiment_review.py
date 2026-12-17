"""Generate a synthetic experiment with an independent assignment roster."""
from pathlib import Path

import numpy as np
import pandas as pd

from ds_workbench import review_experiment


def example():
    rng = np.random.default_rng(42)
    variant = rng.permutation(["A", "B"] * 1000)
    return pd.DataFrame({
        "user_id": [f"u{i:05d}" for i in range(len(variant))],
        "variant": variant,
        "revenue_30d": (rng.gamma(4, 5, size=len(variant)) + 1.5 * (variant == "B")).round(2),
    })


design = dict(unit="user_id", treatment="variant", treated_value="B",
              expected_treated_share=.5, expected_units=2000, outcome="revenue_30d",
              outcome_type="continuous", minimum_effect=1., snapshot="synthetic-checkout-v1")


def main():
    df = example()
    result = review_experiment(df, **design)
    assert result["verdict"] == "valid"
    print(result["estimate"])
    print(result["summary"])
    missing = df.copy()
    missing.loc[0, "revenue_30d"] = np.nan
    blocked = review_experiment(missing, **design)
    assert "estimate" not in blocked and blocked["verdict"] == "not_identified"
    print(blocked["summary"])
    with Path("checkout.csv").open("x", encoding="utf-8", newline="") as output:
        df.to_csv(output, index=False)


if __name__ == "__main__":
    main()
