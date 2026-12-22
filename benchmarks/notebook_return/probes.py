"""One change at a time in throwaway copies of the synthetic issued inputs."""
import csv

GO = {"join", "boundary", "fixed"}
REPAIRS = {"swap": "corrected", "lag": "mature", "unsigned": "signed"}


def variants(case):
    if case in GO:
        return {"unsigned": False, "misassigned": False}
    return {REPAIRS[case]: True}


def change(folder, case, variant):
    if variant not in variants(case):
        raise ValueError("Check probe assignment")
    path = folder / ("latest.csv" if variant in {"misassigned", "corrected"} else "delivery.csv")
    with path.open(newline="") as stream:
        header, *rows = csv.reader(stream)
    if variant == "misassigned":
        rows[0][1] = next(row[1] for row in rows if row[1] != rows[0][1])
    elif variant == "corrected":
        left, right = (next(row for row in rows if row[0] == key) for key in ("NA", "003"))
        left[0], right[0] = right[0], left[0]
    else:
        latest, = [row for row in rows if row[0] == "latest"]
        if variant == "mature":
            latest[1] = "2026-09-13T12:00:00Z"
        else:
            latest[3] = "signed" if variant == "signed" else ""
    with path.open("w", newline="") as stream:
        csv.writer(stream, lineterminator="\n").writerows([header, *rows])
