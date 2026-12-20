"""Recreate independent, synthetic desks without either implementation installed."""
from pathlib import Path
import random
from tempfile import TemporaryDirectory
import json

from benchmarks.business.cases import manifest, table
from benchmarks.notebook_choice.prepare import commitment

HERE = Path(__file__).parent
CHOICES = {"wb": "DS Workbench (`import ds_workbench as ds`)",
           "py": "the team’s Python helpers (`import team_pandas as team`)"}
ROLES = ("join", "refresh", "retention")
SEATS = {f"P{3*i+j+1:02d}": (task, model, order)
         for i, (model, order) in enumerate((("6.3", "wb"), ("6.2", "py"), ("6.2", "wb"), ("6.3", "py")))
         for j, task in enumerate(ROLES)}
START = '''# %%
import pandas as pd

log = pd.read_csv("schedule.csv", dtype={"store": "string"}).set_index("store")
log["assigned_at"] = pd.to_datetime(log["assigned_at"], utc=True)
log["offer"] = log["offer"].astype("category")

def load_daily(name):
    df = pd.read_csv(name + ".csv", dtype={"store": "string", "arm": "category",
                                            "sales": "Int64", "refunds": "Int64"})
    return df.assign(net_cents=df.sales - df.refunds).set_index("batch")
'''
CELLS = {
    "join": '''
# %%
morning = load_daily("morning")
reissue = load_daily("reissue")

def kpis(frame):
    return frame.groupby("arm", observed=True).net_cents.agg(["size", "sum", "mean"])
''',
    "refresh": '''
# %%
first = load_daily("first").reset_index().set_index("store")
latest = load_daily("latest").reset_index().set_index("store")
updates = [
    (first, pd.Timestamp("2026-09-11 12:00Z"), pd.Timestamp("2026-09-07 12:00Z")),
    (latest, pd.Timestamp("2026-09-13 12:00Z"), pd.Timestamp("2026-09-12 12:00Z")),
]
''',
    "retention": '''
# %%
current = load_daily("current")
north = load_daily("north")
south = load_daily("south")
''',
}


def cases(root, task, north_matches):
    rng = random.Random(871231 + ROLES.index(task))
    rows, log = [], []
    for i, key in enumerate(rng.sample(range(10000, 99999), 1200)):
        store, arm = f"M{key}", ("holdout", "voucher")[i % 2]
        day = (1, 2, 3, 4, 5, 6)[i // 200]
        log.append([store, arm, f"2026-09-{day:02d}T12:00:00Z", rng.choice(("east", "west"))])
        rows.append([store, arm, i // 100, rng.randint(20000, 100000), rng.randint(100, 9000)])
    rng.shuffle(log)
    table(root/"schedule.csv", ["store", "offer", "assigned_at", "district"], log)

    def send(name, data):
        shuffled = data.copy()
        rng.shuffle(shuffled)
        table(root/(name+".csv"), ["store", "arm", "batch", "sales", "refunds"], shuffled)

    if task == "retention":
        send("current", rows)
        revised = [r.copy() for r in rows]
        for a, b in ((34, 660), (119, 715)):
            revised[a][3:], revised[b][3:] = revised[b][3:], revised[a][3:]
        send("north", rows if north_matches else revised)
        send("south", revised if north_matches else rows)
    else:
        broken = [r.copy() for r in rows[4:]]
        broken[5][1] = "holdout"
        broken.extend([rows[4].copy(), rows[4].copy(), rows[13].copy(),
                       ["M00000", "voucher", 12, 49100, 1800]])
        broken[-3][1] = "voucher"
        send("morning" if task == "join" else "first", broken)
        send("reissue" if task == "join" else "latest", rows)


def prepare(root, seat):
    task, _, order = SEATS[seat]
    root.mkdir(parents=True)
    (root/"out").mkdir()
    (root/"vault").mkdir()
    options = " and ".join(CHOICES[k] for k in (order, "py" if order == "wb" else "wb"))
    (root/"TASK.md").write_text((HERE/(task+".md")).read_text()+"\n"+
                                (HERE/"desk.md").read_text().format(options=options))
    (root/"starter.py").write_text(START+CELLS[task])
    cases(root, task, seat in {"P03", "P06"})
    return manifest(root)


def inventory():
    with TemporaryDirectory() as tmp:
        return {seat: prepare(Path(tmp)/seat, seat) for seat in SEATS}


if __name__ == "__main__":
    print(json.dumps(inventory(), sort_keys=True, indent=2))
