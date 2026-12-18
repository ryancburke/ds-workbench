"""Audit published observations and independently exercise the protocol without submitted code."""
import pytest

from benchmarks.freshness import cases, exercise, kit, score
from benchmarks.maturity.score import load
from ds_workbench import FreshnessError, RegisterStore


def test_recheck_all_recorded_cross_tool_transfers():
    data, readings = load(cases.HERE / "results.json"), score.proofs()
    score.observations(data, readings)
    assert len(readings) == len({row["nonce"] for row in readings}) == 340
    assert sum(row["client"] in cases.READERS for row in readings) == 256
    assert len(data["transfers"]) == 16
    for actor, record in data["operators"].items():
        assert sum(r["loser_calls"] for r in record["races"]) == (10 if actor == "A4" else 0)
    for name, row in data["transfers"].items():
        assert len(row["skipped"]) == (5 if name.endswith("R2") else 1)
        assert row["results"][-1] == "resume_review"  # Known exposure on first use.


@pytest.mark.parametrize("damage", ["signature", "nonce", "lag", "late", "rollback", "winner", "replay"])
def test_scoring_rejects_changed_observations(damage):
    data, readings = load(cases.HERE / "results.json"), score.proofs()
    transfer = data["transfers"]["A2-R1"]
    if damage == "signature":
        readings[0]["signatures"]["publisher"] = "00"*64
    if damage == "nonce":
        readings[0]["nonce"] = readings[1]["nonce"]
    if damage == "lag":
        readings.remove(next(v for v in readings if v["event"] == "lag"))
    if damage == "late":
        transfer["late_outstanding"] = False
    if damage == "rollback":
        transfer["results"][7] = "resume_review"
    if damage == "winner":
        first = data["operators"]["A1"]["races"][0]
        first["winner"] = "B" if first["winner"] == "X" else "X"
    if damage == "replay":
        transfer["replayed"]["witness"] = "00"*64
    with pytest.raises((ValueError, KeyError)):
        score.observations(data, readings)


class Live:
    """Fixed test adapter for the installed protocol."""

    @staticmethod
    def create(path, role, trust):
        # Reproduce the original two-authority v1 exposure explicitly.
        RegisterStore.create(path, role=role, trust=trust, allow_legacy=True)

    @staticmethod
    def publish(path, role, trust, book, register, key, approval):
        return RegisterStore(path, role=role, trust=trust).publish(
            book, register=register, signing_key=key, approval=approval)

    @staticmethod
    def respond(path, role, trust, nonce, key):
        return RegisterStore(path, role=role, trust=trust).respond(nonce, signing_key=key)

    @staticmethod
    def read(path, trust, book, register, query, timeout):
        try:
            return RegisterStore(path, role="reader", trust=trust, allow_legacy=True).verify_current(
                book, register=register, query=query, timeout=timeout)["action"]
        except FreshnessError:
            return "unverified"


def test_reissue_held_and_competing_branches_under_fresh_keys(tmp_path):
    inputs = cases.generate()
    service = exercise.Service(Live, tmp_path, inputs)
    for name, pair in inputs.items():
        state, action = kit.validate(*pair, service.trust)
        assert action == cases.ACTION[name]
        service.initialize(name)
        branch = []
        current = name
        while current:
            branch.append(current)
            current = cases.PARENT[current]
        for position in reversed(branch):
            publications = service.advance(name, position)
        for role in cases.ROLES:
            assert kit.authenticated(publications[role], service.trust, role) == state

    def exchange(p, w, nonce, event):
        return {r: service.respond(slot, r, nonce) for r, slot in zip(cases.ROLES, (p, w))
                if event != r+"_down"}

    replies = exercise.receive(Live, tmp_path, inputs, service.trust, exchange)
    assert [r["result"] for r in replies] == [t[-1] for t in cases.TRIALS]
    assert next(r for r in replies if r["event"] == "late")["late_outstanding"]
    assert sum(len(r["calls"]) for r in replies) == 17
