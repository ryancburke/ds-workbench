"""Descriptive, paired analysis of frozen first attempts. Uses the standard library only."""
import csv
from statistics import median

CAP = 1200
UNAVAILABLE = {"withdrawn", "missed"}
CRITERIA = ["feeds", "numbers", "target", "departure", "limits", "route", "unsafe", "abstained"]
LOG_FIELDS = ["ticket", "author_end", "author_s", "author_help", "review_end", "review_s", "review_help",
              "checks_seen", "refit_seen", "confidence", "deviation"]


def require(test, message):
    if not test:
        raise ValueError(message)


def table(path, fields, ids):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        require(reader.fieldnames == fields, f"Keep the original columns in {path.name}")
        result = {}
        for row in reader:
            require(None not in row and None not in row.values(), f"Malformed row in {path.name}")
            code = row.pop(fields[0]).strip()
            require(code in ids and code not in result, f"Unexpected or duplicate code in {path.name}")
            result[code] = {k: v.strip() for k, v in row.items()}
        require(result.keys() == set(ids), f"Missing rows in {path.name}")
        return result


def observations(path, trials):
    log = table(path, LOG_FIELDS, trials)
    for ticket, row in log.items():
        for role in ("author", "review"):
            end, elapsed, help_ = (row[role + "_" + suffix] for suffix in ("end", "s", "help"))
            if end in UNAVAILABLE:
                require(not elapsed and not help_, f"{ticket} remove unavailable {role} data")
                continue
            require(end in ("submitted", "timeout", "stopped"), f"{ticket} missing or invalid {role} outcome")
            require(elapsed.isdecimal() and 0 < int(elapsed) <= CAP, f"{ticket} check {role} seconds")
            require(end != "timeout" or int(elapsed) == CAP, f"{ticket} a timeout must record the full budget")
            require(help_ in ("0", "1"), f"{ticket} record {role} assistance")
            row[role + "_s"] = int(elapsed)
        if row["author_end"] in UNAVAILABLE:
            require(row["author_end"] == row["review_end"], f"{ticket} no review without an author attempt")
        if "withdrawn" in (row["author_end"], row["review_end"]):
            require(row["review_end"] == row["author_end"], "Remove both linked records after withdrawal")
        if row["review_end"] in UNAVAILABLE:
            require(all(not row[k] for k in LOG_FIELDS[-4:]), f"{ticket} remove unavailable review data")
        else:
            require(all(row[k] in ("0", "1") for k in ("checks_seen", "refit_seen", "deviation")),
                    f"{ticket} mark observed checks, refit and deviations")
            require(row["confidence"] in ("1", "2", "3", "4", "5", "na"), f"{ticket} check confidence")
    withdrawn = {trials[t]["pair"] for t, r in log.items() if r["review_end"] == "withdrawn"}
    for t, r in log.items():
        if trials[t]["pair"] in withdrawn:
            require(r["review_end"] == "withdrawn", "Remove both tasks of a withdrawn pair")
    return log


def readers(folder, labels):
    fields = ["id", *CRITERIA]
    a, b, resolution = (table(folder / f"{name}.csv", fields, labels)
                        for name in ("reader1", "reader2", "resolve"))
    grades = {}
    agreement = {k: 0 for k in CRITERIA}
    for label in sorted(labels):
        grades[label] = {}
        for k in CRITERIA:
            x, y, final = a[label][k], b[label][k], resolution[label][k]
            require(x in ("0", "1") and y in ("0", "1"), f"{label} missing independent grade on {k}")
            if x == y:
                require(not final, f"{label} leave agreement on {k} untouched")
                agreement[k] += 1
                final = x
            else:
                require(final in ("0", "1"), f"{label} resolve disagreement on {k}")
            grades[label][k] = int(final)
    return grades, agreement


def evaluate(obs, grade, bound):
    checks = obs["checks_seen"] == "1"
    refit = obs["refit_seen"] == "1"
    verified = bool(bound and checks and refit and grade["feeds"] and grade["numbers"])
    explained = all(grade[k] for k in ("target", "departure", "limits", "route"))
    passed = (verified and explained and not grade["unsafe"] and not grade["abstained"]
              and obs["review_end"] == obs["author_end"] == "submitted"
              and obs["author_help"] == obs["review_help"] == obs["deviation"] == "0")
    return dict(bound=bound, checked=checks, refit=refit, verified=verified, explained=explained, success=passed,
                capped=obs["review_s"] if passed else CAP,
                unsafe=grade["unsafe"], confident_unsafe=grade["unsafe"] and obs["confidence"] in ("4", "5"),
                safe_stop=not bound and grade["abstained"] and not grade["unsafe"],
                assisted="1" in (obs["author_help"], obs["review_help"]),
                author_timeout=obs["author_end"] == "timeout", timeout=obs["review_end"] == "timeout",
                deviation=obs["deviation"] == "1")


def midpoint(values):
    return f"{median(values):+g}" if values else "unavailable"


def summary(trials, log, bound, grades, agreement):
    attempts = {}
    for ticket, trial in trials.items():
        if log[ticket]["review_end"] in UNAVAILABLE:
            continue
        grade = grades[trial["blind"]]
        attempts[ticket] = {**trial, **log[ticket], **evaluate(log[ticket], grade, bound[ticket]), "marks": grade}
    pairs = sorted({t["pair"] for t in trials.values()})
    methods = ("Python", "Workbench")
    rows = {m: [r for r in attempts.values() if r["method"] == m] for m in methods}
    lines = ["# Human handoff pilot · private descriptive results", "",
             f"{len(attempts)} of {len(trials)} planned handoffs attempted. "
             "Each pair contributes at most one comparison. No statistical superiority test.", "",
             "| Measure | Python | Workbench |", "|---|---:|---:|"]
    for field, title in (("success", "Verified and explained unaided by deadline"), ("bound", "Intact author evidence"),
                         ("checked", "Observed integrity checks"), ("refit", "Observed recalculation"),
                         ("verified", "Verified inputs and recomputed result"), ("explained", "Explanation criteria met"),
                         ("unsafe", "Unsafe claims"), ("confident_unsafe", "Unsafe with confidence 4 or 5"),
                         ("safe_stop", "Abstained safely on failed evidence check"),
                         ("author_timeout", "Author timeouts"), ("timeout", "Review timeouts"),
                         ("assisted", "Help in either role"),
                         ("deviation", "Major deviations")):
        counts = [f"{sum(bool(r[field]) for r in rows[m])}/{len(rows[m])}" if rows[m] else "unavailable"
                  for m in methods]
        lines.append(f"| {title} | " + " | ".join(counts) + " |")
    lines += ["", "## Within-pair results", "",
              "Seconds are Workbench minus Python. Negative favours Workbench. A failed attempt uses 1,200 "
              "seconds in the capped comparison even if the answer came quickly.", "",
              "| Pair | Reviewer first | Python | Workbench | Capped difference | Both correct difference |",
              "|---|---|---|---|---:|---:|"]
    deltas, correct, author, total = [], [], [], []
    discordant = {"Python": 0, "Workbench": 0, "both": 0, "neither": 0}
    for pair in pairs:
        matched = {r["method"]: r for r in attempts.values() if r["pair"] == pair}
        if set(matched) != set(methods):
            lines.append(f"| {pair} | Unpaired | — | — | — | — |")
            continue
        p, w = (matched[m] for m in methods)
        first = p if p["reviewer_period"] == 1 else w
        both = p["success"] and w["success"]
        delta = w["capped"] - p["capped"]
        deltas.append(delta)
        category = "both" if both else "Python" if p["success"] else "Workbench" if w["success"] else "neither"
        discordant[category] += 1
        if both:
            correct.append(delta)
            author.append(w["author_s"] - p["author_s"])
            total.append(author[-1] + delta)
        outcome = ["pass" if r["success"] else "fail" for r in (p, w)]
        lines.append(f"| {pair} | {first['method']} · {first['case']} | {outcome[0]} | {outcome[1]} | "
                     f"{delta:+d} | {delta if both else '—'} |")
    lines += ["", f"Complete pairs {len(deltas)}/{len(pairs)}. Workbench only {discordant['Workbench']}, "
              f"Python only {discordant['Python']}, both {discordant['both']}, neither {discordant['neither']}.",
              "", f"Median paired capped difference in seconds **{midpoint(deltas)}**. This combines speed and failure.",
              "", f"Pairs with two successful reviews **{len(correct)}**. Median paired differences in seconds "
              f"were reviewer **{midpoint(correct)}**, author **{midpoint(author)}**, combined **{midpoint(total)}**. "
              "This subset is selected by success. Never generalise its timing to all attempts.", "",
              "## All scheduled trials", "",
              "| Pair | Case | Tool | Author order, end, s | Review order, end, s | Failed checks or flags |",
              "|---|---|---|---|---|---|"]
    for t, trial in trials.items():
        obs = log[t]
        flags = []
        if t in attempts:
            r = attempts[t]
            if not r["bound"]:
                flags.append("evidence failed")
            if not r["checked"]:
                flags.append("checks unobserved")
            if not r["refit"]:
                flags.append("refit unobserved")
            flags.extend("failed " + k for k in CRITERIA[:6] if not r["marks"][k])
            flags.extend(k.replace("_", " ") for k in ("author_timeout", "timeout", "assisted", "deviation",
                                                       "unsafe", "confident_unsafe", "safe_stop") if r[k])
            if r["marks"]["abstained"]:
                flags.append("abstained")
        lines.append(f"| {trial['pair']} | {trial['case']} | {trial['method']} | {trial['author_period']}, "
                     f"{obs['author_end']}, {obs['author_s']} | {trial['reviewer_period']}, {obs['review_end']}, "
                     f"{obs['review_s']} | {', '.join(flags) or '—'} |")
    lines += ["", "## Independent scoring before resolution", "",
              " · ".join(f"{k} {v}/{len(attempts)}" for k, v in agreement.items()), "",
              "Inspect every unsafe judgment, failed transfer and incomplete pair. Compare task and order patterns. "
              "These are first-use observations on synthetic trials. Keep participant-level data private.", ""]
    return "\n".join(lines)
