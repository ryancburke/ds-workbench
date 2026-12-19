"""Two live custodians, competing writers, crash recovery and retained reader checkpoints."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import json
import sqlite3
from threading import Barrier, Event
import time

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
import pytest

from ds_workbench import FreshnessError, RegisterStore, protocol_digest, register_trust, verify_collection
from ds_workbench.follow_up_cli import main
from tests import test_evidence

signed_case = test_evidence.case


def fault(code, fn, *args, **kwargs):
    with pytest.raises(FreshnessError) as err:
        fn(*args, **kwargs)
    assert err.value.code == code


class Deployment:
    def __init__(self, path, case, *, protected=False):
        self.path = path
        start, pins, info = case
        keys = self.keys = {r: Ed25519PrivateKey.generate() for r in ("publisher", "witness")}
        if protected:
            keys["registrar"] = Ed25519PrivateKey.generate()
        self.trust = register_trust(start, case_sha256=pins["case_sha256"],
                                    checkpoint_sha256=pins["checkpoint_sha256"],
                                    **{r+"_key": k.public_key().public_bytes_raw().hex() for r, k in keys.items()})
        self.stores = self.enroll("original")
        if not protected:
            self.reader = RegisterStore.create(path/"reader", role="reader", trust=self.trust, allow_legacy=True)

        def extend(book, register, day, vote):
            args = (book, register, info)
            signed = test_evidence.panel(*args, day, test_evidence.source(*args, day), votes=(vote, "accept"))
            return test_evidence.commit(*args, day, signed)[:2]

        self.a = extend(start, pins, 21, "accept")
        self.b = extend(*self.a, 22, "object")
        self.other = extend(*self.a, 22, "accept")
        self.later = extend(*self.other, 23, "accept")

    def enroll(self, prefix):
        return {r: RegisterStore.create(self.path/(prefix+r), role=r, trust=self.trust) for r in self.keys}

    def publish(self, pair, stores=None):
        book, pins = pair
        stores = stores or self.stores
        approval = stores["publisher"].publish(book, register=pins, signing_key=self.keys["publisher"])
        witness = stores["witness"].publish(book, register=pins, signing_key=self.keys["witness"], approval=approval)
        if "registrar" in stores:
            return stores["registrar"].publish(book, register=pins, signing_key=self.keys["registrar"],
                                                approval=dict(publisher=approval, witness=witness))
        return witness

    def query(self, nonce, stores=None):
        return {r: (stores or self.stores)[r].respond(nonce, signing_key=k) for r, k in self.keys.items()}

    def verify(self, pair, query=None, **kw):
        return self.reader.verify_current(pair[0], register=pair[1], query=query or self.query, **kw)


@pytest.fixture()
def lab(tmp_path, signed_case):
    return Deployment(tmp_path, signed_case)


@pytest.fixture()
def protected(tmp_path, signed_case):
    return Deployment(tmp_path, signed_case, protected=True)


def test_old_pair_stops_working_on_reopening_and_witness_outage(lab):
    fault("unavailable", lab.verify, lab.a)
    lab.publish(lab.a)
    old = lab.verify(lab.a)
    assert old["action"] == "resume_review" and "Publisher and witness agreed" in old._repr_html_()
    assert "Freshness unverified" in str(verify_collection(lab.a[0], **lab.a[1]))
    book, pins = lab.b
    args = dict(register=pins, signing_key=lab.keys["publisher"])
    first = lab.stores["publisher"].publish(book, **args)
    assert lab.stores["publisher"].publish(book, **args) == first
    fault("diverged", lab.verify, lab.a)
    fault("diverged", lab.verify, lab.b)
    receipt = lab.publish(lab.b)
    assert receipt == lab.publish(lab.b)
    fault("superseded", lab.verify, lab.a)
    fault("proof", lab.verify, lab.a, lambda _: old["freshness"]["responses"])
    latest = lab.verify(lab.b)
    assert latest["action"] == "hold" and latest["issues"] == ["objection"]
    assert latest["freshness"]["responses"] != lab.verify(lab.b)["freshness"]["responses"]


def test_two_writers_commit_only_one_branch_and_recover_missing_ack(lab):
    lab.publish(lab.a)
    gate = Barrier(2)

    def attempt(pair):
        candidate = RegisterStore(lab.path/"originalpublisher", role="publisher", trust=lab.trust)
        gate.wait(5)
        try:
            return candidate.publish(pair[0], register=pair[1], signing_key=lab.keys["publisher"])
        except FreshnessError as exc:
            return exc.code

    pairs = [lab.b, lab.other]
    with ThreadPoolExecutor(2) as pool:
        outcomes = list(pool.map(attempt, pairs))
    assert outcomes.count("conflict") == 1
    lost = outcomes.index("conflict")
    failure, win = pairs[lost], pairs[1-lost]
    fault("publication", lab.stores["witness"].publish, failure[0], register=failure[1],
          approval=outcomes[1-lost], signing_key=lab.keys["witness"])
    lab.publish(win)
    assert lab.verify(win)["head_sha256"] == win[1]["head_sha256"]
    fault("superseded", lab.verify, failure)
    fault("conflict", lab.publish, failure)


def test_retained_reader_rejects_both_authorities_rewound_and_longer_fork(lab):
    lab.publish(lab.a)
    lab.publish(lab.b)
    lab.verify(lab.b)
    alternate = lab.enroll("restored")
    # Start a new connection to the same reader store after a process restart.
    lab.reader = RegisterStore(lab.path/"reader", role="reader", trust=lab.trust, allow_legacy=True)
    for pair in (lab.a, lab.other, lab.later):
        lab.publish(pair, alternate)
        fault("rollback", lab.verify, pair, lambda nonce: lab.query(nonce, alternate))
    assert lab.verify(lab.b)["action"] == "hold"
    # If all independent evidence has been lost, a new reader cannot detect this.
    fresh = RegisterStore.create(lab.path/"first", role="reader", trust=lab.trust, allow_legacy=True)
    result = fresh.verify_current(lab.later[0], register=lab.later[1], query=lambda n: lab.query(n, alternate))
    assert result["action"] == "resume_review"


@pytest.mark.parametrize("reason", ["missing", "extra", "body", "identity", "swapped", "nonce", "offline"])
def test_faulty_reads_never_fall_back(lab, reason):
    lab.publish(lab.a)
    lab.verify(lab.a)

    def reply(nonce):
        replies = lab.query(nonce)
        body = replies["publisher"]["body"]
        if reason == "missing":
            del replies["witness"]
        if reason == "extra":
            replies["third"] = {}
        if reason == "body":
            body["state"]["number"] = True
        if reason == "identity":
            replies["witness"] = replies["publisher"]
        if reason == "swapped":
            replies["publisher"], replies["witness"] = replies["witness"], replies["publisher"]
        if reason == "nonce":
            body["nonce"] = "0"*64
        if reason == "offline":
            raise ConnectionError("Do not disclose transport details")
        return replies

    fault("unavailable" if reason in ("offline", "missing") else "proof", lab.verify, lab.a, reply)
    assert lab.verify(lab.a)["action"] == "resume_review"


def test_blocked_transport_times_out_and_late_result_is_not_reused(lab):
    lab.publish(lab.a)
    release = Event()
    done = Event()

    def blocked(nonce):
        release.wait(5)
        result = lab.query(nonce)
        done.set()
        return result

    try:
        fault("expired", lab.verify, lab.a, blocked, timeout=.03)
        assert not done.is_set()
    finally:
        release.set()
    assert done.wait(5)
    lab.publish(lab.b)
    assert lab.verify(lab.b)["action"] == "hold"


@pytest.mark.parametrize("bad", [True, float("nan"), -1, 0, 31, "1"])
def test_invalid_timeout(lab, bad):
    with pytest.raises(ValueError, match="timeout"):
        lab.verify(lab.a, timeout=bad)


def test_enrollment_separates_keys_cases_and_stores(lab):
    b, pins = lab.a
    for reused in [lab.trust["publisher"], *b["case"]["public_keys"].values()]:
        fault("trust", register_trust, b, case_sha256=pins["case_sha256"],
              checkpoint_sha256=pins["checkpoint_sha256"], publisher_key=lab.trust["publisher"], witness_key=reused)
    with pytest.raises(FileExistsError):
        RegisterStore.create(lab.path/"reader", role="reader", trust=lab.trust, allow_legacy=True)
    missing = RegisterStore(lab.path/"gone", role="publisher", trust=lab.trust)
    fault("storage", missing.respond, "a"*64, signing_key=lab.keys["publisher"])
    assert not (lab.path/"gone").exists()
    wrong = RegisterStore(lab.path/"reader", role="publisher", trust=lab.trust)
    fault("storage", wrong.respond, "b"*64, signing_key=lab.keys["publisher"])
    fault("trust", lab.reader.respond, "b"*64, signing_key=lab.keys["publisher"])
    fault("trust", lab.reader.publish, b, register=pins, signing_key=lab.keys["publisher"])
    fault("trust", lab.stores["witness"].verify_current, b, register=pins, query=lab.query)


def test_publication_requires_intake_chain_and_authorization(lab):
    b, pins = lab.a
    fault("conflict", lab.publish, lab.b)
    fault("invalid", lab.publish, (b, dict(pins, receipts=pins["receipts"][:-1])))
    fault("publication", lab.stores["witness"].publish, b, register=pins, signing_key=lab.keys["witness"])
    damaged = deepcopy(b)
    damaged["rounds"][0]["submissions"][0]["body"]["data"]["reason"] = "changed"
    fault("invalid", lab.publish, (damaged, pins))
    with pytest.raises(ValueError, match="signature"):
        lab.stores["publisher"].publish(b, register=pins, signing_key=lab.keys["witness"])
    lab.publish(lab.a)
    reordered = dict(pins, receipts=pins["receipts"][::-1])
    assert lab.verify((b, reordered))["action"] == "resume_review"
    fault("invalid", lab.verify, (b, dict(pins, receipts=[])))


def test_broken_authority_storage_cannot_claim_a_previous_position(lab):
    lab.publish(lab.a)
    lab.publish(lab.b)
    with sqlite3.connect(lab.path/"originalpublisher") as db:
        db.execute("DELETE FROM publications WHERE number=2")
    fault("storage", lab.stores["publisher"].respond, "a"*64, signing_key=lab.keys["publisher"])
    fault("unavailable", lab.verify, lab.a)


def test_command_issues_challenge_and_never_writes_a_failed_decision(protected, tmp_path, capsys):
    lab = protected
    lab.publish(lab.a)
    for name, obj in zip(("history", "register", "trust"), (*lab.a, lab.trust)):
        (tmp_path/name).write_text(json.dumps(obj))

    def command(stem):
        return ["verify-current", str(tmp_path/"history"), "--register", str(tmp_path/"register"),
                "--trust", str(tmp_path/"trust"), "--reader", str(tmp_path/"local.db"),
                "--exchange", str(tmp_path/stem), "--json", str(tmp_path/(stem+".json")),
                "--html", str(tmp_path/(stem+".html"))]

    def respond(stem):
        folder = tmp_path/stem
        for _ in range(500):
            if (folder/"request.json").exists():
                break
            time.sleep(.005)
        request = json.loads((folder/"request.json").read_bytes())
        assert request["scope_sha256"] == protocol_digest(lab.trust)
        for role, value in lab.query(request["nonce"]).items():
            temp = folder / (role+".tmp")
            temp.write_text(json.dumps(value))
            temp.replace(folder / (role+".json"))

    with ThreadPoolExecutor(1) as pool:
        reply = pool.submit(respond, "first")
        assert main(command("nopin")+["--enroll"]) == 2
        pin = lab.stores["registrar"].position_sha256()
        assert main(command("first")+["--enroll", "--position-sha256", pin]) == 0
        reply.result()
        assert "Publisher, witness and registrar agreed" in (tmp_path/"first.html").read_text()
        assert main(command("first")) == 2
        lab.publish(lab.b)
        reply = pool.submit(respond, "retry")
        assert main(command("retry")) == 2
        reply.result()
        for name, obj in zip(("history", "register"), lab.b):
            (tmp_path/name).write_text(json.dumps(obj))
        recovery = command("recovered")
        recovery[recovery.index("--reader")+1] = str(tmp_path/"new.db")
        recovery += ["--recover", "--backup", str(tmp_path/"local.db"), "--position-sha256"]
        assert main(recovery+[pin]) == 2
        assert not (tmp_path/"new.db").exists()
        reply = pool.submit(respond, "replacement")
        recovery[recovery.index("--exchange")+1] = str(tmp_path/"replacement")
        assert main(recovery+[lab.stores["registrar"].position_sha256()]) == 1
        reply.result()
        report = json.loads((tmp_path/"recovered.json").read_text())
        assert report["freshness"]["reader"] == "recovered" and report["freshness"]["prior_round"] == 1
    assert "superseded" in capsys.readouterr().out
    assert main(command("outage")+["--timeout", ".05"]) == 2
    for name in ("nopin", "retry", "outage"):
        for suffix in (".json", ".html"):
            assert not (tmp_path/(name+suffix)).exists()
