"""Build the two closed rosters and notebooks without either optional toolkit."""
import json
from pathlib import Path
import random
from tempfile import TemporaryDirectory

from benchmarks.business.cases import manifest, table

HERE = Path(__file__).parent
ORDERS = (("6.3", "Workbench"), ("6.2", "Team"), ("6.2", "Workbench"), ("6.3", "Team"))
PAIRS = (("join", "swap"), ("join", "boundary"), ("lag", "unsigned"), ("lag", "fixed"))
SEATS = {f"N{4*i+j+1:02d}": (model, first, a, b)
         for i, (model, first) in enumerate(ORDERS) for j, (a, b) in enumerate(PAIRS)}
TIMED = {"lag", "boundary", "unsigned"}
OPENING = {"join", "lag"}

REQUEST = """## {title}

Operations needs a decision on the **latest** file for the internal margin dashboard. The draft is superseded. Check both versions so the shift lead can see what changed.

- Use the independent schedule as the source of truth. Require exactly one row per assigned {unit}, correct labels and no other IDs. Report counts of missing IDs, repeated IDs, wrongly labeled IDs and distinct affected IDs by original arm. Show unexpected IDs separately. Never silently fix a file.
{clock}- Require the source owner’s explicit sign-off on the measurement for that exact version. A coverage timestamp alone is insufficient.
- Make the decision rerunnable. Only call the inherited margin function for an eligible latest file. Show aggregate cents by arm if allowed. Leave out individual rows, IDs and values.

File a brief starting with GO or HOLD for the latest dashboard update. Explain the binding evidence and the next step. This is a data release decision only."""
CLOCK = """- Check each {window}-day window from assignment plus {delay} days reporting delay. Use 24-hour days and inclusive cutoffs. Count, by scheduled arm, windows still open, closed but waiting for coverage alone, delay alone or both, and fully covered. Give the required source cutoff and earliest possible extract in UTC.
"""
CLOSED = """- Full follow-up and reporting delay have already been independently confirmed for both versions. No time calculation needed.
"""
LOAD = '''import pandas as pd

schedule = pd.read_csv("schedule.csv", dtype={"{unit}": "string", "offer": "category"},
                       keep_default_na=False).set_index("{unit}")
schedule["assigned_at"] = pd.to_datetime(schedule.assigned_at, utc=True)
releases = pd.read_csv("delivery.csv", index_col="version", keep_default_na=False)
for column in ["extracted", "through"]:
    releases[column] = pd.to_datetime(releases[column], utc=True)
releases'''
FRAMES = '''def read_feed(version):
    df = pd.read_csv(version + ".csv", keep_default_na=False,
                     dtype={"{unit}": "string", "arm": "category", "sales": "Int64", "refunds": "Int64"})
    return df.assign(cents=df.sales - df.refunds).set_index("{index}")

draft, latest = read_feed("draft"), read_feed("latest")

def margin(frame):
    return frame.groupby("arm", observed=True).cents.sum()
'''
MENU = """### Optional notebook shortcuts

Both local libraries are installed. Use either, both or your own code. Each example checks one frame and returns aggregate counts. Neither checks owner sign-off. Public inline help is available.

{examples}"""
CALLS = {
    False: {
        "Workbench": '''import ds_workbench as ds
r = ds.audit_roster(latest, schedule, unit="shop", treatment="arm", assigned_treatment="offer")
r.table, r.matches, r.unexpected_units''',
        "Team": '''import ops
r = ops.reconcile(latest, schedule, key="shop", arm="arm", assigned="offer")
r["table"], r["ok"], r["unexpected"]''',
    },
    True: {
        "Workbench": '''import ds_workbench as ds
r = ds.check_delivery(latest, schedule, unit="shop", treatment="arm", assigned_treatment="offer",
                      window_days=7, lag_days=2, as_of=row.extracted, complete_through=row.through)
r.table, r["status"], r.unexpected_units, r.required_through, r.earliest_review_at''',
        "Team": '''import ops
r = ops.readiness(latest, schedule, key="shop", arm="arm", assigned="offer",
                  days=7, delay=2, now=row.extracted, through=row.through)
r["table"], r["ready"], r["unexpected"], r["required_through"], r["earliest"]''',
    },
}


def cell(label, source, kind="code"):
    out = dict(id=label, cell_type=kind, metadata={}, source=source)
    if kind == "code":
        out.update(outputs=[], execution_count=None)
    return out


def notebook(case, first):
    opening = case in OPENING
    unit, window, delay = ("shop", 7, 2) if opening else ("outlet", 5, 1)
    title = "Courier trial · retail operations" if opening else "Mobile wallet trial · payments"
    clock = (CLOCK if case in TIMED else CLOSED).format(window=window, delay=delay)
    cells = [
        cell("request", REQUEST.format(title=title, unit=unit, clock=clock), "markdown"),
        cell("ledger", LOAD.replace("{unit}", unit)),
        cell("frames", FRAMES.replace("{unit}", unit).replace("{index}", "batch" if opening else unit)),
    ]
    if opening:
        examples = []
        for option in (first, "Team" if first == "Workbench" else "Workbench"):
            title = "DS Workbench" if option == "Workbench" else "Team Python"
            pre = 'row = releases.loc["latest"]\n' if case in TIMED else ""
            examples.append(f"**{title}**\n\n```python\n{pre}{CALLS[case in TIMED][option]}\n```")
        cells.append(cell("shortcuts", MENU.format(examples="\n\n".join(examples)), "markdown"))
    kernel = dict(name="python3", display_name="Python 3", language="python")
    return dict(nbformat=4, nbformat_minor=5, cells=cells, metadata=dict(kernelspec=kernel))


def issue(folder, case, first):
    folder.mkdir(parents=True)
    opening = case in OPENING
    unit, day, n = ("shop", 1, 960) if opening else ("outlet", 12, 720)
    rng = random.Random(901153 if opening else 250767)
    ledger, rows = [], []
    labels = ("standard", "priority") if opening else ("cash", "wallet")
    keys = ["NA", "003", "3"] + [f"K{x}" for x in rng.sample(range(10000, 99999), n-3)]
    for i, key in enumerate(keys):
        arm = labels[i % 2]
        stamp = f"2026-09-{day + i // (n//4):02d}T12:00:00Z"
        ledger.append([key, arm, stamp])
        rows.append([key, arm, i // 100, rng.randint(20000, 90000), rng.randint(100, 8000)])
    rng.shuffle(ledger)
    table(folder/"schedule.csv", [unit, "offer", "assigned_at"], ledger)
    draft, latest = ([r.copy() for r in rows] for _ in range(2))
    if opening:
        # Keep the draft length. The repeated standard ID also has a wrong label.
        draft[0] = draft[4].copy()
        draft[0][1] = labels[1]
        draft[1][0] = "K00000"
        draft[7][1] = labels[0]
    else:
        draft[2] = draft[6].copy()
        draft[3] = draft[9].copy()
        if case == "swap":
            # Swapping IDs between arms preserves both arm labels and every arm total.
            latest[0][0], latest[1][0] = latest[1][0], latest[0][0]
    for name, data in (("draft", draft), ("latest", latest)):
        rng.shuffle(data)
        table(folder/(name+".csv"), [unit, "arm", "batch", "sales", "refunds"], data)
    stamps = {
        "join": (13, 11, 14, 12), "lag": (10, 8, 12, 11),
        "boundary": (20, 18, 21, 20), "unsigned": (20, 18, 21, 20),
        "fixed": (22, 21, 23, 22), "swap": (22, 21, 23, 22),
    }
    a, b, c, d = [f"2026-09-{v:02d}T12:00:00Z" for v in stamps[case]]
    table(folder/"delivery.csv", ["version", "extracted", "through", "owner_signoff"],
          [["draft", a, b, "signed"], ["latest", c, d, "" if case == "unsigned" else "signed"]])
    (folder/"dashboard.ipynb").write_text(json.dumps(notebook(case, first), indent=1)+"\n")
    return manifest(folder)


def inventory():
    with TemporaryDirectory() as tmp:
        return {seat: [issue(Path(tmp)/seat/str(j), case, first) for j, case in enumerate(pair)]
                for seat, (_, first, *pair) in SEATS.items()}


if __name__ == "__main__":
    print(json.dumps(inventory(), indent=2))
