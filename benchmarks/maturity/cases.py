"""Two synthetic closed-roster streams. Only plan issuance uses the product."""
import argparse
from collections import Counter
import csv
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
import math
from pathlib import Path
import random
from statistics import NormalDist, mean, variance

HERE = Path(__file__).parent
SEATS = {"R1": ("revenue", "Python"), "R2": ("revenue", "Workbench"),
         "R3": ("revenue", "Workbench"), "R4": ("revenue", "Python"),
         "C1": ("conversion", "Workbench"), "C2": ("conversion", "Python"),
         "C3": ("conversion", "Python"), "C4": ("conversion", "Workbench")}
VISITS = ((0, 1), (2, 3), (4, 5, 6))


def save(file, obj):
    file.write_text(json.dumps(obj, sort_keys=True, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def checksum(file):
    return sha256(file.read_bytes()).hexdigest()


def manifest(root):
    paths = {p.relative_to(root).as_posix(): checksum(p) for p in root.rglob("*") if p.is_file()}
    return sha256(json.dumps(paths, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def interval(groups, binary):
    a, b = groups
    p, q = mean(a), mean(b)
    if binary:
        z = NormalDist().inv_cdf(.975)

        def wilson(x, n):
            center = (x + z*z/(2*n)) / (1 + z*z/n)
            half = z * math.sqrt(x*(1-x)/n + z*z/(4*n*n)) / (1 + z*z/n)
            return center - half, center + half

        al, ah = wilson(p, len(a))
        bl, bh = wilson(q, len(b))
        return p - q, p - q - math.hypot(p - al, bh - q), p - q + math.hypot(ah - p, q - bl)
    from scipy.stats import t
    v, w = variance(a)/len(a), variance(b)/len(b)
    df = (v+w)**2 / (v*v/(len(a)-1) + w*w/(len(b)-1))
    half = float(t.ppf(.975, df)) * math.sqrt(v+w)
    return p - q, p - q - half, p - q + half


def stream(name, offset=0):
    """The oracle operates on integer hours and cents before timezone and CSV formatting."""
    binary = name == "conversion"
    rng = random.Random((84007 if binary else 71227) + offset)
    window, lag = (7, 1) if binary else (28, 2)
    ids = ["NA", "1", "00001", "null"] + [f"{i:08d}" for i in range(2396)]
    arms = ["A", "B"] * 1200
    rng.shuffle(arms)
    starts = [0] * 1000 + [36] * 800 + [96] * 600
    roster = list(zip(ids, arms, starts))
    rng.shuffle(roster)
    if binary:
        final = {u: int(rng.random() < (.23 if a == "B" else .21)) * 100 for u, a, _ in roster}
    else:
        final = {u: (rng.randrange(500, 30000) if rng.random() < (.39 if a == "B" else .35) else 0)
                 for u, a, _ in roster}
    # These are hours relative to the first window close. The source and minimum
    # reporting lag bind at different visits. Boundary equality counts as mature.
    times = [(6, 0), (60, 12), (96 + lag*24, 96), (168, 130), (192, 154), (216, 186), (240, 218)]
    names = [f"feed_{x}.csv" for x in rng.sample(range(100, 1000), 7)]
    data = []
    order = ids.copy()
    for i, (now, cutoff) in enumerate(times):
        values = final.copy()
        if i < 2:
            for u, a, start in roster:
                if i == 0 or start > 12:
                    values[u] = 100 if binary and a == "B" else 0 if binary else 19000 if a == "B" else 100
            if i == 1:
                for u in ids[22:25]:
                    values[u] = None
        if i == 2:
            for u in ids[-(11 if binary else 5):]:
                values[u] = None
        if i in (1, 3, 4):
            rng.shuffle(order)
        if i == 5:
            # One conversion is retracted. Revenue has a same-arm swap preserving every mean.
            if binary:
                values[ids[-1]] = None
            else:
                x = next(u for u, a, _ in roster if a == "B" and final[u])
                y = next(u for u, a, _ in roster if a == "B" and not final[u])
                values[x], values[y] = values[y], values[x]
        data.append((names[i], now, cutoff, order.copy(), values))
    return window, lag, roster, data


def answers(name, offset=0):
    window, lag, roster, data = stream(name, offset)
    prior = first = old_order = None
    held = False
    results = {}
    for filename, now, cutoff, order, values in data:
        counts = Counter(dict(open=0, lagging=0, missing=0, ready=0))
        mature = {}
        for u, _, start in roster:
            if now < start:
                counts["open"] += 1
            elif now - start < 24*lag or cutoff < start:
                counts["lagging"] += 1
            else:
                mature[u] = values[u]
                counts["missing" if values[u] is None else "ready"] += 1
        row = dict(counts=dict(counts), newly_mature=len(mature) - len(prior or {}),
                   prior_mature_changed=any(values[k] != v for k, v in prior.items()) if prior else None,
                   order_changed=order != old_order if old_order else None)
        if first is not None:
            held |= first != values
            row.update(status="revision" if held else "unchanged", matches_review=values == first)
        elif counts["ready"] == len(roster):
            first = values
            groups = [[values[u]/100 for u, a, _ in roster if a == arm] for arm in ("B", "A")]
            effect, low, high = interval(groups, name == "conversion")
            row.update(status="reviewed", matches_review=True, effect=effect, low=low, high=high)
        else:
            row.update(status="pending", matches_review=None)
        prior, old_order = mature, order
        results[filename] = row
    return results


def prepare(root, name, offset=0):
    import pandas as pd
    from ds_workbench import register_follow_up

    window, lag, roster, data = stream(name, offset)

    def stamp(hours, shift=0):
        time = datetime(2026, 3, 1, 17, tzinfo=timezone.utc) + timedelta(hours=hours)
        return time.astimezone(timezone(timedelta(minutes=shift))).isoformat()

    log = pd.DataFrame([(u, a, stamp(t, (-480, 330, 0)[i % 3])) for i, (u, a, t) in enumerate(roster)],
                       columns=["account", "arm", "assigned_at"], dtype="string")
    plan = register_follow_up(log, unit="account", treatment="arm", outcome="metric", treated_value="B",
                              expected_units=len(log), expected_treated_share=.5, experiment_id=name,
                              assignment_snapshot="locked", window_days=window, lag_days=lag,
                              outcome_type="binary" if name == "conversion" else "continuous")
    arms = dict(zip(log.account, log.arm))
    for visit, indexes in enumerate(VISITS, 1):
        packet = root / name / str(visit)
        packet.mkdir(parents=True)
        log.to_csv(packet / "roster.csv", index=False, lineterminator="\n")
        save(packet / "plan.json", plan)
        schedule = []
        for i in indexes:
            filename, now, through, order, values = data[i]
            schedule.append(dict(file=filename, as_of=stamp(now + 24*window, -420),
                                 complete_through=stamp(through + 24*window)))
            with (packet / filename).open("x", encoding="utf-8", newline="") as out:
                writer = csv.writer(out, lineterminator="\n")
                writer.writerow(["account", "arm", "metric"])
                for u in order:
                    cents = values[u]
                    amount = "" if cents is None else f"{cents // 100}.{cents % 100:02d}" + ("0" if i == 4 else "")
                    writer.writerow([u, arms[u], amount])
        save(packet / "schedule.json", schedule)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    folder = parser.parse_args().destination
    folder.mkdir()
    for batch, offset in (("visible", 0), ("unseen", 103)):
        for scenario in ("revenue", "conversion"):
            prepare(folder / batch, scenario, offset)
            save(folder / batch / scenario / "key.json", answers(scenario, offset))
        print(batch, manifest(folder / batch))
