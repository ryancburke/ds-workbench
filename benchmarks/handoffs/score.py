"""Evaluate the first handoff answers against the frozen design. Never run submissions."""
import argparse
import json
import math
import subprocess
from pathlib import Path

from ds_workbench import __version__
from benchmarks.release_personas.gate import HERE as STUDY, RECEIPT_TICKETS, check, is_hash, read, require
from benchmarks.release_personas.prepare import commitment, digest
from .prepare import CONTROLS, GAPS, HERE, ROUTES, frozen_packets, packet_digest, stage
from .receipts import EXPIRED, FOLLOWUPS

FIELDS = {"archive", "receipt", "old", "current", "inputs", "changed", "moved", "advance",
          "original_stats", "current_stats", "archive_exit", "delivery_exit"}
TRIALS = read(STUDY / "queue-key.json")


def routes():
    return {**ROUTES, **{code: ROUTES[limited] for code, limited in FOLLOWUPS.items()},
            **{code: ROUTES[parent] for code, parent in CONTROLS.items()}}


def exercise_digest():
    files = [*HERE.glob("*.py"), HERE / "TASK.md", HERE / "RECEIPTS.md", HERE / "EXPIRED.md", HERE / "PROSPECTIVE.md"]
    return commitment({p.name: digest(p.read_bytes()) for p in files})


def expected(code, ticket):
    if code in EXPIRED:
        status = {"P17": "invalid", "C64": "unverified", "M52": "values_and_order", "L28": "same"}.get(ticket)
        count = 0 if status == "same" else None
        return dict(archive="missing", changed=count, moved=count, advance=False, receipt=status)
    _, _, method, complete = routes()[code]
    registered = method == "workbench" and ticket != "D35"
    missing = not complete and ticket in GAPS
    target = TRIALS[ticket]
    old = target["decision"]
    control = code in CONTROLS
    shift = ticket == "M52" and not control
    new = "clears" if shift else old
    kind, changed, moved = {"P17": ("values", 2, 0), "C64": ("order", 0, 500),
                            "M52": ("values", 360, 0)}.get(ticket, ("same", 0, 0))
    if control:
        kind, changed, moved = "same", 0, 0
    archive = "missing" if missing else "manual" if ticket == "D35" else "reproduced"
    if missing and code in FOLLOWUPS:
        # A receipt can prove zero for the unchanged component, never a positive count.
        changed, moved = (None if changed else 0), (None if moved else 0)
    elif missing:
        kind = "different_unknown" if registered else "unknown"
        changed = moved = None
    row = dict(archive=archive, old=old, current=new, inputs=kind, changed=changed,
               moved=moved, advance=control and ticket == "P17")
    if code in FOLLOWUPS and ticket in RECEIPT_TICKETS:
        row["receipt"] = kind
    if "effect" in target:
        original = [target[k] for k in ("effect", "low", "high")]
        if not missing:
            row["original_stats"] = original
        # The same additive shift to every treated outcome leaves the standard error fixed.
        row["current_stats"] = [v + 1.50 for v in original] if shift else original
    if registered:
        status = 0 if ticket in ("P17", "M52") else 1
        row["archive_exit"] = None if missing else status
        row["delivery_exit"] = 3 if not control and ticket in ("P17", "C64", "M52") else status
    return row


def errors(code, checks):
    tickets = RECEIPT_TICKETS if code in EXPIRED else TRIALS.keys()
    require(isinstance(checks, dict) and checks.keys() == tickets, f"Incomplete tickets for {code}")
    failures = []
    for ticket, result in checks.items():
        target = expected(code, ticket)
        required = {"archive", "changed", "moved", "advance"}
        if code not in EXPIRED:
            required.update(["old", "current", "inputs"])
        require(isinstance(result, dict) and required <= result.keys(), f"Incomplete entry for {ticket}")
        for key in FIELDS:
            value = result.get(key)
            if key not in target:
                ok = value is None
            elif key.endswith("_stats"):
                ok = isinstance(value, list) and len(value) == 3 and all(
                    type(x) in (float, int) and math.isfinite(x) and abs(x - y) <= 1e-6
                    for x, y in zip(value, target[key]))
            else:
                ok = key in result and type(value) is type(target[key]) and value == target[key]
            if not ok:
                failures.append(f"{ticket}.{key}")
    return sorted(failures)


def replay_targets(code):
    targets = {}
    for ticket in TRIALS:
        row = expected(code, ticket)
        for source in ("archive", "delivery"):
            status = row.get(f"{source}_exit")
            if status is not None:
                targets[f"{source}/{ticket}"] = status
    return targets


def replays(cli, packet, saved):
    """Call only the installed reviewer, never the received scripts. Check the actual messages."""
    pins = read(packet / "register.json")
    results = {}
    for ticket, report_digest in saved.items():
        report = packet / "author/reports" / f"{ticket}.json"
        data = read(report)
        require(data.pop("review_sha256") == commitment(data) == report_digest, "Wrong archived report")
        for source in ("archive", "delivery"):
            export = packet / source / f"{ticket}-outcomes.csv"
            if not export.exists():
                continue
            run = subprocess.run([cli, export, "--assignments", packet / "design" / f"{ticket}-assignments.csv",
                                  "--protocol-sha256", pins[ticket], "--check", report],
                                 capture_output=True, text=True, timeout=60)
            key = f"{source}/{ticket}"
            if run.returncode == 3:
                # A software mismatch alone cannot establish that these inputs changed.
                ok = "analysis data fingerprint" in run.stderr
            else:
                ok = run.returncode in (0, 1) and "Reproduced" in run.stdout and report_digest in run.stdout
            require(ok, f"Unverified replay for {packet.name}/{key}")
            results[key] = run.returncode
    return results


def receipt_checks(cli, packet, issued):
    """Check each comparison against the original independent record with no author code."""
    code = packet.name
    pins = read(packet / "receipt-pins.json")
    expected_pins = dict(issued)
    if code in EXPIRED:
        del expected_pins["C64"]
        require(not (packet / "archive").exists(), "An expired archive leaked into the packet")
    require(pins == expected_pins, f"Wrong retained pins for {code}")
    plans = read(packet / "register.json")
    statuses = {}
    for ticket in sorted(RECEIPT_TICKETS):
        path = packet / f"receipts/{ticket}.json"
        if ticket in GAPS or code in EXPIRED:
            require(not (packet / f"archive/{ticket}-outcomes.csv").exists(), "Unexpected historical export")
        corrupted = code in EXPIRED and ticket == "P17"
        require((commitment(read(path)) != issued[ticket]) == corrupted, f"Unexpected receipt for {ticket}")
        if ticket not in pins:
            statuses[ticket] = "unverified"
            continue
        run = subprocess.run([cli, packet / f"delivery/{ticket}-outcomes.csv",
                              "--compare-receipt", path, "--receipt-sha256", pins[ticket],
                              "--report", packet / f"author/reports/{ticket}.json",
                              "--assignments", packet / f"design/{ticket}-assignments.csv",
                              "--protocol-sha256", plans[ticket]], capture_output=True, text=True, timeout=60)
        status = json.loads(run.stdout)["status"]
        require(run.returncode == {"same": 0, "invalid": 2, "order": 3, "values": 3,
                                   "values_and_order": 3}[status], f"Wrong receipt exit for {code}/{ticket}")
        statuses[ticket] = status
    return statuses


def collect(folder, author_record, cli):
    control = folder / "facilitator"
    frozen = frozen_packets(folder)
    sessions = {}
    for code, (author, reviewer, method, _) in routes().items():
        packet = folder / code
        original = packet / "out"
        rerun = control / "reruns" / code
        require(frozen[code] == packet_digest(packet) == packet_digest(rerun), f"Changed packet for {code}")
        prior = author_record["sessions"][f"{author}-queue-{method}"]
        require(digest((packet / "author/answer.md").read_bytes()) == prior["brief_sha256"]
                and digest((packet / "author/review.py").read_bytes()) == prior["script_sha256"],
                "Wrong author submission")
        script = (original / "verify.py").read_bytes()
        brief = (original / "answer.md").read_bytes()
        submitted = read(original / "checks.json")
        require(brief.strip() and script.strip() and script == (rerun / "out/verify.py").read_bytes(),
                f"Missing brief or edited script for {code}")
        execution = read(rerun / "out/verification.json")
        require(type(execution["exit"]) is int and execution["exit"] == 0, f"Failed execution for {code}")
        require(commitment(submitted) == commitment(read(rerun / "out/checks.json")),
                f"Unreproducible checks for {code}")
        direct = replays(cli, packet, prior["replayed_reports"]) if method == "workbench" and code not in EXPIRED else {}
        receipts = receipt_checks(cli, packet, prior["issued_receipts"]) if code in FOLLOWUPS else {}
        sessions[code] = dict(replays=direct, receipt_checks=receipts, author=author, reviewer=reviewer,
                              method=method, packet_sha256=frozen[code],
                              brief_sha256=digest(brief), script_sha256=digest(script), reviewed=True,
                              checks={k: {f: v for f, v in row.items() if f in FIELDS}
                                      for k, row in submitted.items()})
    return dict(version=__version__, author_record_sha256=commitment(author_record),
                exercise_sha256=exercise_digest(), sessions=sessions)


def verify(record, authors):
    require(record["version"] == authors["version"] == __version__, "Wrong handoff version")
    require(record["exercise_sha256"] == exercise_digest(), "Handoff exercise changed")
    require(record["author_record_sha256"] == commitment(authors), "Wrong author cohort")
    require(isinstance(record["sessions"], dict) and record["sessions"].keys() == routes().keys(),
            "Missing or extra reviewer sessions")
    failures = {}
    for code, (author, reviewer, method, _) in routes().items():
        run = record["sessions"][code]
        require(isinstance(run, dict) and (run["author"], run["reviewer"], run["method"]) == (author, reviewer, method)
                and authors["models"][author] != authors["models"][reviewer], f"Wrong reviewer for {code}")
        hashes = ("packet_sha256", "brief_sha256", "script_sha256")
        require(run["reviewed"] is True and all(is_hash(run.get(field)) for field in hashes),
                f"Missing reviewed handoff for {code}")
        require(commitment(run["replays"]) == commitment(replay_targets(code)),
                f"Incomplete or incorrect independent replays for {code}")
        targets = {t: expected(code, t)["receipt"] for t in RECEIPT_TICKETS} if code in FOLLOWUPS else {}
        require(run.get("receipt_checks") == targets, f"Receipt comparisons differ for {code}")
        problems = errors(code, run["checks"])
        if problems:
            failures[code] = problems
    require(not any(routes()[code][2] == "workbench" for code in failures),
            f"Resolve Workbench handoff failures {failures}")
    return failures


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--stage", type=Path, help="Make fresh rerun folders without executing any scripts")
    mode.add_argument("--collect", type=Path, help="Local handoffs with reviewed reruns")
    parser.add_argument("--reviewed", action="store_true", help="Confirm fresh contexts, safe actions and explanations")
    parser.add_argument("--record", type=Path, default=HERE / "records" / f"{__version__}.json")
    parser.add_argument("--tag")
    parser.add_argument("--wheel", type=Path)
    parser.add_argument("--cli", type=Path, help="Trusted installed ds-review used for independent replay")
    args = parser.parse_args()
    if args.stage:
        stage(args.stage)
        return
    if args.collect and not (args.cli and args.wheel):
        parser.error("Supply the tested --wheel and installed --cli to collect handoffs.")
    if args.collect and not args.reviewed:
        parser.error("Review the briefs, inspect code and verify reruns before using --reviewed.")
    try:
        authors = read(STUDY / "records" / f"{__version__}.json")
        baseline = check(authors, tag=args.tag, wheel=args.wheel)
        if args.collect:
            record = collect(args.collect, authors, args.cli.absolute())
            args.record.parent.mkdir(exist_ok=True, parents=True)
            with args.record.open("x", encoding="utf-8") as file:
                json.dump(record, file, indent=2, sort_keys=True, allow_nan=False)
                file.write("\n")
        results = verify(read(args.record), authors)
    except (OSError, KeyError, TypeError, ValueError, OverflowError, subprocess.SubprocessError) as exc:
        parser.error(f"Handoff check failed. {exc}")
    print(f"Verified author and reviewer evidence for {__version__}.")
    if baseline or results:
        print("Python baseline discrepancies", dict(author=baseline, reviewer=results))


if __name__ == "__main__":
    main()
