"""Audit the archived transport, receipts and agent outputs. Never load a submitted program as code."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from benchmarks.evidence.support import digest, raw_mapping, seal_body
from benchmarks.maturity.cases import checksum, manifest
from benchmarks.maturity.score import load
from .design import CASES, FAULTS, HERE, READERS, SEATS, TEAMS, label
from .packets import issue_reader, packet
from .score import read_rows, reader_counts, report, require, review


def metadata(folder):
    script = folder / "run.py.txt"
    note = folder / "note.md"
    return dict(lines=sum(bool(v.strip()) for v in script.read_text().splitlines()),
                program=checksum(script), note=checksum(note), submission=manifest(folder))


def event_record(root, code, n, role, book, prior, intake, items, fault):
    trial, p, trust, files = packet(root, code, n, role, book, prior, intake, items, fault)
    if files:
        observed = raw_mapping(files[p["file"]], files[p["log"]])
        wanted = book["case"]["request"]["candidates"][label(code, n)]["outcomes_sha256"]
        require((observed == wanted) == (fault != "swapped_file"), "Unexpected delivered account map")
    return trial, digest(p), digest(trust)


def trace(folder, role, trial):
    name, packet_pin, trust_pin = trial
    log = load(folder / role / (name+".json"))
    require((packet_pin, trust_pin) == (log["packet_sha256"], log["trust_sha256"]), "Changed inputs")
    require(log["status"] == "done", "Unfinished submission")
    return log["result"], log["events"]


def check_fault(root, folder, code, n, role, book, prior, intake, items, person):
    fault = FAULTS.get((code, n, role))
    if not fault:
        return
    trial = event_record(root, code, n, role, book, prior, intake, items, fault)
    result, events = trace(folder, role, trial)
    wanted = None
    if fault.startswith("lost_"):
        actor = fault[5:]
        wanted = {"recover": [intake[actor]]}
        copy = folder / ("recovery-"+actor+".json")
        require(copy.read_bytes() == serialized(items[actor]), "Recovery replaced the original statement")
    require(not events and result == wanted, "Incorrect recovery or signed an unsafe delivery")
    person["refused"].append(fault)


def serialized(item):
    return (json.dumps(item, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def closing(root, team, code, n, book, prior, people):
    intake, items = {}, {}
    folder = root / "records" / team / str(n)
    for role in SEATS:
        person = people[team+"-"+role]
        check_fault(root, folder, code, n, role, book, prior, intake, items, person)
        trial = event_record(root, code, n, role, book, prior, intake, items, None)
        result, events = trace(folder, role, trial)
        sign, send = events
        if role != "custody":
            message, signature = result["body"], result["signature"]
            require(send == dict(event="lodge", request=digest(result), reply={"value": None}),
                    "Missing separate receipt")
            intake[role] = send["request"]
            items[role] = result
        else:
            row = result["row"]
            message = seal_body(prior["case_sha256"], prior["head_sha256"], row)
            signature = row["signature"]
            require(row["submissions"] == sorted(items.values(), key=digest), "Changed delivery")
            require(send["event"] == "publish" and send["request"] == [prior["head_sha256"], digest(row)],
                    "Publication differs from agreement")
            published = send["reply"]["value"]
            race = load(folder / (code+"-race.json"))
            require(race == dict(rejected="Unauthorized or stale publication", registered=published),
                    "Stale publication or failed readback")
        require(sign == dict(event="sign", request=dict(message=message, signature=signature), reply={"value": None}),
                "Unsigned or substituted message")
        person["signed"] += 1
    return dict(team=team, code=code, n=n, intake=intake, row=row, decision=result["result"], published=published)


def collect(root):
    plan = (HERE / "PLAN.md").read_text()
    require(manifest(root / "base") in plan, "Original requests or CSVs changed")
    keys = load(root / "keys.json")
    requests = {c: load(root / "base" / c / "request.json") for c in CASES}
    people, records, snapshots = {}, {}, {}
    for team in TEAMS:
        for actor in SEATS:
            seat = team+"-"+actor
            people[seat] = dict(metadata(root / "submissions" / seat), refused=[], signed=0)
        for code in CASES:
            case = dict(schema="ds_workbench.collection.v1", request=requests[code],
                        custodian="custody", public_keys=keys[team])
            book = dict(case=case, rounds=[])
            pins = dict(case_sha256=digest(case), checkpoint_sha256=requests[code]["checkpoint_sha256"],
                        head_sha256=digest(case), receipts=[])
            for n in (1, 2, 3):
                row = closing(root, team, code, n, book, pins, people)
                records[team, code, n] = row
                book["rounds"].append(row["row"])
                pins = row["published"]
                snapshots[team, code, n] = deepcopy(book), pins
        for role in SEATS:
            person = people[team+"-"+role]
            person["cases"] = digest([records[team, c, n] for c in CASES for n in (1, 2, 3)])
            person["refused"].sort()
    for reader in READERS:
        with TemporaryDirectory() as work:
            folder = Path(work) / reader
            issue_reader(folder, reader, snapshots)
            issued = {p.name: checksum(p) for p in folder.iterdir()}
            require(issued == load(root / "issued" / (reader+".json")), "Different recipient inputs")
        folder = root / "submissions" / reader
        values = load(folder / "results.json")
        repeated = root / "replays" / reader
        require(checksum(folder / "results.json") == checksum(repeated / "normal.json"), "Replay differs")
        optimized = load(repeated / "optimized.json")
        changes = {key: value for key, value in optimized.items() if value != values.get(key)}
        people[reader] = dict(metadata(folder), issued=digest(issued), answers=digest(values),
                              scores=reader_counts(values), replay=manifest(repeated),
                              exploratory=dict(changes=changes, scores=reader_counts(optimized)))
    results = dict(keys=keys, requests=requests, participants=people, records=manifest(root / "records"))
    return results, records


def verify(root):
    results, records = collect(root)
    require(results == load(HERE / "results.json") and records == read_rows(), "Study archive differs")
    review(results, records)
    report(results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    verify(parser.parse_args().archive)
