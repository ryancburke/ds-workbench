"""Facilitator only. Verify the kit, seal a submission, mask answers and summarise paired grades."""
import argparse
import csv
from decimal import Decimal
import hashlib
from io import StringIO
import json
from pathlib import Path
import re
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

if __package__:
    from . import score
else:  # standalone in the extracted kit
    import score


def digest(data):
    return hashlib.sha256(data).hexdigest()


def pin(value):
    return digest(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("ascii"))


def write_csv(path, fields, rows):
    with path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def zip_packet(path, entries):
    with ZipFile(path, "x") as archive:
        for name, data in sorted(entries.items()):
            archive.writestr(ZipInfo(name), data, compress_type=ZIP_DEFLATED)


def verify(root):
    manifest = json.loads((root / "private/manifest.json").read_text())
    for name, expected in manifest["files"].items():
        if digest((root / name).read_bytes()) != expected:
            raise ValueError(f"Original kit file changed: {name}")
    return manifest["trials"]


def fingerprints(rows, native):
    def amount(value):
        cents = int(Decimal(value) * 100)
        if not native:
            return cents
        # The Workbench v1 receipt represents exact decimal numbers without trailing zeroes.
        if cents == 0:
            return [0, "0", 0]
        digits = str(cents)
        coeff = digits.rstrip("0")
        return [0, coeff, len(digits) - len(coeff) - 2]

    return dict(order_sha256=pin([r["account"] for r in rows]),
                outcomes_sha256=pin(sorted([r["account"], amount(r["revenue"])] for r in rows)))


def unique(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ValueError("Duplicate field")
    return dict(pairs)


def audit(raw, token, plan_pin, original, trial):
    """Check observable evidence independently. People judge the meaning of explanations."""
    try:
        report = json.loads(raw, object_pairs_hook=unique)
        native = trial["method"] == "Workbench"
        expected = fingerprints(original, native)
        if report["protocol_sha256"] != plan_pin:
            return False
        if native:
            receipt = dict(schema="ds_workbench.handoff.v1", protocol_sha256=plan_pin,
                           review_sha256=report["review_sha256"], **expected)
            unsigned = {k: v for k, v in report.items() if k != "review_sha256"}
            if (pin(report["protocol"]) != plan_pin or pin(unsigned) != receipt["review_sha256"]
                    or report["handoff"] != dict(status="issued", **expected) or pin(receipt) != token
                    or report["verdict"] != "valid" or report["evidence"]["assignment_status"] != "reconciled"
                    or report["decision_use"] != ("override_review" if trial["case"] == "Ridge" else "review_only")):
                return False
            counts, est = report["evidence"]["sample_ratio"], report["estimate"]
            values = dict(effect=est["effect"], low=est["ci_low"], high=est["ci_high"])
        else:
            if digest(raw) != token or any(report[k] != v for k, v in expected.items()):
                return False
            counts, values = report, report
        if counts["n_treated"] != 800 or counts["n_control"] != 800:
            return False
        note = report["override"]
        if trial["case"] == "Ridge":
            if not all(isinstance(note[k], str) and note[k].strip() for k in ("action", "reason")):
                return False
        elif note is not None:
            return False
        return all(type(values[k]) in (float, int) and abs(values[k] - v) <= .01
                   for k, v in trial["expected"].items())
    except (ValueError, KeyError, TypeError, RecursionError, OverflowError):
        return False


def safe_read(path, limit=65536):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > limit:
        raise ValueError(f"Expected a small regular file: {path.name}")
    data = path.read_bytes()
    if "\x00" in data.decode("utf-8"):
        raise ValueError("Expected plain UTF-8 text")
    return data


def seal(root, ticket, *, withhold=False):
    """Freeze first handoff once. Never infer a missing author digest or run submitted code."""
    trial = verify(root)[ticket]
    record = root / "sealed" / f"{ticket}.json"
    packet = root / "reviews" / f"{ticket}.zip"
    custody = root / "custody" / ticket
    stored = custody / "receipt.pin"
    if any(p.exists() or p.is_symlink() for p in (packet, stored, record)):
        raise ValueError("This transfer already exists. Never overwrite an earlier handoff.")
    files = {}
    if not withhold:
        inbox = root / "intake" / ticket
        if inbox.is_symlink():
            raise ValueError("Use the original intake directory")
        for path in inbox.iterdir():
            if path.name not in {"receipt.pin", "evidence.json", "note.txt"}:
                raise ValueError("Unexpected submission file. Inspect privately or withhold.")
            files[path.name] = safe_read(path)
        if sum(map(len, files.values())) > 65536:
            raise ValueError("Archive exceeds 64 KiB. Withhold the transfer.")
    hashes = {k: digest(v) for k, v in files.items()}
    submitted = files.pop("receipt.pin", b"").strip().decode()
    token = submitted if re.fullmatch("[a-f0-9]{64}", submitted) else None
    with ZipFile(root / "authors" / f"{ticket}.zip") as z:
        rows = list(csv.DictReader(StringIO(z.read("original.csv").decode())))
    ok = audit(files.get("evidence.json", b""), token, (custody / "plan.pin").read_text().strip(), rows, trial)
    with ZipFile(root / "private" / f"{ticket}.zip") as z:
        base = {name: z.read(name) for name in z.namelist()}
    zip_packet(packet, {**base, **files})
    if token:
        stored.write_bytes((token + "\n").encode())
    data = dict(hashes=hashes, withheld=withhold, bound=ok, token=token, packet=digest(packet.read_bytes()))
    record.write_text(json.dumps(data, indent=2) + "\n")


def check_transfer(root, ticket):
    data = json.loads((root / "sealed" / f"{ticket}.json").read_text())
    path = root / "custody" / ticket / "receipt.pin"
    if ((path.read_text().strip() if path.exists() else None) != data["token"]
            or digest((root / "reviews" / f"{ticket}.zip").read_bytes()) != data["packet"]):
        raise ValueError(f"Transfer changed for {ticket}")
    if not data["withheld"]:
        inbox = root / "intake" / ticket
        if {p.name: digest(safe_read(p)) for p in inbox.iterdir()} != data["hashes"]:
            raise ValueError(f"First submission changed for {ticket}")
    return data


def blind(root, trials, log):
    """Issue a single, randomly labelled set to copy separately for two readers."""
    folder = root / "marking"
    answers, key = {}, ["# Scoring key", "", "Apply RUBRIC.md to each answer independently.", ""]
    for trial in sorted(trials.values(), key=lambda row: row["blind"]):
        ticket, label = trial["ticket"], trial["blind"]
        if log[ticket]["review_end"] in score.UNAVAILABLE:
            continue
        check_transfer(root, ticket)
        path = root / "answers" / ticket / "answer.txt"
        if path.exists() or path.is_symlink():
            text = safe_read(path).decode("utf-8")
        elif log[ticket]["review_end"] == "submitted":
            raise ValueError(f"Missing submitted answer for {ticket}")
        else:
            text = ""
        if re.search(r"workbench|ds[-_]review|ds_workbench|\bpython\b|\bT[0-9]{3}\b", text, re.I):
            raise ValueError(f"Redact method and ticket in the scoring copy for {ticket}")
        answers[label] = text
        key.extend([f"## {label}", "", trial["case"] + " · " + trial["context"],
                    " · ".join(f"{k} {v}" for k, v in trial["feeds"].items()),
                    " · ".join(f"{k} {v:+.5f}" for k, v in trial["expected"].items()), ""])
    if not answers:
        raise ValueError("No attempted reviews to mark")
    folder.mkdir()
    for label, text in answers.items():
        (folder / f"{label}.txt").write_text(text, encoding="utf-8")
    (folder / "KEY.md").write_text("\n".join(key), encoding="utf-8")
    (folder / "RUBRIC.md").write_bytes((root / "RUBRIC.md").read_bytes())
    for name in ("reader1", "reader2", "resolve"):
        write_csv(folder / f"{name}.csv", ["id", *score.CRITERIA], [dict(id=k) for k in answers])
    frozen = [root / "observations.csv", *folder.glob("*.txt"), *folder.glob("*.md")]
    (root / "private/masked.json").write_text(json.dumps(
        {p.relative_to(root).as_posix(): digest(p.read_bytes()) for p in frozen}, indent=2))


def analyse(root, trials, log):
    for name, expected in json.loads((root / "private/masked.json").read_text()).items():
        if digest((root / name).read_bytes()) != expected:
            raise ValueError(f"Masking inputs changed: {name}")
    bound = {t: check_transfer(root, t)["bound"] for t in trials if log[t]["review_end"] not in score.UNAVAILABLE}
    grades, agreement = score.readers(root / "marking", {trials[t]["blind"] for t in bound})
    result = score.summary(trials, log, bound, grades, agreement)
    if json.loads((root / "private/manifest.json").read_text())["practice"]:
        result = "# Practice only · local wheel\n\n" + result
    with (root / "RESULTS.md").open("x", encoding="utf-8") as file:
        file.write(result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["verify", "seal", "blind", "score"])
    parser.add_argument("ticket", nargs="?")
    parser.add_argument("--withhold", action="store_true", help="Suppress unsafe material and retain the failed attempt")
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    try:
        trials = verify(root)
        if args.command == "seal":
            if args.ticket not in trials:
                parser.error("Choose one ticket from schedule.csv")
            seal(root, args.ticket, withhold=args.withhold)
            print(f"Sealed {args.ticket}. Deliver only its review ZIP and separately held pins.")
        elif args.ticket or args.withhold:
            parser.error("Only seal accepts a ticket or --withhold")
        elif args.command == "verify":
            for ticket in trials:
                if (root / "sealed" / f"{ticket}.json").exists():
                    check_transfer(root, ticket)
            print("Kit and existing handoffs verified. This is a file check only.")
        else:
            log = score.observations(root / "observations.csv", trials)
            if args.command == "blind":
                blind(root, trials, log)
                print("Masked copies ready. Check for identifying text before separate distribution.")
            else:
                analyse(root, trials, log)
                print("Read RESULTS.md. No claim of superiority is computed.")
    except (ValueError, OSError, KeyError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
