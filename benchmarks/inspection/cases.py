"""Synthetic analytical tasks. Only the original archive generation needs both tools."""
from pathlib import Path
import random
from tempfile import TemporaryDirectory

from benchmarks.business.cases import table


def _rows():
    rng = random.Random(901748)
    log, exports = [], []
    for i, key in enumerate(rng.sample(range(10000, 99999), 1200)):
        site, arm = f"C{key}", ("standard", "express")[i % 2]
        log.append([site, arm, f"2026-03-0{1+i//200}T17:00:00Z", rng.choice(["NW", "SW", "SE"])])
        exports.append([site, arm, i // 100, rng.randint(480, 6100)])
    rng.shuffle(log)
    return log, exports


def drops(root, task):
    log, rows = _rows()
    table(root/"schedule.csv", ["site", "allocation", "assigned_at", "region"], log)
    failed = [r.copy() for r in rows[5:]]
    failed[6][1] = "standard"
    failed.extend([rows[10].copy(), rows[10].copy(), rows[13].copy(),
                   ["C00000", "express", 1, 550], ["C00000", "standard", 1, 550]])
    failed[-4][1] = "express"
    late = [r.copy() for r in rows]
    late[22][1], late[23][1] = late[23][1], late[22][1]
    feeds = (("first", failed), ("correction", late), ("final", rows)) if task == "join" else (
        ("first", rows), ("correction", failed), ("final", rows))
    for label, frame in feeds:
        feed = frame.copy()
        random.Random(42+len(label)).shuffle(feed)
        table(root/(label+".csv"), ["site", "arm", "batch", "cents"], feed)


def archive(root):
    """Create independent records for the same prespecified analysis, then expire the input."""
    import ds_workbench as ds
    from benchmarks.first_use import team_analysis as team
    log, _ = _rows()
    ids = [[site, arm] for site, arm, _, _ in log]
    schedule = root/"ledger.csv"
    table(schedule, ["site", "arm"], ids)
    rng = random.Random(2190)
    wb, py = root/"trusted"/"wb", root/"trusted"/"python"
    trial = ds.plan(schedule, records=wb, experiment_id="express", assignment_snapshot="r1",
                    expected_units=len(ids), expected_treated_share=.5, unit="site", treatment="arm",
                    outcome="gross", treated_value="express", outcome_type="continuous",
                    outcome_window="14 days", minimum_effect=1.90)
    team.plan(schedule, records=py, unit="site", arm="arm", treated="express", metric="gross",
              expected_n=len(ids), share=.5, window_days=14, minimum=1.90)
    with TemporaryDirectory() as tmp:
        close = Path(tmp)/"source.csv"
        values = [[site, arm, f"{rng.gauss(31 + 3.2*(arm == 'express'), 8 if arm == 'express' else 6):.2f}"]
                  for site, arm in ids]
        table(close, ["site", "arm", "gross"], values)
        trial.review(close, snapshot="D14").export(root/"workbench.json")
        team.review(schedule, close, records=py, output=root/"python.json")
