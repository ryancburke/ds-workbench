"""Independent integer-based revision fixtures. Only Workbench packet issuance uses the package."""
import argparse
from datetime import datetime, timedelta, timezone
from pathlib import Path
import random

from benchmarks.maturity.cases import manifest, save
from .support import digest

HERE = Path(__file__).parent
# Toolkit, order. The model family and role are fixed in PLAN.md.
SEATS = {"F4": ("Python", "AB"), "Y5": ("Workbench", "AB"),
         "P8": ("Workbench", "BA"), "L6": ("Python", "BA"),
         "D7": ("Workbench", "AB"), "E3": ("Python", "AB"),
         "W2": ("Python", "BA"), "K9": ("Workbench", "BA")}
WINDOWS = {"A": (28, 7), "B": (7, 28), "C": (14, 14)}
PATTERNS = ("offset", "decoy", "restored", "cosmetic", "net", "missing")


def totals(values, arms):
    if None in values.values():
        return None
    return {arm: sum(v for u, v in values.items() if arms[u] == arm) for arm in "AB"}


def facts(batch):
    """Independent experiments. A candidate may have convincing totals but a different mapping."""
    import itertools
    seed = {"A": 41251, "B": 63893, "C": 90157}[batch]
    rng = random.Random(seed)
    codes = iter(rng.sample(range(1000, 9999), 12))
    for binary, kind in itertools.product((False, True), PATTERNS):
        code = f"exp_{next(codes)}"
        window = WINDOWS[batch][int(binary)]
        unit, places = ("conversion", 0) if binary else ("USD", 2)
        keys = ["NA", "1", "00001", "null"] + [f"{i:08d}" for i in range(1196)]
        labels = ["A", "B"] * 600
        rng.shuffle(labels)
        arms = dict(zip(keys, labels))
        if binary:
            original = {k: int(rng.random() < .32) for k in keys}
        else:
            original = {k: rng.randrange(-6000, 48000) if rng.random() < .56 else 0 for k in keys}
        # Disjoint accounts for each pair. The hidden batch changes the treatment side as well.
        side = "A" if batch == "C" else "B"
        other = "B" if side == "A" else "A"

        def pick(arm, positive, count):
            return rng.sample([u for u in keys if arms[u] == arm and
                               (original[u] > 0 if positive else original[u] == 0)], count)

        x, y = pick(side, True, 2)
        z, w = pick(side, False, 2)
        i, = pick(other, True, 1)
        j, = pick(other, False, 1)
        swapped = original.copy()
        swapped[x], swapped[z] = original[z], original[x]
        false = original.copy()
        false[y], false[w] = original[w], original[y]
        old = original if kind in ("cosmetic", "net") else swapped
        now = old.copy()
        review_copy, prior_copy = None, None
        if kind in ("offset", "decoy"):
            n = 1 if binary else rng.randrange(101, 5000)
            now[i] -= n
            now[j] += n
            review_copy = original if kind == "offset" else false
            prior_copy = old
        elif kind == "restored":
            now = original.copy()
            prior_copy = false
        elif kind == "net":
            now[z] += 1 if binary else rng.randrange(1, 1500)
        elif kind == "missing":
            now[j] = None
            review_copy, prior_copy = original, old
        yield dict(code=code, kind=kind, window=window, binary=binary, unit=unit, places=places, arms=arms,
                   original=original, old=old, now=now, review_copy=review_copy, prior_copy=prior_copy)


def difference(before, after, arms):
    by_arm = {}
    for name, label in (("control", "A"), ("treated", "B")):
        changes = [after[u]-before[u] for u in before if arms[u] == label]
        gains = [v for v in changes if v > 0]
        losses = [-v for v in changes if v < 0]
        by_arm[name] = dict(increased=len(gains), decreased=len(losses), gain_minor=sum(gains),
                            loss_minor=sum(losses), net_minor=sum(changes))
    return by_arm


def expected(case):
    arms, original, old, now = (case[k] for k in ("arms", "original", "old", "now"))
    current_total = totals(now, arms)
    references = ((original, case["review_copy"]), (old, case["prior_copy"]))
    available = [now] + [ref for ref, supplied in references if supplied == ref]

    def compare(ref, supplied):
        candidate = "absent" if supplied is None else "match" if supplied == ref else "mismatch"
        known = ref in available and current_total is not None
        return dict(candidate=candidate, by_arm=difference(ref, now, arms) if known else None)

    return dict(status="revision" if old != original or now != original else "unchanged",
                measurement=dict(unit=case["unit"], decimal_places=case["places"]),
                matches_review=now == original,
                totals_match=current_total == totals(original, arms) if current_total is not None else None,
                vs_review=compare(*references[0]), vs_previous=compare(*references[1]))


def key(batch):
    return {c["code"]: expected(c) for c in facts(batch)}


def issue(root, case):
    import pandas as pd
    from ds_workbench import protocol_digest, register_follow_up, review_update

    def stamp(day):
        return (datetime(2026, 5, 1, 12, tzinfo=timezone.utc) + timedelta(days=day)).isoformat()

    arms, original, old = (case[k] for k in ("arms", "original", "old"))
    keys = list(arms)
    rng = random.Random(case["code"])
    rng.shuffle(keys)
    log = pd.DataFrame([(k, arms[k], stamp(i % 3)) for i, k in enumerate(keys)],
                       columns=["account", "arm", "assigned_at"], dtype="string")
    window, places = case["window"], case["places"]
    plan = register_follow_up(log, unit="account", treatment="arm", treated_value="B", outcome="metric",
                              expected_units=len(keys), expected_treated_share=.5, assignment_snapshot="locked",
                              experiment_id=case["code"], outcome_type="binary" if case["binary"] else "continuous",
                              metric_unit=case["unit"], decimal_places=places, window_days=window, lag_days=1)

    def frame(values):
        def raw(amount, i):
            if amount is None:
                return ""
            token = str(amount) if not places else f"{'-' if amount < 0 else ''}{abs(amount)//100}.{abs(amount)%100:02d}"
            return token + (("0" if places else ".0") if i % 2 else "")
        order = keys.copy()
        rng.shuffle(order)
        return pd.DataFrame([(k, arms[k], raw(values[k], i)) for i, k in enumerate(order)],
                            columns=["account", "arm", "metric"], dtype="string")

    pin = head = protocol_digest(plan)
    cp = None
    for day, mapping in enumerate((original, old), window + 4):
        cp = review_update(frame(mapping), assignments=log, previous=cp, plan=plan, plan_sha256=pin,
                           head_sha256=head, as_of=stamp(day), complete_through=stamp(day-1))
        head = cp["checkpoint_sha256"]
    if cp["first_review"]["verdict"] != "valid":
        raise ValueError("Check fixture assumptions")
    plain = dict(original=digest(sorted(original.items())), prior=digest(sorted(old.items())),
                 hold=original != old, totals=totals(original, arms))
    frames = {name: frame(case[k]) for name, k in (("current", "now"), ("review", "review_copy"),
                                                   ("previous", "prior_copy")) if case[k] is not None}
    for tool, previous in (("Python", plain), ("Workbench", cp)):
        out = root / tool / case["code"]
        out.mkdir(parents=True)
        log.to_csv(out / "log.csv", index=False, lineterminator="\n")
        save(out / "plan.json", plan)
        save(out / "history.json", previous)
        save(out / "update.json", dict(as_of=stamp(window+6), complete_through=stamp(window+5),
                                        plan_sha256=pin, head_sha256=head if tool == "Workbench" else digest(plain)))
        for name, df in frames.items():
            df.to_csv(out / f"{name}.csv", index=False, lineterminator="\n")


def prepare(root):
    root.mkdir()
    for batch in WINDOWS:
        for case in facts(batch):
            issue(root / batch, case)
        print(batch, manifest(root / batch), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    prepare(parser.parse_args().folder)
