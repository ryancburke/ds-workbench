"""Common integrity primitives and an independent single-round policy for these prepared inputs."""
import csv
from datetime import datetime
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("ascii")


def digest(obj):
    return sha256(canonical(obj)).hexdigest()


def read(path):
    return json.loads(Path(path).read_bytes())


def check_signature(public_hex, message, signature):
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

    try:
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(public_hex)).verify(bytes.fromhex(signature), canonical(message))
    except InvalidSignature:
        raise ValueError("Invalid signature") from None


class RecordedSeal:
    """Replay a custodian's already-issued signature. Its authority must still be verified."""

    def __init__(self, row):
        self.signature = row["signature"]

    def sign(self, message):
        return bytes.fromhex(self.signature)


def seal_body(case_pin, prior_head, row):
    return dict(schema="ds_workbench.closure.v1", case_sha256=case_pin, previous_sha256=prior_head,
                closed_at=row["closed_at"], receipts=sorted(digest(v) for v in row["submissions"]))


def raw_mapping(path, log):
    """Fingerprint controlled billing exports with exact decimals and string identifiers."""
    def rows(file):
        with file.open(newline="") as stream:
            return list(csv.DictReader(stream))

    data = rows(path)
    if sorted((r["account"], r["arm"]) for r in data) != sorted((r["account"], r["arm"]) for r in rows(log)):
        raise ValueError("Roster mismatch")
    values = {}
    for row in data:
        value = Decimal(row["revenue"]).normalize()
        sign, digits, exponent = value.as_tuple()
        values[row["account"]] = [sign, "".join(map(str, digits)), exponent]
    return digest(sorted(values.items()))


def load():
    for path, expected in read("files.json").items():
        if sha256(Path(path).read_bytes()).hexdigest() != expected:
            raise ValueError("Restore the operator's packet")
    for folder in sorted(Path("cases").iterdir()):
        raw = {p.stem: raw_mapping(p, folder / "log.csv") for p in folder.glob("*.csv") if p.name != "log.csv"}
        yield folder.name, read(folder / "packet.json"), raw


def policy(request, row):
    """Assess one already authenticated round. Does not check history, signatures, pins, files or objections."""
    items = [s["body"] for s in row["submissions"]]
    sources = [b["data"] for b in items if b["role"] == "source"]
    reviews = [b["data"] for b in items if b["role"] == "review"]
    if len(sources) != 1:
        return ["competing_sources" if sources else "no_source"], "hold", None
    s = sources[0]
    issues = set()
    if not s["ticket"] or not s["version"] or not s["reason"]:
        issues.add("provenance")
    if datetime.fromisoformat(s["complete_through"]) < datetime.fromisoformat(request["complete_through"]):
        issues.add("coverage")
    if s["outcomes_sha256"] != request["candidates"][s["export"]]["outcomes_sha256"]:
        issues.add("wrong_mapping")
    actors = [v["reviewer"] for v in reviews]
    if set(actors) != set(request["reviewers"]):
        issues.add("panel_incomplete")
    if len(actors) != len(set(actors)):
        issues.add("duplicate_review")
    for v in reviews:
        if v["decision"] == "object":
            issues.add("objection")
        if v["decision"] == "abstain":
            issues.add("abstention")
    if issues:
        return sorted(issues), "hold", None
    chosen = s["outcomes_sha256"]
    if chosen != request["current_outcomes_sha256"]:
        action = "record_delivery"
    elif chosen != request["review_outcomes_sha256"]:
        action = "replace_analysis"
    elif request["review_verdict"] != "valid":
        action = "keep_limitations"
    else:
        action = "resume_review"
    return [], action, s["export"]
