"""An empty or restored laptop must not mistake two rolled-back services for current evidence."""
from concurrent.futures import ThreadPoolExecutor
import sqlite3
from threading import Barrier, Event

import pytest

from ds_workbench import RegisterStore, protocol_digest, register_trust
from tests.test_freshness import fault, protected, signed_case


def start(d, name, pair, **kw):
    opts = dict(trust=d.trust, book=pair[0], register=pair[1], query=d.query)
    opts.update(kw)
    if "position_sha256" not in opts:
        opts["position_sha256"] = d.stores["registrar"].position_sha256()
    return RegisterStore.enroll_reader(d.path/name, **opts)


def open_reader(d, name):
    return RegisterStore(d.path/name, trust=d.trust, role="reader")


def test_no_unanchored_reader_or_silent_downgrade(protected):
    d = protected
    legacy = {key: value for key, value in d.trust.items() if key != 'registrar'}
    legacy['schema'] = 'ds_workbench.register.v1'
    for trust in (d.trust, legacy):
        fault("enrollment", RegisterStore.create, d.path/"new", trust=trust, role="reader")
    fault("enrollment", RegisterStore, d.path/"new", trust=legacy, role="reader")
    fault("enrollment", RegisterStore.create, d.path/"new", trust=d.trust, role="reader", allow_legacy=True)
    fault("unavailable", d.stores["registrar"].position_sha256)
    fault("trust", d.stores["witness"].position_sha256)
    for key in [d.trust["publisher"], d.trust["witness"], *d.a[0]["case"]["public_keys"].values()]:
        fault("trust", register_trust, d.a[0], case_sha256=d.trust["case_sha256"],
              checkpoint_sha256=d.trust["checkpoint_sha256"], publisher_key=d.trust["publisher"],
              witness_key=d.trust["witness"], registrar_key=key)
    assert not (d.path/"new").exists()


def test_registrar_requires_both_exact_publications_and_independent_intake(protected):
    d = protected
    p, w, r = (d.stores[k] for k in ("publisher", "witness", "registrar"))
    first = d.publish(d.a)
    pin = r.position_sha256()
    assert pin == protocol_digest(first["body"]["state"])
    book, register = d.b
    pub = p.publish(book, register=register, signing_key=d.keys["publisher"])
    wit = w.publish(book, register=register, signing_key=d.keys["witness"], approval=pub)
    args = dict(signing_key=d.keys["registrar"], register=register)
    for pair in (None, {}, {"publisher": pub}, {"publisher": pub, "witness": first},
                 {"publisher": pub, "witness": w.respond("3"*64, signing_key=d.keys["witness"])},
                 {"publisher": wit, "witness": pub}):
        fault("publication", r.publish, book, approval=pair, **args)
    valid = dict(publisher=pub, witness=wit)
    fault("invalid", r.publish, book, signing_key=d.keys["registrar"],
          register=dict(register, receipts=register["receipts"][:-1]), approval=valid)
    assert r.position_sha256() == pin
    fault("diverged", start, d, "new", d.a)
    assert not (d.path/"new").exists()
    second = d.publish(d.b)
    assert d.publish(d.b) == second and r.position_sha256() != pin


@pytest.mark.parametrize("recover", [False, True])
def test_previously_accepted_rollback_fails_even_with_stale_pin(protected, recover):
    d = protected
    d.publish(d.a)
    old = d.stores["registrar"].position_sha256()
    reverted = d.enroll("rewound")
    d.publish(d.a, reverted)
    d.publish(d.b)

    def rollback(nonce):
        # Publisher and witness were both restored. Registrar retained the subsequent dispute.
        return d.query(nonce, dict(reverted, registrar=d.stores["registrar"]))

    for pin in (None, True, "", "0"*64, old):
        fault("enrollment", start, d, "new", d.b, position_sha256=pin, recover=recover)
    fault("enrollment", start, d, "new", d.a, query=rollback, recover=recover)
    fault("diverged", start, d, "new", d.a, query=rollback, position_sha256=old, recover=recover)
    fault("diverged", start, d, "new", d.b, query=rollback, recover=recover)
    assert not (d.path/"new").exists()
    result = start(d, "new", d.b, recover=recover)
    assert result["action"] == "hold"
    live = result["freshness"]
    assert live["reader"] == ("recovered" if recover else "enrolled")
    assert live["prior_round"] is None and live["position_sha256"] == d.stores["registrar"].position_sha256()
    assert set(live["responses"]) == set(d.keys)
    # Even loss of all three services to the older position cannot erase this retained position.
    fault("rollback", open_reader(d, "new").verify_current, d.a[0], register=d.a[1],
          query=lambda n: d.query(n, reverted))


@pytest.mark.parametrize("damage", ["unavailable", "replay", "signature", "timeout", "wrong key", "intake"])
def test_failed_replacement_never_seeds_a_reader(protected, damage):
    d = protected
    d.publish(d.a)
    original = start(d, "working", d.a)
    saved = (d.path/"working").read_bytes()
    known = original["freshness"]["responses"]["registrar"]
    release = Event()

    def query(nonce):
        resp = d.query(nonce)
        if damage == "unavailable":
            resp.pop("registrar")
        if damage == "timeout":
            release.wait(5)
        if damage == "replay":
            resp["registrar"] = known
        if damage == "signature":
            resp["registrar"]["signature"] = "ee"*64
        return resp

    extra = {}
    if damage == "wrong key":
        extra["trust"] = dict(d.trust, registrar="1"*64)
    if damage == "intake":
        extra["register"] = dict(d.a[1], receipts=[])
    code = {"timeout": "expired", "unavailable": "unavailable",
            "wrong key": "enrollment", "intake": "invalid"}.get(damage, "proof")
    try:
        fault(code, start, d, "replace", d.a, query=query, timeout=.03 if damage == "timeout" else 5,
              recover=True, backup=d.path/"working", **extra)
    finally:
        release.set()
    assert not (d.path/"replace").exists() and (d.path/"working").read_bytes() == saved


def test_recover_from_old_copy_and_detect_even_longer_conflicting_backup(protected):
    d = protected
    d.publish(d.a)
    start(d, "saved", d.a)
    saved = d.path/"saved"
    before = saved.read_bytes()
    d.publish(d.b)
    # A restored device must check the separate registrar on every read.
    old = d.enroll("old")
    d.publish(d.a, old)
    d.reader = open_reader(d, "saved")
    fault("diverged", d.verify, d.a, lambda n: d.query(n, dict(old, registrar=d.stores["registrar"])))
    fault("storage", start, d, "new", d.b, recover=True, backup=d.path/"missing")
    fault("enrollment", start, d, "new", d.b, backup=saved)
    restored = start(d, "new", d.b, backup=saved, recover=True)
    assert restored["freshness"]["prior_round"] == 1 and restored["action"] == "hold"
    assert saved.read_bytes() == before and not (d.path/"missing").exists()
    with pytest.raises(FileExistsError):
        start(d, "new", d.b, recover=True)
    d.stores = old
    for branch in [d.other, d.later]:
        d.publish(branch)
        fault("rollback", start, d, "alternate", branch, backup=d.path/"new", recover=True)
    assert not (d.path/"alternate").exists()


def test_corrupt_storage_is_not_a_blank_enrollment(protected):
    d = protected
    d.publish(d.a)
    start(d, "saved", d.a)
    d.reader = open_reader(d, "saved")
    with sqlite3.connect(d.path/"saved") as db:
        db.execute("UPDATE enrollment SET number=0, head=?", (d.trust["case_sha256"],))
    fault("rollback", d.verify, d.a)
    fault("rollback", start, d, "new", d.a, recover=True, backup=d.path/"saved")
    with sqlite3.connect(d.path/"originalregistrar") as db:
        db.execute("DELETE FROM publications")
    fault("storage", d.stores["registrar"].position_sha256)


def test_one_enrollment_wins_and_an_interrupted_race_cannot_replace_it(protected):
    d = protected
    d.publish(d.a)
    gate = Barrier(2)

    def query(nonce):
        gate.wait(5)
        return d.query(nonce)

    def attempt(_):
        try:
            return start(d, "same", d.a, query=query)["action"]
        except FileExistsError:
            return "occupied"

    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(attempt, range(2))) == ["occupied", "resume_review"]
    d.publish(d.b)
    d.reader = open_reader(d, "same")
    assert d.verify(d.b)["freshness"]["prior_round"] == 1
    assert d.verify(d.b)["freshness"]["prior_round"] == 2


def test_boundary_when_every_independent_source_is_stale(protected):
    d = protected
    d.publish(d.a)
    stale = d.stores["registrar"].position_sha256()
    rollback = d.enroll("restore")
    d.publish(d.a, rollback)
    d.publish(d.b)

    def reverted(nonce):
        return d.query(nonce, rollback)

    # A separately retained current digest alone still blocks the old agreement.
    fault("enrollment", start, d, "lost", d.a, query=reverted, recover=True)
    # Negative control. There is no information about B when even the external digest is stale.
    result = start(d, "lost", d.a, position_sha256=stale, query=reverted, recover=True)
    assert result["action"] == "resume_review"
