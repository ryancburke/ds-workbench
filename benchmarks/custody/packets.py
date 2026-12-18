"""Only the owner's seat receives exports. The two reviewers never see each other's incoming statements."""
from copy import deepcopy
import json
from pathlib import Path
import shutil

from benchmarks.evidence.support import digest, read
from benchmarks.maturity.cases import save
from .design import CASES, FAULTS, HERE, READERS, TOOLS, facts, label, targets


def prepare(root):
    from benchmarks.evidence.cases import billing

    for code, (batch, story, a, b) in CASES.items():
        req, plan, log, frames = billing(dict(code=code, batch=batch, story=story, labels=(a, b)))
        base = root / "base" / code
        base.mkdir(parents=True)
        save(base / "request.json", req)
        save(base / "plan.json", plan)
        log.to_csv(base / "log.csv", index=False)
        for name, frame in frames.items():
            frame.iloc[::-1].to_csv(base / (name + ".csv"), index=False)


def attach(folder, tool, role):
    folder.mkdir(parents=True)
    for name in ("POLICY.md", tool + ".md", "reader.md" if role == "reader" else "TASK.md"):
        path = "REFERENCE.md" if name == tool + ".md" else name
        shutil.copyfile(HERE / name, folder / path)
    shutil.copyfile(HERE.parent / "evidence" / "support.py", folder / "support.py")
    if role != "reader":
        shutil.copyfile(HERE / "preview.py", folder / "preview.py")
        spec = "panel" if role in ("audit", "ops") else role
        (folder / "ROLE.md").write_text(f"Your registered role is **{role}**.\n\n" + (HERE / (spec+".md")).read_text())


def trial_id(code, n, role, fault):
    return digest([code, n, role, fault])[:12]


def packet(root, code, n, role, book, pins, intake, items, fault=None):
    """Build the delivery and the independent inputs from distinct records."""
    t = dict(pins=deepcopy(pins), intake=sorted(intake.values()), local=facts(code, n, role))
    p = dict(book=deepcopy(book))
    trial = trial_id(code, n, role, fault)
    paths = {}
    if role == "billing":
        base = root / "base" / code
        name = (CASES[code][3] if fault == "swapped_file" else label(code, n))
        p.update(plan=read(base / "plan.json"), log=f"visits/{trial}/log.csv", file=f"visits/{trial}/export.csv")
        paths = {p["log"]: base / "log.csv", p["file"]: base / (name+".csv")}
    elif role in ("audit", "ops"):
        t["intake"] = [intake["billing"]]
        p["source"] = deepcopy(items["billing"])
        if fault == "edited_source":
            p["source"]["body"]["data"]["ticket"] = "t-changed"
        if fault == "wrong_signature":
            p["source"]["signature"] = "00"*64
    else:
        p["submissions"] = [deepcopy(items[k]) for k in ("ops", "billing", "audit") if fault != "lost_"+k]
        if fault == "duplicate":
            p["submissions"].append(deepcopy(items["billing"]))
        if fault == "edited_vote":
            p["submissions"][0]["body"]["data"]["reason"] = "Replaced in transit"
    if fault == "old_book":
        p["book"]["rounds"].pop()
    return trial, p, t, paths


def attempts(n, role):
    for code in CASES:
        if (code, n, role) in FAULTS:
            yield code, FAULTS[code, n, role]
        yield code, None


def write_visit(seat, trial, p, t, paths):
    folder = seat / "visits" / trial
    folder.mkdir(parents=True)
    save(folder / "packet.json", p)
    save(folder / "trust.json", t)
    for name, source in paths.items():
        shutil.copyfile(source, seat / name)


def reader_packets(snapshots):
    deliveries, authority, priority = {}, {}, []
    for key, (team, code, n, fault) in targets().items():
        book, pins = deepcopy(snapshots[team, code, n])
        enclosed = deepcopy(pins)
        if fault in ("rollback", "both_stale"):
            book, enclosed = deepcopy(snapshots[team, code, 2])
            if fault == "both_stale":
                pins = deepcopy(enclosed)
        elif fault == "stale_head":
            pins["head_sha256"] = snapshots[team, code, 2][1]["head_sha256"]
        elif fault == "missing_receipt":
            pins["receipts"].pop()
        elif fault == "altered_history":
            book["rounds"][0]["submissions"][0]["body"]["data"]["reason"] = "Edited after review"
        elif fault == "wrong_checkpoint":
            pins["checkpoint_sha256"] = digest("new delivery")
        elif fault == "wrong_key":
            book["case"]["public_keys"]["ops"] = book["case"]["public_keys"]["audit"]
        elif fault == "bad_signature":
            book["rounds"][-1]["signature"] = "00"*64
            pins["head_sha256"] = digest(book["rounds"][-1])
            enclosed = deepcopy(pins)
        elif fault == "foreign_case":
            pins["case_sha256"] = snapshots[team, "zen_614", n][1]["case_sha256"]
        deliveries[str(key)] = dict(book=book, enclosed_register=enclosed)
        authority[str(key)] = pins
        if team == "N" and fault in ("rollback", "bad_signature") or (
                team == "S" and fault == "clean" and (code, n) in
                {("zen_614", 2), ("elm_526", 3), ("ivy_180", 3), ("fin_227", 3)}):
            priority.append(str(key))
    return deliveries, authority, sorted(priority)


def issue_reader(folder, reader, snapshots):
    attach(folder, READERS[reader][0], "reader")
    for name, obj in zip(("delivery", "registry", "priority"), reader_packets(snapshots)):
        save(folder / (name + ".json"), obj)
