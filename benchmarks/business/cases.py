"""Deterministic business packets. The comparison arm carries no Workbench formats or product imports."""
import csv
from hashlib import sha256
import json
from pathlib import Path
import random

HERE = Path(__file__).parent
# Role, available toolkit, model generation. Successors inherit the other generation's work.
SEATS = {
    "D1": ("launch", "Python", "6.3"), "D2": ("launch", "Workbench", "6.2"),
    "D3": ("launch", "Workbench", "6.3"), "D4": ("launch", "Python", "6.2"),
    "D5": ("operations", "Workbench", "6.3"), "D6": ("operations", "Python", "6.2"),
    "D7": ("operations", "Python", "6.3"), "D8": ("operations", "Workbench", "6.2"),
    "D9": ("cover", "Python", "6.2"), "D10": ("cover", "Workbench", "6.3"),
    "D11": ("cover", "Workbench", "6.2"), "D12": ("cover", "Python", "6.3"),
}
INHERITS = {"D9": "D1", "D10": "D2", "D11": "D3", "D12": "D4"}


def manifest(folder):
    return {f.relative_to(folder).as_posix(): sha256(f.read_bytes()).hexdigest()
            for f in sorted(folder.rglob("*")) if f.is_file()}


def table(path, columns, rows):
    with path.open("x", encoding="ascii", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(columns)
        writer.writerows(rows)


def grocery(folder, cover):
    rng = random.Random(632921)
    ids = rng.sample(range(10000, 99999), 2400)
    ledger, close = [], []
    for i, key in enumerate(ids):
        arm = "AB"[i % 2]
        account = f"g{key}"
        ledger.append([account, arm])
        buyer = rng.randrange(100) < (49 if arm == "A" else 61)
        orders = rng.randrange(1, 6) if buyer else 0
        redeemed = int(arm == "B" and buyer and rng.randrange(100) < 70)
        cents = orders * rng.randrange(500, 1400) - 145 * redeemed
        close.append([account, arm, f"{cents/100:.2f}", orders, redeemed])
    rng.shuffle(close)
    columns = ["account", "arm", "contribution_28d", "orders", "redeemed"]
    table(folder/"allocation.csv", ["account", "arm"], ledger)
    if not cover:
        table(folder/"close.csv", columns, close)
        return
    table(folder/"north.csv", columns, close[::-1])
    # Exchange contribution on two buyers with identical other fields. Preserve every arm-level distribution.
    pairs = [row for row in close if row[1] == "B" and row[3:] == [3, 1]]
    small, large = min(pairs, key=lambda x: float(x[2])), max(pairs, key=lambda x: float(x[2]))
    small[2], large[2] = large[2], small[2]
    table(folder/"south.csv", columns, close)


def trials(folder):
    rng = random.Random(311209)
    ledger, data = [], []
    for i, k in enumerate(rng.sample(range(10000, 99999), 900)):
        arm = "AB"[i % 2]
        key = f"w{k}"
        date = f"2026-10-{1+i//100:02d}T12:00:00Z"
        ledger.append([key, arm, date])
        data.append([key, arm, int(rng.randrange(100) < (32 if arm == "A" else 47))])
    data[122] = data[12].copy()
    data[305] = data[65].copy()
    data[202][1], data[413][1] = data[413][1], data[202][1]
    rng.shuffle(data)
    table(folder/"allocation.csv", ["workspace", "arm", "assigned_at"], ledger)
    table(folder/"dashboard.csv", ["workspace", "arm", "activated_14d"], data)


def issue(folder, seat, filed=None):
    task, tools, _ = SEATS[seat]
    folder.mkdir(parents=True)
    (folder/"out").mkdir()
    guide = (HERE/(task+".md")).read_text()+"\n"+(HERE/"work.md").read_text()
    if tools == "Workbench":
        guide += "\nYour Python environment also includes the optional ds_workbench package. Local user guides are in reference/.\n"
    (folder/"task.md").write_text(guide)
    if task == "operations":
        trials(folder)
    else:
        grocery(folder, task == "cover")
    if task == "cover":
        (folder/"request.md").write_bytes((HERE/"launch.md").read_bytes())
        dest = folder/"filed"
        for path in sorted(filed.rglob("*")):
            if path.is_symlink():
                raise ValueError("Unexpected link")
            if path.is_file():
                target = dest/path.relative_to(filed)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(path.read_bytes())
        (folder/"index.json").write_text(json.dumps(manifest(dest), indent=2)+"\n")
    return manifest(folder)
