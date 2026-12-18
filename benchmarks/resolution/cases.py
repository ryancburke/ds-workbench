"""Build real held histories. Expected decisions come from scripted facts, never the resolver."""
import argparse
from datetime import datetime, timedelta, timezone
from pathlib import Path
import random

from benchmarks.maturity.cases import manifest, save
from .support import digest

HERE = Path(__file__).parent
# Toolkit, visible batch. The hidden batch is never issued to a recipient.
SEATS = {"F2": ("Python", "A"), "M7": ("Workbench", "A"),
         "R8": ("Workbench", "B"), "D3": ("Python", "B"),
         "V6": ("Workbench", "A"), "B4": ("Python", "A"),
         "N5": ("Python", "B"), "Q9": ("Workbench", "B")}
HANDOFFS = {"H2": ("F2", "D3"), "H4": ("M7", "R8"), "H6": ("B4", "N5"), "H8": ("V6", "Q9")}

# Declare eligibility and blockers independently of the product functions.
DECISIONS = {"restore": "resume_review", "correct": "replace_analysis",
             "redeliver": "record_delivery", "restricted": "keep_limitations"}
COMMON = {"competing": ["competing_sources"], "mismatch": ["wrong_mapping"],
          "lag": ["coverage"], "missing": ["provenance"], "revised": ["stale_review"],
          "partial": ["panel_incomplete"], "split": ["objection"], "owner_vote": ["unexpected_reviewer"],
          "blank": ["incomplete_export"], "abstain": ["abstention"], "repeat": ["duplicate_review"],
          "early": ["chronology"]}
TRANSFER = {"absent": ["no_source"], "owner": ["wrong_owner"], "copy": ["stale_source"],
            "unknown": ["unknown_export"], "thin": ["coverage", "provenance"],
            "stale_split": ["objection", "stale_review"], "double": ["duplicate_review", "panel_incomplete"],
            "unsigned": ["review_record"], "late": ["chronology"], "ghost": ["unexpected_reviewer", "objection"],
            "swapped": ["wrong_mapping"], "lost": ["incomplete_export", "panel_incomplete"]}


def facts(batch):
    rng = random.Random({"A": 61702, "B": 81398, "C": 94215}[batch])
    issues = TRANSFER if batch == "C" else COMMON
    labels = ["ledger", "hotfix", "snapshot"] if batch == "A" else ["staging", "release", "recovery"]
    if batch == "C":
        labels = ["file-7", "export-1", "r9"]
    codes = rng.sample(range(10000, 99999), 16)
    for i, kind in enumerate([*DECISIONS, *issues]):
        names = rng.sample(labels, 3)
        choice = 1 if kind in ("correct", "blank", "lost") else 0
        if kind not in DECISIONS and kind not in ("blank", "lost"):
            choice = rng.randrange(3)
        yield dict(code=f"study_{codes[i]}", batch=batch, names=names, index=i, choice=choice, kind=kind,
                   binary=(i + (batch == "B")) % 2 == 0, days={"A": 7, "B": 28, "C": 14}[batch],
                   expected=dict(action=DECISIONS.get(kind, "hold"), issues=sorted(issues.get(kind, [])),
                                 file=names[choice] if kind in DECISIONS else None))


def key(batch):
    return {f["code"]: f["expected"] for f in facts(batch)}


def stamp(day, hour=12, offset=0):
    t = datetime(2026, 6, 1, hour, tzinfo=timezone.utc) + timedelta(days=day)
    return t.astimezone(timezone(timedelta(hours=offset))).isoformat()


def evidence(f, req):
    k, names, n = f["kind"], f["names"], f["choice"]
    pin = digest(req)
    candidates, panel = req["candidates"], req["reviewers"]
    source = dict(owner=req["owner"], version=f"v{f['index']+43}", ticket=f"ops-{f['code'][-4:]}",
                  reason="Reconciled the adjustments with the authoritative event journal.",
                  request_sha256=pin, export=names[n], outcomes_sha256=candidates[names[n]]["outcomes_sha256"],
                  complete_through=stamp(41), issued_at=stamp(42, 12, 3))
    if k in ("missing", "thin"):
        del source["ticket"]
    if k in ("lag", "thin"):
        source["complete_through"] = stamp(35)
    if k in ("mismatch", "swapped"):
        source["outcomes_sha256"] = candidates[names[(n+1) % 3]]["outcomes_sha256"]
    if k == "unknown":
        source["export"] = "elsewhere"
    if k == "copy":
        source["request_sha256"] = digest("archived request")
    if k == "owner":
        source["owner"] = "downstream"
    reviews = [dict(reviewer=r, source_sha256=digest(source), reviewed_at=stamp(42, 14+j, -4),
                    reason=reason, decision="accept")
               for j, (r, reason) in enumerate(zip(panel, (
                   "I matched account changes to the event journal.",
                   "I independently reproduced the source cutoff.",
                   "I examined the join and the original incident.")))]
    if k in ("revised", "stale_split"):
        source["version"] += "-b"
    if k in ("partial", "lost"):
        reviews.pop()
    if k in ("split", "stale_split"):
        reviews[1].update(decision="object", reason="The rebuild omitted a refunded transaction.")
    if k == "abstain":
        reviews[0].update(decision="abstain", reason="I cannot access the primary ledger.")
    if k == "repeat":
        reviews.append(dict(reviews[-1]))
    if k == "double":
        reviews[-1] = dict(reviews[0])
    if k == "owner_vote":
        reviews.append(dict(reviews[0], reviewer=req["owner"]))
    if k == "ghost":
        reviews.append(dict(reviews[0], reviewer="outsider", decision="object", reason="Check the refunds."))
    if k == "unsigned":
        reviews[-1]["reason"] = " "
    if k == "early":
        reviews[1]["reviewed_at"] = stamp(42, 11, 6)
    if k == "late":
        reviews[0]["reviewed_at"] = stamp(43, 13, -7)
    sources = [] if k == "absent" else [source]
    if k == "competing":
        rival = names[(n+1) % 3]
        sources.append(dict(source, version="v106", export=rival,
                            outcomes_sha256=candidates[rival]["outcomes_sha256"], issued_at=stamp(42, 13)))
        if f["batch"] == "B":
            sources.reverse()
    if f["batch"] != "A":
        reviews.reverse()
    return dict(request_sha256=pin, sources=sources, reviews=reviews, closed_at=stamp(43))


def issue(folder, fact):
    import pandas as pd
    from ds_workbench import investigate_revision, prepare_resolution, register_follow_up, review_update

    rng = random.Random(fact["code"])
    kind, binary = fact["kind"], fact["binary"]
    ids = ["NA", "null", "1", "00001"] + [f"{i:07d}" for i in range(396)]
    rng.shuffle(ids)
    log = pd.DataFrame(dict(account=ids, arm=["control", "offer"] * 200,
                            assigned_at=[stamp(i % 3) for i in range(400)]), dtype="string")
    plan = register_follow_up(
        log, experiment_id=fact["code"], assignment_snapshot="locked", unit="account", treatment="arm",
        treated_value="offer", expected_units=400, expected_treated_share=.1 if kind == "restricted" else .5,
        outcome="metric", outcome_type="binary" if binary else "continuous", window_days=fact["days"], lag_days=1,
        metric_unit="conversion" if binary else "USD", decimal_places=0 if binary else 2)
    original = log[["account", "arm"]].copy()
    original["metric"] = [str(int(rng.random() < .35)) if binary else f"{rng.randrange(600)}.25"
                          for _ in range(400)]
    # Swap outcomes inside arms. Each complete export has identical marginal distributions.
    copies = [original]
    for arm in ("control", "offer"):
        df = original.copy()
        idx = list(df.index[df.arm == arm])
        a = rng.choice(idx)
        b = rng.choice([i for i in idx if df.loc[i, "metric"] != df.loc[a, "metric"]])
        df.loc[[a, b], "metric"] = [original.loc[b, "metric"], original.loc[a, "metric"]]
        copies.append(df)
    shared = dict(plan=plan, assignments=log, plan_sha256=digest(plan))
    cp = None
    head = digest(plan)
    current = copies[1] if kind in ("correct", "redeliver") else original
    for i, frame in enumerate((original, copies[1], current)):
        cp = review_update(frame, **shared, previous=cp, head_sha256=head,
                           as_of=stamp(37+i), complete_through=stamp(36+i))
        head = cp["checkpoint_sha256"]
    if cp["status"] != "revision" or (cp["first_review"]["verdict"] == "valid") != (kind != "restricted"):
        raise ValueError("Unexpected synthetic history")
    shared.update(checkpoint=cp, checkpoint_sha256=head)
    finding = investigate_revision(current, **shared, review_export=original, previous_export=copies[1])
    if kind in ("blank", "lost"):
        copies[1].loc[0, "metric"] = ""
    exports = {}
    folder.mkdir(parents=True)
    for label, frame in zip(fact["names"], copies):
        order = list(frame.index)
        rng.shuffle(order)
        exports[label] = frame.loc[order].reset_index(drop=True)
        exports[label].to_csv(folder / (label + ".csv"), index=False, lineterminator="\n")
    panel = ["risk", "revenue", "audit"] if kind == "split" or fact["index"] % 2 else ["risk", "audit"]
    req = prepare_resolution(exports, **shared, investigation=finding,
                             investigation_sha256=finding["investigation_sha256"], analyst="science",
                             owner="events", reviewers=panel, opened_at=stamp(41, 15))
    ev = evidence(fact, req)
    save(folder / "request.json", req)
    save(folder / "evidence.json", ev)
    save(folder / "pins.json", dict(request_sha256=digest(req), evidence_sha256=digest(ev), checkpoint_sha256=head))


def prepare(root):
    root.mkdir()
    for batch in "ABC":
        for f in facts(batch):
            issue(root / batch / f["code"], f)
        print(batch, manifest(root / batch), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    prepare(parser.parse_args().folder)
