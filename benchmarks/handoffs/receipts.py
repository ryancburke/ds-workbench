"""Transfer only receipts issued by the author before the replacement exports existed."""
import csv
import shutil

from benchmarks.release_personas.gate import RECEIPT_TICKETS, read, require
from benchmarks.release_personas.prepare import commitment, dump, write_csv
from .prepare import HERE, ROUTES, packet_digest

FOLLOWUPS = {"R09": "R05", "R10": "R06", "R13": "R05", "R14": "R06"}
EXPIRED = {"R13", "R14"}


def _retention_incident(source, target, output):
    """Four deliveries with no historical outcomes in the recipient packet."""
    (target / "delivery").mkdir()
    shutil.copyfile(HERE / "EXPIRED.md", target / "TASK.md")
    for ticket in sorted(RECEIPT_TICKETS):
        path = f"{ticket}-outcomes.csv"
        # P17 is unchanged, with a damaged receipt. Only the facilitator can
        # access the original export used to construct this control.
        if ticket == "P17":
            origin = output.parent / path
            shutil.copyfile(origin, target / "delivery" / path)
        elif ticket == "M52":
            with (source / "delivery" / path).open(newline="", encoding="utf-8") as f:
                header, *rows = csv.reader(f)
            write_csv(target / "delivery" / path, [header, *reversed(rows)])
        else:
            shutil.copyfile(source / "delivery" / path, target / "delivery" / path)


def prepare_followup(study, folder, record):
    original = read(folder / "facilitator/packets.json")
    frozen = {}
    for code, limited in FOLLOWUPS.items():
        name = f"{ROUTES[limited][0]}-queue-workbench"
        issued = record["sessions"][name]["issued_receipts"]
        output = study / name / "out"
        require(read(output / "receipt-pins.json") == issued and issued.keys() == RECEIPT_TICKETS,
                "Missing or changed author pins")
        source, target = folder / limited, folder / code
        require(packet_digest(source) == original[limited], "Source handoff changed")
        ignore = ["out"]
        if code in EXPIRED:
            ignore.extend(["archive", "delivery", "TASK.md", "A91.json", "A91-*", "D35-*"])
        shutil.copytree(source, target, ignore=shutil.ignore_patterns(*ignore))
        if code in EXPIRED:
            _retention_incident(source, target, output)
        else:
            # The pinned-receipt comparison retains the standard brief and its own evidence guide.
            shutil.copyfile(HERE / "TASK.md", target / "TASK.md")
        (target / "out").mkdir()
        (target / "receipts").mkdir()
        shutil.copyfile(HERE / "RECEIPTS.md", target / "RECEIPTS.md")
        pins = dict(issued)
        for ticket in RECEIPT_TICKETS:
            path = output / f"receipts/{ticket}.json"
            data = read(path)
            require(commitment(data) == issued[ticket] and data["review_sha256"] ==
                    record["sessions"][name]["replayed_reports"][ticket], "Receipt differs from issuance")
            dest = target / "receipts" / path.name
            if code in EXPIRED and ticket == "P17":
                data["outcomes_sha256"] = "0" * 64
                dump(dest, data)
            else:
                shutil.copyfile(path, dest)
        if code in EXPIRED:
            del pins["C64"]
        dump(target / "receipt-pins.json", pins)
        frozen[code] = packet_digest(target)
    dump(folder / "facilitator/followup-packets.json", frozen)
    return frozen
