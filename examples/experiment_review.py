"""Generate three synthetic files for the offline registration and review demo."""
from pathlib import Path

import numpy as np
import pandas as pd


def main():
    outputs = [Path(name) for name in ("assignments.csv", "checkout.csv", "swapped.csv")]
    if any(path.exists() for path in outputs):
        raise SystemExit("Run in a fresh directory. Existing example files are preserved.")

    rng = np.random.default_rng(42)
    variant = rng.permutation(["A", "B"] * 1000)
    log = pd.DataFrame({"user_id": [f"u{i:05d}" for i in range(len(variant))], "variant": variant})
    log.to_csv(outputs[0], mode="x", index=False)

    revenue = rng.gamma(4, 5, size=len(variant)) + 1.5 * (variant == "B")
    frame = log.assign(revenue_30d=revenue.round(2))
    frame.to_csv(outputs[1], mode="x", index=False)
    swapped = frame.assign(variant=frame.variant.map({"A": "B", "B": "A"}))
    swapped.to_csv(outputs[2], mode="x", index=False)
    print("Created assignments.csv, checkout.csv and swapped.csv with 2,000 synthetic users each.")


if __name__ == "__main__":
    main()
