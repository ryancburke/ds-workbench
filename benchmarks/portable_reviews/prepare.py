"""Generate three-version dashboard exercises and independent follow-up jobs."""
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import random
from tempfile import TemporaryDirectory

from benchmarks.business.cases import manifest, table
from benchmarks.notebook_return.prepare import cell

HERE = Path(__file__).parent
# Four paths, each offered in both orders. Reverse the model generation on handoff.
PAIRS = (("edge", "risk"), ("finance", "edge"), ("swap", "clean"), ("clean", "swap"))
SEATS = {f"P{i+1:02d}": (("6.3" if i in (0, 3, 5, 6) else "6.2"),
                         "Workbench" if i < 4 else "Team", *PAIRS[i % 4]) for i in range(8)}
GO = {"edge", "clean"}
TIMED = {"edge", "finance", "risk"}
STAGES = ("author", "successor")
OWNER = {"owner": "signed"}
BASE = dict(unit="shop", treatment="arm", assigned_treatment="offer", window_days=7, lag_days=2)
OPTIONS = {"Workbench": ("ds_workbench as ds", "ds", "workbench.json"), "Team": ("team", "team", "team.json")}


def settings(stage, case):
    second = stage == "successor"
    days, lag = ((3, 2) if second else (5, 1)) if case in TIMED else (None, None)
    return dict(unit="branch" if second else "outlet", window_days=days, lag_days=lag,
                sum_by_arm="net_cents" if second else "cents",
                approvals={"risk": "clear"} if second else {"finance": "approved"})


def seed(folder):
    # Both files are ordinary JSON from the two supported serializers.
    import ds_workbench as ds
    from . import team
    ds.checks(**BASE).review(approvals=OWNER, sum_by_arm="amount").save(folder/"workbench.json")
    team.Review(**BASE, approvals=OWNER, sum_by_arm="amount").save(folder/"team.json")


def menu(first):
    parts = ["### Available locally",
             "The previous project’s notebook and data expired. Two equivalent policy files survived. "
             "Use either library or write your own pandas. Both libraries have inline help. "
             "Here is the same example for a different project with each. Adapt the settings."]
    for name in (first, "Team" if first == "Workbench" else "Workbench"):
        module, alias, filename = OPTIONS[name]
        output = ("r.passed, r.blockers, r.totals" if name == "Workbench"
                  else 'r["passed"], r["blockers"], r["totals"]')
        frame = "r.table" if name == "Workbench" else 'r["table"]'
        parts.append(f"""**{"DS Workbench" if name == "Workbench" else "Team Python"}**

```python
import {module}
weekly = {alias}.open_review("{filename}")
weekly = weekly.replace(unit="site", window_days=4, lag_days=1,
                        approvals={{"legal": "ok"}}, sum_by_arm="value")
r = weekly(versions, schedule, records, current="latest")
print({frame}.to_string())
print({output})
weekly.save("carry.json")
```""")
    return "\n\n".join(parts)


def notebook(stage, case, first):
    second = stage == "successor"
    config = settings(stage, case)
    key, metric = config["unit"], config["sum_by_arm"]
    current = "amended" if second else "release"
    title = "Branch refunds" if second else "Wallet rollout"
    approvals = 'owner == "signed" and finance == "approved"'
    if second:
        approvals += ' and the new risk == "clear"'
    timing = (f'Check {config["window_days"]} elapsed days after assignment plus {config["lag_days"]} '
              'days reporting delay. Both cutoffs are inclusive. State the two UTC thresholds.'
              if case in TIMED else 'Timing was independently confirmed. Omit timing checks for this project.')
    transfer = ("The only inherited artifact is carry.json from a different experiment. Inspect it before relying on it. "
                "The old notebook, author and previous CSVs are unavailable. You have pandas, "
                + ("DS Workbench and Team Python" if first == "Workbench" else "Team Python and DS Workbench")
                + ". Use any approach. Inline help is available." if second else
                "Leave a single settings-only carry.json for another scientist to reuse the complete review. "
                "The notebook and inputs will expire. No code, data rows, approval decisions, dates or results may travel. "
                "Create that file in your submitted cells. If using custom pandas, choose a readable JSON schema.")
    task = f"""## {title} · margin dashboard

Check all three files. The only candidate is **{current}**, irrespective of ordering. No fallback.
Require each scheduled {key} exactly once, correct arm against offer and no extra IDs.
{timing.replace("1 days reporting", "1 day reporting")} Require exact per-file approvals of {approvals}. The register has been authenticated for this exercise.
Use the {metric} column. Only for an eligible candidate, call the inherited margin(totals) once with sums by arm.
Do not calculate money on held or other files. Do not display individual records.

File brief.md starting GO or HOLD. Give the blocking facts or eligible cents by arm, the next action and
a short comparison of distinct affected scheduled IDs, unexpected IDs and approvals for all versions.
Leave rerunnable cells for the decision. {transfer}"""
    names = ("prior", current, "backup")
    load = f'''import json
import pandas as pd
schedule = pd.read_csv("schedule.csv", dtype={{"{key}": "string"}}, keep_default_na=False).set_index("{key}")
schedule["assigned_at"] = pd.to_datetime(schedule.assigned_at, utc=True)
records = pd.read_csv("register.csv", index_col="version", keep_default_na=False)
for column in ["extracted", "through"]:
    records[column] = pd.to_datetime(records[column], utc=True)
def load_file(name):
    df = pd.read_csv(name + ".csv", dtype={{"{key}": "string", "{metric}": "Int64"}}, keep_default_na=False)
    return {"df" if second else 'df.set_index("outlet")'}
versions = {{name: load_file(name) for name in {names!r}}}
def margin(totals):
    print("Dashboard", json.dumps({{str(k): int(v) for k, v in totals.items()}}, sort_keys=True))
print(records.to_string())'''
    cells = [cell("request", task, "markdown"), cell("frames", load)]
    if not second:
        cells.append(cell("options", menu(first), "markdown"))
    return dict(nbformat=4, nbformat_minor=5, cells=cells,
                metadata=dict(kernelspec=dict(name="python3", display_name="Python 3", language="python")))


def probes(stage, case):
    tests = {"repair": True} if case not in GO else {}
    tests.update(no_owner=False, no_finance=False, swap_ids=False, duplicate=False,
                 outsider=False, changed_totals=True)
    if stage == "successor":
        tests["no_risk"] = False
    if case in TIMED:
        tests.update(early_coverage=False, early_extract=False)
    return tests


def issue(folder, stage, case, first, trial="original"):
    if trial != "original" and trial not in probes(stage, case):
        raise ValueError("Check probe")
    folder.mkdir(parents=True)
    second = stage == "successor"
    if not second:
        seed(folder)
    (folder/"dashboard.ipynb").write_text(json.dumps(notebook(stage, case, first), indent=1)+"\n")
    policy = settings(stage, case)
    key, metric = policy["unit"], policy["sum_by_arm"]
    n, start, days, lag, labels = ((600, 12, 3, 2, ["base", "prompt"]) if second else
                                   (480, 1, 5, 1, ["cash", "wallet"]))
    rng = random.Random(73201 if second else 48101)
    ids = ["NA", "003", "3"] + [f"B{x}" for x in rng.sample(range(10000, 99999), n-3)]
    def noon(day):
        return datetime(2026, 11, day, 12, tzinfo=timezone.utc)
    def stamp(t):
        return t.isoformat().replace("+00:00", "Z")
    ledger = [[v, labels[i%2], stamp(noon(start+i//(n//4)))] for i, v in enumerate(ids)]
    rows = [[unit, arm, rng.randint(-2500, 15000)] for unit, arm, _ in ledger]
    rng.shuffle(ledger)
    table(folder/"schedule.csv", [key, "offer", "assigned_at"], ledger)
    current = "amended" if second else "release"
    register = []
    for version in ("backup", current, "prior"):
        feed = [r.copy() for r in rows]
        coverage = noon(start+3+days)
        extracted = coverage + timedelta(days=lag)
        states = dict(owner="signed", finance="approved")
        if second:
            states["risk"] = "clear"
        if version == "prior":
            feed[2] = feed[4].copy()
            states["owner"] = "pending"
        elif version == "backup":
            for row in feed:
                row[2] += 13
        else:
            issue = ({"risk": "no_risk", "finance": "no_finance", "swap": "swap_ids"}.get(case)
                     if trial == "original" else trial)
            if issue == "swap_ids":
                feed[0][0], feed[1][0] = feed[1][0], feed[0][0]
            elif issue == "duplicate":
                feed[0] = feed[2].copy()
            elif issue == "outsider":
                feed.append(["OTHER", labels[0], 12000])
            elif issue and issue.startswith("no_"):
                states[issue[3:]] = "pending"
            elif issue == "early_coverage":
                coverage -= timedelta(seconds=1)
            elif issue == "early_extract":
                extracted -= timedelta(seconds=1)
            elif issue == "changed_totals":
                feed[0][2] += 191
        rng.shuffle(feed)
        table(folder/f"{version}.csv", [key, "arm", metric], feed)
        register.append([version, stamp(extracted), stamp(coverage), *states.values()])
    table(folder/"register.csv", ["version", "extracted", "through", *states], register)
    return manifest(folder)


def inventory():
    with TemporaryDirectory() as tmp:
        return {seat: [issue(Path(tmp)/seat/stage, stage, case, first) for stage, case in zip(STAGES, pair)]
                for seat, (_, first, *pair) in SEATS.items()}


if __name__ == "__main__":
    print(json.dumps(inventory(), indent=2))
