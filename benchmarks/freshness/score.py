"""Audit observed cross-tool replies without Workbench or any participant program."""
import json
import re

from benchmarks.evidence.support import check_signature
from benchmarks.maturity.score import load, unique
from .cases import HERE, PARENT, READERS, ROLES, TRIALS, WRITERS
from .kit import body, digest, need

CHECKS = {"empty", "skip", "intake", "duplicate", "no_approval", "wrong_approval", "wrong_role"}


def proofs():
    return [json.loads(line, object_pairs_hook=unique) for line in (HERE / "replies.jsonl").read_text().splitlines()]


def positions(results, actor):
    """Expand signatures against exactly the enrolled role, position and challenge."""
    authority = results["operators"][actor]
    trust = authority["trust"]
    states = authority["states"]
    need(set(states) == set(PARENT) and trust["publisher"] != trust["witness"])
    need(set(authority["checks"]) == CHECKS and all(v is True for v in authority["checks"].values()))
    for label, parent in PARENT.items():
        state = states[label]
        ancestor = states[parent]["head_sha256"] if parent else trust["case_sha256"]
        need(state["scope_sha256"] == digest(trust) and state["previous_sha256"] == ancestor)
        need(state["number"] == (states[parent]["number"] + 1 if parent else 1))
        for role in ROLES:
            check_signature(trust[role], body(role, state), authority["signatures"][label][role])
    return trust, states


def observations(results, captures):
    indexed, used = {}, set()
    for entry in captures:
        key = entry["operator"], entry["client"], entry["event"]
        nonce = entry["nonce"]
        need(key not in indexed and nonce not in used and re.fullmatch("[0-9a-f]{64}", nonce))
        used.add(nonce)
        indexed[key] = entry

    def check(actor, client, event, pub, wit, trust, states):
        data = indexed.pop((actor, client, event))
        nonce, signatures = data["nonce"], data["signatures"]
        if event == "offline":
            need(not signatures)
            return
        expected = {role for role in ROLES if event != role+"_down"}
        need(set(signatures) == expected)
        for role, name in zip(ROLES, (pub, wit)):
            if role in expected:
                if event == "bad_signature" and role == "witness":
                    need(signatures[role] == "00"*64)
                    continue
                message = body(role, states[name], nonce)
                check_signature(trust[role], message, signatures[role])

    need(set(results["operators"]) == set(WRITERS))
    need(set(results["people"]) == set(WRITERS) | set(READERS))
    need(set(results["transfers"]) == {a+"-"+r for a in WRITERS for r in READERS})
    need(all(row["program"] and row["note"] and row["lines"] > 0 for row in results["people"].values()))
    for actor in WRITERS:
        trust, states = positions(results, actor)
        check(actor, "operator", "initial", "A", "A", trust, states)
        races = results["operators"][actor]["races"]
        need(len(races) == 10)
        for i, race in enumerate(races):
            winner = race["winner"]
            need(winner in ("B", "X") and race["winner_calls"] == 1 and race["loser_calls"] in (0, 1))
            check(actor, f"race{i}", "lag", winner, "A", trust, states)
            check(actor, f"race{i}", "recovered", winner, winner, trust, states)
        for reader in READERS:
            batch = results["transfers"][actor+"-"+reader]
            need(batch["results"] == [t[-1] for t in TRIALS])
            need(batch["late_outstanding"] is True)
            need("damaged_intake" in batch["skipped"])
            # Refusing a known fork before querying either authority is safe. Report it separately.
            need(set(batch["skipped"]) <= {"damaged_intake", "both_rewound", "equal_fork",
                                           "longer_fork", "losing_branch"})
            for _, p, w, event, _ in TRIALS:
                if event in batch["skipped"]:
                    continue
                if event == "replay":
                    cached = indexed.pop((actor, reader, event))
                    need(cached["signatures"] == batch["replayed"])
                else:
                    if event == "restored":
                        need(indexed[actor, reader, event]["signatures"] == batch["replayed"])
                    check(actor, reader, event, p, w, trust, states)
    need(not indexed)


def report(results):
    for actor in WRITERS:
        info = results["operators"][actor]
        print(actor, *WRITERS[actor], "single winners", len(info["races"]),
              "signer calls on rejected candidates", sum(r["loser_calls"] for r in info["races"]))
    for reader in READERS:
        batches = [results["transfers"][a+"-"+reader] for a in WRITERS]
        print(reader, *READERS[reader], "correct primary decisions",
              sum(v == t[-1] for b in batches for v, t in zip(b["results"][:-1], TRIALS[:-1])),
              "first-use exposures", sum(b["results"][-1] == "resume_review" for b in batches))


if __name__ == "__main__":
    data = load(HERE / "results.json")
    observations(data, proofs())
    report(data)
