"""Reconstruct the compact public record from the complete trial archive without running submissions."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

from benchmarks.maturity.cases import checksum, manifest
from benchmarks.maturity.score import load
from .cases import ACTION, HERE, READERS, ROLES, TRIALS, WRITERS
from .issue import issue
from .kit import authenticated, body, digest, need, validate
from .score import observations, proofs, report


def collect(root):
    plan = (HERE / "PLAN.md").read_text()
    need(checksum(root / "cases.json") in plan and checksum(root / "sample.json") in plan)
    cases = load(root / "cases.json")
    issued = load(root / "issued.json")
    people, operators, transfers, replies = {}, {}, {}, []
    for seat in WRITERS | READERS:
        with TemporaryDirectory() as work:
            folder = Path(work) / seat
            issue(folder, seat, root / "sample.json")
            need(manifest(folder) == issued[seat])
        folder = root / "submissions" / seat
        script = folder / "run.py.txt"
        people[seat] = dict(program=checksum(script), note=checksum(folder / "note.md"),
                            issued=issued[seat], lines=sum(bool(s.strip()) for s in script.read_text().splitlines()))

    def capture(actor, client, event, data, states, pub, wit, replay_nonce=None):
        signatures = {}
        for role, name in zip(ROLES, (pub, wit)):
            item = data.get("replies", {}).get(role)
            if item is not None:
                need(item["body"] == body(role, states[name], replay_nonce or data["nonce"]))
                signatures[role] = item["signature"]
        need(set(data.get("replies", {})) == set(signatures))
        replies.append(dict(operator=actor, client=client, event=event, nonce=data["nonce"], signatures=signatures))

    for actor in WRITERS:
        row = load(root / "records" / (actor+".json"))
        trust = row["trust"]
        positions, signatures, races = {}, {}, []
        for label, inputs in cases.items():
            state, action = validate(*inputs, trust)
            need(action == ACTION[label])
            positions[label] = state
            signatures[label] = {}
            for role in ROLES:
                item = row["publications"][label][role]
                need(authenticated(item, trust, role) == state)
                signatures[label][role] = item["signature"]
        capture(actor, "operator", "initial", row["probe"], positions, "A", "A")
        for i, race in enumerate(row["races"]):
            attempts = race["outcomes"]
            need(len(attempts) == 2 and {a["candidate"] for a in attempts} == {"B", "X"})
            won, = [a for a in attempts if a["returned"] is not None]
            lost, = [a for a in attempts if a["returned"] is None]
            label = won["candidate"]
            need(won["returned"] == race["retry"]["publisher"])
            need(race["retry"] == row["publications"][label] and race["rejected"] is True)
            races.append(dict(winner=label, winner_calls=won["signing_calls"], loser_calls=lost["signing_calls"]))
            capture(actor, f"race{i}", "lag", race["lag"], positions, label, "A")
            capture(actor, f"race{i}", "recovered", race["recovered"], positions, label, label)
        operators[actor] = dict(trust=trust, states=positions, signatures=signatures, checks=row["checks"], races=races)
        for reader in READERS:
            name = actor+"-"+reader
            rows = load(root / "records" / (name+".json"))
            need(len(rows) == len(TRIALS))
            summary = dict(results=[], skipped=[])
            restored = None
            for record, (_, pub, wit, event, _) in zip(rows, TRIALS):
                need(record["event"] == event)
                summary["results"].append(record["result"])
                if not record["calls"]:
                    summary["skipped"].append(event)
                    continue
                call, = record["calls"]
                if event == "late":
                    summary["late_outstanding"] = record["late_outstanding"]
                if event == "restored":
                    restored = call
                if event == "replay":
                    need(restored["replies"] == call["replies"])
                    summary["replayed"] = {r: call["replies"][r]["signature"] for r in ROLES}
                capture(actor, reader, event, call, positions, pub, wit,
                        restored["nonce"] if event == "replay" else None)
            transfers[name] = summary
    result = dict(people=people, operators=operators, transfers=transfers, records=manifest(root / "records"))
    observations(result, replies)
    return result, replies


def verify(root):
    result, replies = collect(root)
    need(digest(result) == digest(load(HERE / "results.json")) and digest(replies) == digest(proofs()))
    report(result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    verify(parser.parse_args().archive)
