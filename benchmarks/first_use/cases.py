"""Synthetic closed populations. No analysis dependency."""
from datetime import datetime, timedelta, timezone
from random import Random

from benchmarks.business.cases import table


def shops(root, *, seed=864137):
    rng = Random(seed)
    ledger, close = [], []
    for i, key in enumerate(rng.sample(range(10000, 99999), 1800)):
        identity, variant = f"s{key}", "priority" if i % 2 else "standard"
        ledger.append([identity, variant])
        orders = rng.randrange(1, 7) if rng.random() < (.60 if i % 2 else .5) else 0
        cents = sum(rng.randint(-250, 1689) for _ in range(orders))
        close.append([identity, variant, f"{cents/100:.2f}", orders])
    rng.shuffle(close)
    table(root/"ledger.csv", ["shop", "variant"], ledger)
    table(root/"settled.csv", ["shop", "variant", "margin_21d", "orders"], close)
    return close


def rebuilds(root, original, *, good="lake", seed=715019):
    rng = Random(seed)
    for name in ("river", "lake"):
        data = [r.copy() for r in original]
        if name != good:
            for arm, n in (("standard", 2), ("priority", 3)):
                choices = [r for r in data if r[1] == arm and r[3] == 3][:n]
                amounts = [r[2] for r in choices]
                assert len(set(amounts)) == n
                for row, value in zip(choices, amounts[1:] + amounts[:1]):
                    row[2] = value
        rng.shuffle(data)
        table(root/(name+".csv"), ["shop", "variant", "margin_21d", "orders"], data)


def dashboards(root):
    rng = Random(86519)
    start = datetime(2026, 11, 1, 12, tzinfo=timezone.utc)
    log, clean = [], []
    for i, key in enumerate(rng.sample(range(10000, 99999), 1200)):
        identity, arm = f"w{key}", "AB"[i % 2]
        stamp = start + timedelta(days=i//100)
        log.append([identity, arm, stamp.isoformat()])
        clean.append([identity, arm, int(rng.random() < (.59 if i % 2 else .41))])
    first = [r.copy() for r in clean]
    first[20] = first[6].copy()
    first[20][1] = "B"  # Repeated and mislabeled. One affected assignment.
    first[37] = first[103].copy()
    first[173][1] = "A"
    first[240][1] = "B"
    rng.shuffle(clean)
    rng.shuffle(first)
    table(root/"ledger.csv", ["workspace", "arm", "assigned_at"], log)
    for name, rows in (("wed", first), ("thu", clean)):
        table(root/(name+".csv"), ["workspace", "arm", "activated_14d"], rows)
