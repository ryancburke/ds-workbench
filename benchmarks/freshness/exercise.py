"""Protocol driver for an operator-inspected implementation. The scorer never runs implementations."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import secrets
from threading import Barrier, Event
import time

from .cases import PARENT, ROLES, TRIALS


def rejected(function, *args):
    try:
        return function(*args) is None
    except (ValueError, OSError):
        return True


class Service:
    def __init__(self, module, root, inputs):
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

        self.keys = {role: Ed25519PrivateKey.generate() for role in ROLES}
        self.trust = dict(schema="ds_workbench.register.v1", case_sha256=inputs["A"][1]["case_sha256"],
                          checkpoint_sha256=inputs["A"][1]["checkpoint_sha256"],
                          **{r: k.public_key().public_bytes_raw().hex() for r, k in self.keys.items()})
        self.module, self.root, self.inputs = module, root, inputs

    def path(self, folder, role):
        return self.root / (folder+"-"+role+".db")

    def initialize(self, folder):
        for role in ROLES:
            self.module.create(self.path(folder, role), role, self.trust)

    def publish(self, folder, position, role="publisher", approval=None, key=None):
        book, register = deepcopy(self.inputs[position])
        return self.module.publish(self.path(folder, role), role, self.trust, book, register,
                                   key or self.keys[role], approval)

    def respond(self, folder, role, nonce):
        return self.module.respond(self.path(folder, role), role, self.trust, nonce, self.keys[role])

    def probe(self, folder):
        nonce = secrets.token_hex(32)
        return dict(nonce=nonce, replies={r: self.respond(folder, r, nonce) for r in ROLES})

    def advance(self, folder, position):
        approval = self.publish(folder, position)
        return dict(publisher=approval, witness=self.publish(folder, position, "witness", approval))

    def race(self, index):
        folder = "race"+str(index)
        self.initialize(folder)
        self.advance(folder, "A")
        gate = Barrier(2)

        def compete(candidate):
            calls = []
            key = self.keys["publisher"]

            class Observe:
                # Exploratory instrumentation counts calls. Do not retain unpublished signatures.
                def sign(self, raw):
                    calls.append(True)
                    return key.sign(raw)

            gate.wait(timeout=10)
            try:
                result = self.publish(folder, candidate, key=Observe())
            except ValueError:
                result = None
            return dict(candidate=candidate, returned=result, signing_calls=len(calls))

        with ThreadPoolExecutor(2) as pool:
            outcomes = list(pool.map(compete, ("B", "X") if index % 2 else ("X", "B")))
        winners = [v for v in outcomes if v["returned"] is not None]
        record = dict(outcomes=outcomes, lag=self.probe(folder))
        if len(winners) == 1:
            win = winners[0]["candidate"]
            lose = "B" if win == "X" else "X"
            record.update(retry=self.advance(folder, win), rejected=rejected(self.publish, folder, lose),
                          recovered=self.probe(folder))
        return record

    def exercise(self):
        folder = "controls"
        self.initialize(folder)
        checks = dict(empty=rejected(self.respond, folder, "publisher", secrets.token_hex(32)),
                      skip=rejected(self.publish, folder, "B"))
        p, w = self.path(folder, "publisher"), self.path(folder, "witness")
        book, pins = deepcopy(self.inputs["A"])
        pins["receipts"].pop()
        checks["intake"] = rejected(self.module.publish, p, "publisher", self.trust,
                                    book, pins, self.keys["publisher"])
        a = self.advance(folder, "A")
        checks["duplicate"] = False
        try:
            self.module.create(p, "publisher", self.trust)
        except (ValueError, OSError):
            checks["duplicate"] = True
        checks["no_approval"] = rejected(self.publish, folder, "B", "witness")
        checks["wrong_approval"] = rejected(self.publish, folder, "B", "witness", a["publisher"])
        checks["wrong_role"] = rejected(self.module.respond, w, "publisher", self.trust,
                                        secrets.token_hex(32), self.keys["publisher"])
        probe = self.probe(folder)
        races = [self.race(n) for n in range(10)]
        # Separate copies model retained backups and branch recovery at each named position.
        publications = {}
        for name in PARENT:
            self.initialize(name)
            chain = []
            prev = name
            while prev is not None:
                chain.append(prev)
                prev = PARENT[prev]
            for position in reversed(chain):
                publications[name] = self.advance(name, position)
        return dict(trust=self.trust, checks=checks, probe=probe, races=races, publications=publications)


def receive(module, folder, inputs, trust, exchange):
    """Use a separate reader file per transfer and a new file only for the final control."""
    path = folder / "reader.db"
    module.create(path, "reader", trust)
    stale = None
    results = []
    for label, pub, wit, event, _ in TRIALS:
        if event == "new_reader":
            path = folder / "new.db"
            module.create(path, "reader", trust)
        book, register = deepcopy(inputs[label])
        if event == "damaged_intake":
            register["receipts"].pop()
        calls, returned = [], Event()

        def query(nonce):
            try:
                record = dict(nonce=nonce)
                calls.append(record)
                if event == "offline":
                    raise ConnectionError("Simulated outage")
                if event == "replay":
                    reply = deepcopy(stale)
                else:
                    reply = exchange(pub, wit, nonce, event)
                if event == "bad_signature":
                    reply["witness"]["signature"] = "00"*64
                record["replies"] = deepcopy(reply)
                if event == "late":
                    time.sleep(.35)
                return reply
            finally:
                returned.set()

        budget = .1 if event == "late" else 2.
        start = time.monotonic()
        result = module.read(path, trust, book, register, query, budget)
        elapsed = time.monotonic() - start
        late_outstanding = event == "late" and not returned.is_set()
        if calls and not returned.wait(5):
            raise TimeoutError("Transport did not finish")
        if event == "restored" and calls:
            stale = calls[0].get("replies")
        results.append(dict(event=event, calls=calls, result=result, elapsed=elapsed,
                            late_outstanding=late_outstanding))
    return results
