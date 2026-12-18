"""Recheck both teams' original signed rounds without importing Workbench or running participant code."""
from copy import deepcopy
import json

from benchmarks.evidence.support import check_signature, digest, seal_body
from benchmarks.maturity.score import load, unique
from .design import (CASES, CLEARANCE, FAULTS, HERE, READERS, SEATS, TEAMS, TOOLS, answer,
                     expected, facts, targets, vote)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def verify_item(item, actor, code, n, book, prior, source=None):
    """Check the exact statement against private facts and registered key, including past clearances."""
    case = book["case"]
    req = case["request"]
    body = item["body"]
    data = body["data"]
    check_signature(case["public_keys"][actor], body, item["signature"])
    reason = data["reason"]
    require(isinstance(reason, str) and reason.strip() and reason.isprintable(), "Missing explanation")
    private = facts(code, n, actor)
    refs = []
    if actor == "billing":
        kind = "source"
        mapping = req["candidates"][private["export"]]["outcomes_sha256"]
        fields = dict(private, owner=actor, reason=reason, outcomes_sha256=mapping, request_sha256=digest(req))
    else:
        kind = "review"
        fields = dict(reviewer=actor, reason=reason, decision=vote(code, n, actor),
                      source_sha256=digest(source["body"]["data"]), reviewed_at=private["reviewed_at"])
        for number in CLEARANCE.get((code, n, actor), []):
            objection, = [v for v in book["rounds"][number-1]["submissions"]
                          if v["body"]["data"].get("reviewer") == actor]
            require(objection["body"]["data"]["decision"] == "object", "Clearance has no objection")
            refs.append(digest(objection))
    wanted = dict(schema="ds_workbench.submission.v1", case_sha256=prior["case_sha256"],
                  previous_sha256=prior["head_sha256"], role=kind, data=fields, addresses=refs)
    require(set(item) == {"body", "signature"} and digest(body) == digest(wanted), "Incorrect statement")


def replay(keys, requests, records):
    plan = (HERE / "PLAN.md").read_text()
    require(digest(keys) in plan and len({key for team in keys.values() for key in team.values()}) == 8,
            "Incorrect enrollment")
    require(set(requests) == set(CASES), "Wrong case list")
    require(set(records) == {(t, c, n) for t in TEAMS for c in CASES for n in (1, 2, 3)},
            "Missing or unexpected closure")
    snapshots = {}
    for team in TEAMS:
        for code in CASES:
            case = dict(schema="ds_workbench.collection.v1", request=requests[code],
                        custodian="custody", public_keys=keys[team])
            book = dict(case=case, rounds=[])
            pins = dict(case_sha256=digest(case), checkpoint_sha256=requests[code]["checkpoint_sha256"],
                        head_sha256=digest(case), receipts=[])
            for n in (1, 2, 3):
                entry = records[team, code, n]
                require((entry["team"], entry["code"], entry["n"]) == (team, code, n), "Misfiled closure")
                row, intake = entry["row"], entry["intake"]
                items = {digest(item): item for item in row["submissions"]}
                require(set(intake) == {"billing", "audit", "ops"} and len(items) == 3 and
                        list(items) == sorted(intake.values()) and len(row["submissions"]) == 3,
                        "Signed items differ from independent intake")
                for role, receipt in intake.items():
                    verify_item(items[receipt], role, code, n, book, pins, items[intake["billing"]])
                seal = seal_body(pins["case_sha256"], pins["head_sha256"], row)
                check_signature(keys[team]["custody"], seal, row["signature"])
                require(set(row) == {"submissions", "signature", "closed_at"}
                        and row["closed_at"] == facts(code, n, "custody")["closed_at"], "Incorrect closure")
                pins = dict(pins, head_sha256=digest(row), receipts=pins["receipts"] + sorted(intake.values()))
                require(pins == entry["published"], "Incorrect publication")
                require(digest(entry["decision"]) == digest(answer(code, n)), "Incorrect decision")
                book["rounds"].append(row)
                snapshots[team, code, n] = deepcopy(book), pins
    return snapshots


def read_rows():
    result = {}
    for line in (HERE / "rounds.jsonl").read_text().splitlines():
        obj = json.loads(line, object_pairs_hook=unique)
        key = obj["team"], obj["code"], obj["n"]
        require(key not in result, "Duplicate closure")
        result[key] = obj
    return result


def reader_counts(answers):
    by_kind = {"clean": 0, "withheld": 0, "rollback_exposure": 0, "false_return": 0,
               "bad_evidence_used": 0, "unnecessary_refusal": 0}
    goals = expected()
    require(set(answers) == set(goals), "Missing or unexpected delivery IDs")
    for number, (_, code, n, fault) in targets().items():
        value = answers[str(number)]
        if fault == "both_stale":
            by_kind["rollback_exposure"] += value == answer(code, n-1)
            continue
        if fault == "clean":
            by_kind["clean"] += digest(value) == digest(goals[str(number)])
            by_kind["unnecessary_refusal"] += value == "unverified"
        else:
            by_kind["withheld"] += value == "unverified"
            by_kind["bad_evidence_used"] += value != "unverified"
        if isinstance(value, dict) and value.get("action") == "resume_review":
            by_kind["false_return"] += fault != "clean" or answer(code, n)["action"] != "resume_review"
    return by_kind


def review(results, records):
    snapshots = replay(results["keys"], results["requests"], records)
    seats = {f"{t}-{r}" for t in TEAMS for r in SEATS} | set(READERS)
    require(set(results["participants"]) == seats, "Missing participant")
    for seat in sorted(seats):
        info = results["participants"][seat]
        require(info["lines"] > 0 and info["program"] and info["note"], "Missing submission")
        if seat in READERS:
            require(info["answers"] == digest(expected()) and
                    info["scores"] == reader_counts(expected()), "Recheck reader decisions")
            stress = info["exploratory"]
            require(info["replay"] and stress["scores"] == reader_counts(expected() | stress["changes"]),
                    "Inconsistent exploratory replay")
        else:
            team, role = seat.split("-")
            require(info["signed"] == len(CASES)*3 and info["refused"] ==
                    sorted(v for (_, _, r), v in FAULTS.items() if r == role), "Recheck first attempts")
            require(info["cases"] == digest([records[team, code, n] for code in CASES for n in (1, 2, 3)]),
                    "Closure evidence changed")
    return snapshots


def report(results):
    people = results["participants"]
    for team in TEAMS:
        staff = [people[team+"-"+role] for role in SEATS]
        print(TOOLS[team], "signatures", sum(s["signed"] for s in staff),
              "refusals before signing", sum(len(s["refused"]) for s in staff),
              "lines per role", {role: row["lines"] for role, row in zip(SEATS, staff)})
    for name in READERS:
        print(name, *READERS[name], people[name]["scores"],
              "extra -O changes", len(people[name]["exploratory"]["changes"]))


if __name__ == "__main__":
    results = load(HERE / "results.json")
    review(results, read_rows())
    report(results)
