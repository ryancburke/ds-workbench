"""Post hoc script portability check. Generate independent plans, never update a live plan."""
import argparse
from datetime import datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from . import cases, score
from benchmarks.maturity.cases import manifest, save


def reissue(folder, code, historical):
    """Use a new assignment calendar that preserves every original window end."""
    from ds_workbench import register_follow_up
    from benchmarks.maturity import support

    name, _ = cases.prior.SEATS[cases.SEATS[code]]
    source = historical / name
    roster = support.read(source / "1/roster.csv")
    old = score.load(source / "1/plan.json")
    binary = name == "conversion"
    window = 28 if binary else 7
    shift = timedelta(days=old["window_days"] - window)
    roster["assigned_at"] = [(datetime.fromisoformat(t) + shift).isoformat() for t in roster.assigned_at]
    plan = register_follow_up(roster, unit="account", treatment="arm", outcome="metric", treated_value="B",
                              expected_units=len(roster), expected_treated_share=.5,
                              experiment_id=name + "-transfer", assignment_snapshot="locked",
                              window_days=window, lag_days=old["lag_days"],
                              outcome_type="binary" if binary else "continuous")
    # Rebuild the first four deliveries as one chronological packet. Run the
    # outgoing program on this first to create a fresh, plan-specific review.
    start = folder / "0"
    start.mkdir(parents=True)
    schedule = []
    for visit in ("1", "2"):
        for item in score.load(source / visit / "schedule.json"):
            schedule.append(item)
            file = item["file"]
            (start / file).write_bytes((source / visit / file).read_bytes())
    save(start / "schedule.json", schedule)
    (start / "carry.py").write_text(cases.author(code)["run.py.txt"])
    (start / "support.py").write_bytes((cases.prior.HERE / "support.py").read_bytes())
    for i in range(4):
        dest = folder / str(i)
        if i:
            cases.packet(dest, historical, code, i)
            # Only data and code travel. Never reuse the first experiment's
            # result, state, task assumptions or narrative on a different plan.
            for f in ("previous.json", "historical.json", "review.json", "outgoing.md",
                      "REFERENCE.md", "TASK.md"):
                (dest / f).unlink(missing_ok=True)
        roster.to_csv(dest / "roster.csv", index=False, lineterminator="\n")
        save(dest / "plan.json", plan)


def prepare(destination):
    destination.mkdir()
    with TemporaryDirectory() as temp:
        for name in ("revenue", "conversion"):
            cases.prior.prepare(Path(temp), name)
        for code in cases.SEATS:
            reissue(destination / code, code, Path(temp))


def summary(root):
    """Keep these post hoc results separate from the prespecified study."""
    inputs = root / "transfer-inputs"
    outputs = root / "transfer-runs"
    result = dict(inputs=manifest(inputs), outputs=manifest(outputs), seats={})
    for code in cases.SEATS:
        expected = cases.key(code)
        history = []
        investigations = []
        for i, target in enumerate(expected, 1):
            folder = outputs / code / str(i)
            history.append(score.match(score.load(folder / "results.json"), target["results"]))
            if (folder / "error.txt").exists():
                investigations.append((folder / "error.txt").read_text().strip())
            elif score.match(score.load(folder / "audit.json"), target["audit"]):
                investigations.append("exact")
            else:
                investigations.append("incorrect")
        result["seats"][code] = {"history": history, "investigation": investigations}
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    prepare(parser.parse_args().destination)
