"""Independent per-round expectations. Only fixture issuance needs the installed product."""
import argparse
from copy import deepcopy
from pathlib import Path
import random

from benchmarks.maturity.cases import manifest, save
from .support import canonical, digest, seal_body

HERE = Path(__file__).parent
SEATS = {"F7": ("Python", "A"), "P6": ("Workbench", "A"),
         "L8": ("Workbench", "B"), "M4": ("Python", "B"),
         "U3": ("Python", "B"), "V2": ("Workbench", "B"),
         "R9": ("Workbench", "A"), "D5": ("Python", "A")}
SUCCESSORS = {"H1": ("F7", "M4"), "H2": ("P6", "L8"), "H3": ("U3", "D5"), "H4": ("V2", "R9")}
STORIES = ("silent", "both", "nested", "late", "versions", "fix", "restricted", "gap",
           "omitted", "forged", "swap", "stale")


def hold(issue, *pending):
    return dict(action="hold", file=None, issues=[issue], pending=sorted(pending))


def agreed(action, label):
    return dict(action=action, file=label, issues=[], pending=[])


def facts(batch):
    rng = random.Random({"A": 41682, "B": 76545}[batch])
    numbers = rng.sample(range(10000, 99999), len(STORIES))
    for i, story in enumerate(STORIES):
        labels = rng.sample(["extract", "rebuild"] if batch == "A" else ["recovery", "snapshot"], 2)
        first, second = labels
        x, y = ("audit", "ops") if batch == "A" else ("ops", "audit")
        resume = agreed("resume_review", first)
        correction = agreed("replace_analysis", second)
        covered = agreed("keep_limitations", first)
        objection, still = "objection", "unanswered_objection"
        answers = {
            "silent": [hold(objection, x), hold(still, x), resume, hold(objection, y)],
            "both": [hold(objection, x, y), hold(still, y), resume, resume],
            "nested": [hold(objection, x), hold(objection, x, y), hold(still, x), resume],
            "late": [resume, hold(objection, y), hold(still, y), resume],
            "versions": [hold("competing_sources", x), hold(still, x), agreed("record_delivery", second), resume],
            "fix": [correction, agreed("record_delivery", first), correction, hold("competing_sources")],
            "restricted": [hold("coverage"), hold("duplicate_review"), covered, covered],
            "gap": [hold("panel_incomplete"), hold("abstention"), hold("provenance"), resume],
        }
        yield dict(code=f"bill_{numbers[i]}", batch=batch, story=story, labels=labels, x=x, y=y,
                   expected=answers.get(story, ["unverified"]*4))


def key(batch, visit):
    return {f["code"]: f["expected"][visit-1] for f in facts(batch)}


def stamp(day, hour=12):
    return f"2026-03-{day:02d}T{hour:02d}:00:00Z"


def billing(f):
    import pandas as pd
    from ds_workbench import investigate_revision, prepare_resolution, register_follow_up, review_update

    rng = random.Random(f["code"])
    ids = ["NA", "null", "00001", "1"] + [f"{i:07d}" for i in range(396)]
    rng.shuffle(ids)
    log = pd.DataFrame(dict(account=ids, arm=["A", "B"]*200, assigned_at="2026-01-03T12:00:00Z"), dtype="string")
    plan = register_follow_up(log, experiment_id=f["code"], assignment_snapshot="locked", unit="account",
                              treatment="arm", treated_value="B", expected_units=400,
                              expected_treated_share=.1 if f["story"] == "restricted" else .5,
                              window_days=7 if f["batch"] == "A" else 28, lag_days=1, outcome="revenue",
                              outcome_type="continuous", metric_unit="USD", decimal_places=2)
    original = log[["account", "arm"]].copy()
    original["revenue"] = [f"{rng.randrange(-20, 620)}.25" for _ in range(400)]
    other = original.copy()
    i = rng.randrange(0, 400)
    j = rng.choice([n for n in range(i % 2, 400, 2) if original.loc[n, "revenue"] != original.loc[i, "revenue"]])
    other.loc[[i, j], "revenue"] = [original.loc[j, "revenue"], original.loc[i, "revenue"]]
    inputs = dict(assignments=log, plan=plan, plan_sha256=digest(plan))
    head, cp = digest(plan), None
    current = other if f["story"] == "fix" else original
    for day, frame in enumerate((original, other, current), 15):
        cp = review_update(frame, **inputs, previous=cp, head_sha256=head,
                           as_of=stamp(day), complete_through=stamp(day-1))
        head = cp["checkpoint_sha256"]
    inputs.update(checkpoint=cp, checkpoint_sha256=head)
    finding = investigate_revision(current, **inputs, review_export=original, previous_export=other)
    exports = dict(zip(f["labels"], (original, other)))
    req = prepare_resolution(exports, **inputs, investigation=finding, investigation_sha256=digest(
        {k: v for k, v in finding.items() if k != "investigation_sha256"}), analyst="science",
        owner="billing", reviewers=["audit", "ops"], opened_at=stamp(18))
    return req, plan, log, exports


def statements(f, visit, book, pins, plan, log, exports, keys, objections):
    from ds_workbench import sign_review, sign_source

    k, day = f["story"], 19+visit
    x, y = f["x"], f["y"]
    labels = f["labels"]
    choice = int((k == "fix" and visit != 2) or (k == "versions" and visit in (2, 3)))

    def source(name):
        return sign_source(book, exports[name], assignments=log, plan=plan, export=name,
                           signing_key=keys["billing"], version=f"v{visit}-{name}",
                           ticket="" if (k, visit) == ("gap", 3) else "ops-"+f["code"][-5:],
                           reason="Reconciled the extract with the settlement journal.",
                           complete_through=stamp(12 if (k, visit) == ("restricted", 1) else day, 8),
                           issued_at=stamp(day, 9), **pins)

    primary = source(labels[choice])
    rows = [primary]
    if (k, visit) in (("versions", 1), ("fix", 4)):
        rows.append(source(labels[1-choice]))
    # Each fact prescribes signed events. The answer table above does not call Workbench.
    challenges = {("silent", 1): [x], ("silent", 4): [y], ("both", 1): [x, y],
                  ("nested", 1): [x], ("nested", 2): [y], ("late", 2): [y], ("versions", 1): [x],
                  ("omitted", 1): [x]}
    addressed = {("silent", 3): x, ("both", 2): x, ("both", 3): y, ("nested", 2): x,
                 ("nested", 3): y, ("nested", 4): x, ("late", 4): y, ("versions", 3): x}
    actors = [x] if (k, visit) == ("gap", 1) else [x, y]
    if (k, visit) == ("restricted", 2):
        actors.append(y)
    for i, actor in enumerate(actors):
        vote = "object" if actor in challenges.get((k, visit), []) else "accept"
        if actor == x and (k, visit) == ("gap", 2):
            vote = "abstain"
        answers = [objections[actor]] if addressed.get((k, visit)) == actor else []
        reason = "I matched the upstream journal." if not answers else "I reconciled the disputed debit to its reversal."
        if vote == "object":
            reason = "The debit may have been counted twice." if actor == x else "Investigate the delayed refund."
        if vote == "abstain":
            reason = "The incident log is unavailable to me."
        item = sign_review(book, primary, reviewer=actor, signing_key=keys[actor], decision=vote,
                           reason=reason, reviewed_at=stamp(day, 10+i), addresses=answers, **pins)
        rows.append(item)
        if vote == "object":
            objections[actor] = digest(item)
    return rows


def disputed(packet, f, visit, keys):
    """Alter only delivered copies. Preserve authoritative histories for subsequent visits."""
    k = f["story"]
    row, pins = packet["incoming"], packet["current"]
    prior = packet["previous"]
    items = row["submissions"]
    if k == "omitted":
        # A registered submission is absent, including an actual objection on the first day.
        items.remove(next(s for s in items if s["body"]["data"].get("reviewer") == f["x"]))
    if k == "forged":
        # Re-seal and re-register around an inauthentic reviewer signature.
        vote = next(s for s in items if s["body"]["data"].get("reviewer") == f["y"])
        vote["signature"] = keys["billing"].sign(canonical(vote["body"])).hex()
        items.sort(key=digest)
        packet["intake"] = sorted(map(digest, items))
        pins["receipts"] = prior["receipts"] + packet["intake"]
        seal = seal_body(prior["case_sha256"], prior["head_sha256"], row)
        row["signature"] = keys["custody"].sign(canonical(seal)).hex()
        pins["head_sha256"] = digest(row)
    if k == "swap" and visit == 3:
        packet["book"]["rounds"][0]["submissions"][0]["body"]["data"]["reason"] = "Silently changed."
    if k == "swap" and visit == 4:
        items[0] = deepcopy(packet["book"]["rounds"][0]["submissions"][0])
    if k == "stale":
        if visit == 1:
            pins["checkpoint_sha256"] = digest("new delivery")
        elif visit == 2:
            pins["case_sha256"] = digest("new request")
        elif visit == 3:
            packet["incoming"] = packet["book"]["rounds"].pop()
        else:
            row["closed_at"] = stamp(19+visit, 14)
            seal = seal_body(prior["case_sha256"], prior["head_sha256"], row)
            row["signature"] = keys["custody"].sign(canonical(seal)).hex()


def issue(root, f):
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from ds_workbench import start_collection, close_round

    req, plan, log, exports = billing(f)
    keys = {k: Ed25519PrivateKey.generate() for k in ("billing", "audit", "ops", "custody")}
    public = {k: key.public_key().public_bytes_raw().hex() for k, key in keys.items()}
    head = req["checkpoint_sha256"]
    book = start_collection(req, request_sha256=digest(req), checkpoint_sha256=head,
                            custodian="custody", public_keys=public)
    pin = digest(book["case"])
    pins = dict(case_sha256=pin, checkpoint_sha256=head, head_sha256=pin, receipts=[])
    objections = {}
    for visit in range(1, 5):
        rows = statements(f, visit, book, pins, plan, log, exports, keys, objections)
        receipts = sorted(map(digest, rows))
        new = close_round(book, rows, submission_receipts=receipts,
                          signing_key=keys["custody"], closed_at=stamp(19+visit, 13), **pins)
        current = dict(pins, head_sha256=digest(new["rounds"][-1]), receipts=pins["receipts"]+receipts)
        packet = deepcopy(dict(book=book, previous=pins, incoming=new["rounds"][-1], current=current, intake=receipts))
        disputed(packet, f, visit, keys)
        out = root / str(visit) / f["code"]
        out.mkdir(parents=True)
        save(out / "packet.json", packet)
        if visit < 3:
            log.to_csv(out / "log.csv", index=False, lineterminator="\n")
            for label, frame in exports.items():
                target = frame if f["story"] != "swap" else next(d for k, d in exports.items() if k != label)
                target.iloc[::-1].to_csv(out / (label+".csv"), index=False, lineterminator="\n")
        book, pins = new, current


def prepare(root):
    root.mkdir()
    for batch in "AB":
        for f in facts(batch):
            issue(root / batch, f)
        print(batch, manifest(root / batch), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    prepare(parser.parse_args().folder)
