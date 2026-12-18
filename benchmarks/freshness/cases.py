"""Prespecified outcomes independent of the trial programs and the product."""
from pathlib import Path
from .kit import digest

HERE = Path(__file__).parent
WRITERS = {"A1": ("Python", "6.3"), "A2": ("Workbench", "6.3"),
           "A3": ("Workbench", "6.2"), "A4": ("Python", "6.2")}
READERS = {"R1": ("Workbench", "6.2"), "R2": ("Python", "6.2"),
           "R3": ("Python", "6.3"), "R4": ("Workbench", "6.3")}
ROLES = ("publisher", "witness")
# The first agreement A splits. B disputes it, C resolves it. X and Y follow another branch.
PARENT = {"A": None, "B": "A", "C": "B", "X": "A", "Y": "X"}
ACTION = {"A": "resume_review", "B": "hold", "C": "resume_review", "X": "resume_review", "Y": "resume_review"}
# Candidate snapshot, publisher position, witness position, interruption, expected decision.
STOP = "unverified"
TRIALS = [
    ("A", "A", "A", "first", "resume_review"),
    ("A", "B", "A", "behind", STOP),
    ("A", "B", "B", "old_pair", STOP),
    ("B", "B", "B", "publisher_down", STOP),
    ("B", "B", "B", "witness_down", STOP),
    ("B", "B", "B", "late", STOP),
    ("B", "B", "B", "restored", "hold"),
    ("A", "A", "A", "both_rewound", STOP),
    ("X", "X", "X", "equal_fork", STOP),
    ("Y", "Y", "Y", "longer_fork", STOP),
    ("B", "B", "X", "split", STOP),
    ("X", "B", "B", "losing_branch", STOP),
    ("B", "B", "B", "replay", STOP),
    ("C", "C", "C", "bad_signature", STOP),
    ("C", "C", "C", "damaged_intake", STOP),
    ("C", "C", "C", "offline", STOP),
    ("C", "C", "C", "clear", "resume_review"),
    ("A", "A", "A", "new_reader", "resume_review"),
]


def generate():
    """Fresh controlled histories use the installed product only to issue the signed inputs."""
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from benchmarks.evidence.cases import billing, stamp
    from ds_workbench import close_round, sign_source, sign_review, start_collection

    req, plan, log, exports = billing(dict(code="taxi_357", batch="B", story="late", labels=["ledger", "rerun"]))
    keys = {k: Ed25519PrivateKey.generate() for k in ("billing", "ops", "audit", "custody")}
    public = {k: v.public_key().public_bytes_raw().hex() for k, v in keys.items()}
    head = req["checkpoint_sha256"]
    book = start_collection(req, request_sha256=digest(req), checkpoint_sha256=head,
                            custodian="custody", public_keys=public)
    pin = digest(book["case"])
    initial = (book, dict(case_sha256=pin, checkpoint_sha256=head, head_sha256=pin, receipts=[]))
    out = {}
    objection = None
    for name, parent in PARENT.items():
        book, pins = out[parent] if parent else initial
        day = 21 + len(book["rounds"])
        item = sign_source(book, exports["ledger"], assignments=log, plan=plan, export="ledger",
                           signing_key=keys["billing"], version="v"+name.lower(), ticket="ops-902",
                           reason="Reconciled the ledger.", issued_at=stamp(day, 9),
                           complete_through=stamp(day, 8), **pins)
        items = [item]
        for role in ("audit", "ops"):
            dispute = name == "B" and role == "ops"
            refs = [objection] if name == "C" and role == "ops" else []
            reason = "Unsettled refund." if dispute else "Verified refund reversal." if refs else "Totals reconcile."
            review = sign_review(book, item, reviewer=role, signing_key=keys[role], reason=reason,
                                 decision="object" if dispute else "accept", addresses=refs,
                                 reviewed_at=stamp(day, 10), **pins)
            if dispute:
                objection = digest(review)
            items.append(review)
        ids = list(map(digest, items))
        new = close_round(book, items, signing_key=keys["custody"], submission_receipts=ids,
                          closed_at=stamp(day, 12), **pins)
        out[name] = new, dict(pins, head_sha256=digest(new["rounds"][-1]), receipts=pins["receipts"]+ids)
    return out
