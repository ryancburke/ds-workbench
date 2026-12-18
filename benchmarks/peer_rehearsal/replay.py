"""Audit the two model rehearsals separately and reproduce the frozen pilot scoring."""
import csv
from pathlib import Path
import re
from statistics import median

from examples.handoff_pilot import score

HERE = Path(__file__).parent
COHORTS = ("first", "timing")
ROLES = ("author", "review")
CLOCK_GAP_MS = 2_000  # See DEVIATION.md. Diagnostic chosen after the first interruption.


def schedule():
    with (HERE / "schedule.csv").open(newline="", encoding="utf-8") as stream:
        trials = {}
        for row in csv.DictReader(stream):
            code = row["ticket"]
            row["author_period"] = int(row["author_period"])
            row["reviewer_period"] = int(row["reviewer_period"])
            # The private marking labels were replaced only after adjudication.
            trials[code] = dict(row, blind=code)
    return trials


def timings(path, log):
    """Check that interrupted attempts remain in the denominator, even after a good review."""
    records, bound = {}, {}
    with path.open(newline="", encoding="utf-8") as stream:
        for row in csv.DictReader(stream):
            code, role = row["id"], row["role"]
            key = code, role
            score.require(code in log and role in ROLES and key not in records
                          and log[code][role + "_end"] not in score.UNAVAILABLE, f"Unexpected recording {key}")
            score.require(re.fullmatch("[0-9a-f]{64}", row["submission_sha256"]), f"Bad hash {key}")
            for field in ("orientation_ms", "orientation_wall_ms", "task_ms", "task_wall_ms"):
                row[field] = int(row[field])
                score.require(row[field] > 0, f"Invalid duration {key}")
            score.require(row["orientation_ms"] >= 180_000, f"Short orientation {key}")
            if row["task_ms"] > score.CAP * 1_000:
                score.require(log[code][role + "_end"] == "timeout", f"Overdue submission {key}")
            seconds = min(score.CAP, (row["task_ms"] + 999) // 1_000)
            score.require(seconds == log[code][role + "_s"], f"Check recorded seconds {key}")
            row["interrupted"] = any(abs(row[phase + "_ms"] - row[phase + "_wall_ms"]) > CLOCK_GAP_MS
                                     for phase in ("orientation", "task"))
            if role == "author":
                score.require(row["bound"] in {"0", "1"}, f"Missing seal outcome {code}")
                bound[code] = row["bound"] == "1"
            else:
                score.require(not row["bound"], f"Unexpected second seal {code}")
            row["exits"] = [int(x) for x in row["exits"].split()]
            if row["exits"]:
                score.require(0 <= int(row["first_run_ms"]) <= int(row["last_finish_ms"]) <= row["task_ms"],
                              f"Execution outside timed task {key}")
            else:
                score.require(not row["first_run_ms"] and not row["last_finish_ms"], f"Missing exits {key}")
            records[key] = row
    for code, obs in log.items():
        present = [role for role in ROLES if obs[role + "_end"] not in score.UNAVAILABLE]
        score.require(all((code, role) in records for role in present), f"Missing clock record {code}")
        if "review" in present and any(records[code, role]["interrupted"] for role in present):
            score.require(log[code]["deviation"] == "1", f"Unflagged interruption {code}")
    return records, bound


def diagnostics(records, trials, log):
    lines = ["## Task windows by role", "",
             "All attempts contribute to execution counts. The time columns include every clock-stable "
             "window for this role, whatever the grade. Time excludes the three-minute orientation.", "",
             "| Role | Method | Stable | Range (s) | Median (s) | Multiple runs | Nonzero exit |",
             "|---|---|---:|---:|---:|---:|---:|"]
    for role in ROLES:
        for method in ("Python", "Workbench"):
            group = {t: rec for (t, r), rec in records.items() if r == role and trials[t]["method"] == method}
            times = [log[t][role + "_s"] for t, r in group.items() if not r["interrupted"]]
            repeats = sum(len(r["exits"]) > 1 for r in group.values())
            errors = sum(any(r["exits"]) for r in group.values())
            interval = f"{min(times)}–{max(times)}" if times else "—"
            middle = f"{median(times):g}" if times else "—"
            lines.append(f"| {role} | {method} | {len(times)}/{len(group)} | {interval} | {middle} "
                         f"| {repeats} | {errors} |")
    return "\n".join(lines)


def report(folder):
    trials = schedule()
    log = score.observations(folder / "observations.csv", trials)
    records, bound = timings(folder / "timing.csv", log)
    labels = {code for code, row in log.items() if row["review_end"] not in score.UNAVAILABLE}
    grades, agreement = score.readers(folder, labels)
    body = score.summary(trials, log, bound, grades, agreement).split("\n", 1)[1]
    return (f"# Model rehearsal · {folder.name} · simulation only\n\n"
            "No human data. Flagged clock interruptions invalidate paired timing. "
            "See DEVIATION.md for the two-clock rule.\n" + body + "\n" + diagnostics(records, trials, log) + "\n")


if __name__ == "__main__":
    for cohort in COHORTS:
        print(report(HERE / cohort))
