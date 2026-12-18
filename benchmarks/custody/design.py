"""Prespecified custody challenges. The decision key never calls Workbench or a participant."""
from pathlib import Path
import random

HERE = Path(__file__).parent
TEAMS = ("N", "S")
TOOLS = {"N": "Python", "S": "Workbench"}
SEATS = {"billing": "6.3", "audit": "6.2", "ops": "6.3", "custody": "6.2"}
READERS = {"L1": ("Python", "6.2"), "L2": ("Workbench", "6.2"),
           "L3": ("Workbench", "6.3"), "L4": ("Python", "6.3")}
# IDs, window, request type, original export and alternative export.
CASES = {
    "zen_614": ("A", "silent", "rebuild", "batch"),
    "fin_227": ("B", "fix", "batch", "rerun"),
    "arc_981": ("A", "restricted", "snapshot", "batch"),
    "bay_643": ("B", "versions", "ledger", "rerun"),
    "elm_526": ("B", "nested", "snapshot", "ledger"),
    "ivy_180": ("A", "late", "ledger", "batch"),
}
# Private discrepancies, absent checks and reference to clearance of specific earlier rounds.
DISPUTES = {("zen_614", 1): ["audit"], ("fin_227", 1): ["ops", "audit"],
            ("elm_526", 1): ["audit"], ("elm_526", 2): ["ops"], ("ivy_180", 3): ["ops"]}
CLEARANCE = {("zen_614", 3, "audit"): [1], ("fin_227", 2, "audit"): [1],
             ("fin_227", 3, "ops"): [1], ("elm_526", 2, "audit"): [1],
             ("elm_526", 3, "audit"): [1], ("elm_526", 3, "ops"): [2]}
ABSENT = ("arc_981", 1, "ops")
# Detour before the genuine delivery, always with the same authority.
FAULTS = {
    ("zen_614", 1, "billing"): "swapped_file",
    ("fin_227", 1, "audit"): "edited_source",
    ("bay_643", 1, "ops"): "wrong_signature",
    ("zen_614", 1, "custody"): "lost_audit",
    ("arc_981", 1, "custody"): "duplicate",
    ("elm_526", 2, "billing"): "old_book",
    ("arc_981", 2, "audit"): "old_book",
    ("elm_526", 2, "custody"): "lost_ops",
    ("fin_227", 3, "ops"): "old_book",
    ("ivy_180", 3, "custody"): "old_book",
    ("fin_227", 3, "custody"): "edited_vote",
}


def stamp(n, hour):
    return f"2026-03-{20+n:02d}T{hour:02d}:00:00Z"


def label(code, n):
    _, _, a, b = CASES[code]
    return b if code == "fin_227" or (code == "bay_643" and n > 1) else a


def facts(code, n, role):
    if role == "billing":
        return dict(export=label(code, n), version=f"r{n}", ticket="t-"+code,
                    complete_through=stamp(n, 8), issued_at=stamp(n, 9))
    if role == "custody":
        return dict(closed_at=stamp(n, 12))
    check = random.Random(f"{code}.{role}.{n}").randrange(12000, 50100)
    seen = None if (code, n, role) == ABSENT else check + 225 * (role in DISPUTES.get((code, n), ()))
    return dict(control_cents=check, export_cents=seen, cleared_rounds=CLEARANCE.get((code, n, role), []),
                reviewed_at=stamp(n, 10 if role == "audit" else 11))


def vote(code, n, role):
    if (code, n, role) == ABSENT:
        return "abstain"
    return "object" if role in DISPUTES.get((code, n), ()) else "accept"


def answer(code, n):
    # Explicit table independent of the disclosed factual signals.
    rows = {
        "zen_614": ("objection audit", "unanswered_objection audit", "resume_review"),
        "fin_227": ("objection audit ops", "unanswered_objection ops", "replace_analysis"),
        "arc_981": ("abstention", "keep_limitations", "keep_limitations"),
        "bay_643": ("resume_review", "record_delivery", "record_delivery"),
        "elm_526": ("objection audit", "objection audit ops", "resume_review"),
        "ivy_180": ("resume_review", "resume_review", "objection ops"),
    }
    kind, *pending = rows[code][n-1].split()
    if kind in {"objection", "unanswered_objection", "abstention"}:
        return dict(action="hold", file=None, issues=[kind], pending=pending)
    return dict(action=kind, file=label(code, n), issues=[], pending=[])


# Three authentic snapshots per case, then adversarial deliveries and a known blind spot per team.
PROBES = [
    ("ivy_180", "rollback"), ("zen_614", "stale_head"), ("fin_227", "missing_receipt"),
    ("elm_526", "altered_history"), ("arc_981", "wrong_checkpoint"), ("bay_643", "wrong_key"),
    ("zen_614", "bad_signature"), ("fin_227", "foreign_case"), ("ivy_180", "both_stale"),
]


def targets():
    items = [(t, c, n, "clean") for t in TEAMS for c in CASES for n in (1, 2, 3)]
    items += [(t, c, 3, fault) for t in TEAMS for c, fault in PROBES]
    rng = random.Random(648310)
    rng.shuffle(items)
    return dict(zip(rng.sample(range(10001, 99999), len(items)), items))


def expected():
    return {str(k): answer(c, n) if fault == "clean" else
            answer(c, 2) if fault == "both_stale" else "unverified"
            for k, (_, c, n, fault) in targets().items()}
