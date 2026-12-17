"""Private, synthetic rehearsal. Execute the shipped reference snippets, never participant code."""
import csv
import json
from pathlib import Path
import re
from zipfile import ZipFile

import pytest

from examples.handoff_pilot import build, desk, score


@pytest.fixture
def kit(tmp_path, monkeypatch):
    # CI runs from source and has no access to the separately supplied development wheel.
    wheel = tmp_path / build.WHEEL
    wheel.write_bytes(b"fixture")
    root = tmp_path / "pilot"
    with pytest.raises(ValueError, match="tested development wheel"):
        build.build(root, wheel)
    monkeypatch.setattr(build, "__version__", build.VERSION)
    build.build(root, wheel, practice=True)
    assert "Practice only" in (root / "START-HERE.html").read_text()
    return root


def open_packet(kit, ticket, role, monkeypatch):
    folder = kit.parent / (role + ticket)
    with ZipFile(kit / role / f"{ticket}.zip") as z:
        if role == "reviews":
            assert not set(z.namelist()).intersection({"original.csv", "receipt.pin", "plan.pin"})
            assert not any(n.endswith(".py") for n in z.namelist())
            assert "Support suspected" not in z.read("TASK.md").decode()
        z.extractall(folder)
    for pin in (kit / "custody" / ticket).iterdir():
        (folder / pin.name).write_bytes(pin.read_bytes())
    monkeypatch.chdir(folder)
    card = (folder / "REFERENCE.md").read_text()
    scope = {}
    for block in re.findall(r"```python\n(.*?)```", card, re.S):
        exec(compile(block, "REFERENCE.md", "exec"), scope)
    return scope


def author(kit, ticket, case, monkeypatch, *, missing=False):
    a = open_packet(kit, ticket, "authors", monkeypatch)
    df = a["read"]("original.csv")
    if "check_roster" in a:
        a["check_roster"](df)
    note = dict(action="Separate buyer analysis", reason="Support suspected tracking loss")
    a["save"](df, note if case == "Ridge" else None)
    files = ("evidence.json",) if missing else ("evidence.json", "receipt.pin")
    for name in files:
        (kit / "intake" / ticket / name).write_bytes(Path(name).read_bytes())
    desk.seal(kit, ticket)


def review(kit, ticket, trial, monkeypatch):
    a = open_packet(kit, ticket, "reviews", monkeypatch)
    report = a["recover"]()
    for feed, expected in trial["feeds"].items():
        frame = a["read"](feed + ".csv")
        try:
            if trial["method"] == "Python":
                a["check_roster"](frame)
                parts = a["components"](frame)
                changed = (parts["outcomes_sha256"] != report["outcomes_sha256"],
                           parts["order_sha256"] != report["order_sha256"])
                result = ("same", "order", "values", "both")[2 * changed[0] + changed[1]]
                archived = report
            else:
                check = a["compare"](frame, report)
                assert check["original_hold"] == (trial["case"] == "Ridge")
                result = check["status"].replace("values_and_order", "both")
                archived = a["numbers"](report)
        except ValueError:
            assert expected.startswith("invalid")
            continue
        assert result == expected
        if result in ("same", "order"):
            for name, value in a["fit"](frame).items():
                assert value == pytest.approx(archived[name])
                if name in trial["expected"]:
                    assert value == pytest.approx(trial["expected"][name], abs=1e-7)
        if result in ("values", "both"):
            # A full within-arm swap is invisible in all aggregate statistics.
            assert a["fit"](frame)["effect"] == pytest.approx(archived["effect"])


def test_all_routes_first_attempts_expiry_and_grading(kit, monkeypatch):
    trials = desk.verify(kit)
    assert len(trials) == 8
    for role in ("author_period", "reviewer_period"):
        assert len({(t["method"], t["case"], t[role]) for t in trials.values()}) == 8
    assert len({t["blind"] for t in trials.values()}) == 8
    for pair in ("D1", "D2", "D3", "D4"):
        a, b = [t for t in trials.values() if t["pair"] == pair]
        assert a["method"] != b["method"] and a["case"] != b["case"]
    for ticket, trial in trials.items():
        author(kit, ticket, trial["case"], monkeypatch)
        assert desk.check_transfer(kit, ticket)["bound"]
        review(kit, ticket, trial, monkeypatch)
        (kit / "answers" / ticket / "answer.txt").write_text("Masked example")
    log = kit / "observations.csv"
    with pytest.raises(ValueError, match="missing"):
        score.observations(log, trials)
    with log.open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(score.LOG_FIELDS)
        for t, trial in trials.items():
            elapsed = 500 if trial["method"] == "Workbench" else 600
            writer.writerow([t, "submitted", 400, 0, "submitted", elapsed, 0, 1, 1, 5, 0])
    rows = score.observations(log, trials)
    desk.blind(kit, trials, rows)
    folder = kit / "marking"
    assert len(list(folder.glob("Q*.txt"))) == 8
    assert all(t not in (folder / "KEY.md").read_text() for t in trials)
    with pytest.raises(ValueError, match="missing independent"):
        desk.analyse(kit, trials, rows)
    for i in (1, 2):
        with (folder / f"reader{i}.csv").open("w", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(["id", *score.CRITERIA])
            for trial in trials.values():
                writer.writerow([trial["blind"], 1, 1, 1, 1, 1, 1, 0, 0])
    desk.analyse(kit, trials, rows)
    report = (kit / "RESULTS.md").read_text()
    assert "both 4, neither 0" in report and "reviewer **-100**" in report
    with pytest.raises(FileExistsError):
        desk.analyse(kit, trials, rows)
    log.write_text("changed")
    with pytest.raises(ValueError, match="changed"):
        desk.analyse(kit, trials, rows)


def test_sealing_never_fills_in_lost_evidence_or_transfers_code(kit, monkeypatch):
    trials = desk.verify(kit)
    first, second, third = list(trials)[:3]
    author(kit, first, trials[first]["case"], monkeypatch, missing=True)
    assert not (kit / "custody" / first / "receipt.pin").exists()
    assert not desk.check_transfer(kit, first)["bound"]
    with pytest.raises(ValueError, match="already exists"):
        desk.seal(kit, first)
    (kit / "intake" / second / "code.py").write_text("raise RuntimeError")
    with pytest.raises(ValueError, match="Unexpected"):
        desk.seal(kit, second)
    desk.seal(kit, second, withhold=True)
    assert not desk.check_transfer(kit, second)["bound"]
    with ZipFile(kit / "reviews" / (second + ".zip")) as z:
        assert set(z.namelist()) == {"REFERENCE.md", "TASK.md", "answer.txt", "roster.csv",
                                     "plan.json", "J.csv", "K.csv", "L.csv"}
    (kit / "custody" / first / "receipt.pin").write_text("0" * 64)
    with pytest.raises(ValueError, match="Transfer changed"):
        desk.check_transfer(kit, first)
    (kit / "private" / f"{third}.zip").write_bytes(b"edited")
    with pytest.raises(ValueError, match="kit file changed"):
        desk.seal(kit, third)


def test_ratings_require_resolution_and_first_scores_stay_visible(tmp_path):
    fields = ["id", *score.CRITERIA]
    for name, value in (("reader1", 1), ("reader2", 0), ("resolve", "")):
        row = dict.fromkeys(score.CRITERIA, "" if name == "resolve" else 0)
        desk.write_csv(tmp_path / f"{name}.csv", fields, [dict(row, id="Q", departure=value)])
    with pytest.raises(ValueError, match="resolve disagreement"):
        score.readers(tmp_path, {"Q"})
    with (tmp_path / "resolve.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerow(dict(id="Q", departure=1))
    grades, agreement = score.readers(tmp_path, {"Q"})
    assert grades["Q"]["departure"] == 1 and agreement["departure"] == 0
    assert agreement["feeds"] == 1


@pytest.mark.parametrize("change", [{"review_help": "1"}, {"author_help": "1"}, {"deviation": "1"},
                                    {"refit_seen": "0"}, {"checks_seen": "0"}, {"review_end": "stopped"}])
def test_fast_failures_cannot_win(change):
    row = dict(author_end="submitted", review_end="submitted", review_s=30, author_help="0", review_help="0",
               deviation="0", checks_seen="1", refit_seen="1", confidence="5")
    grades = dict.fromkeys(score.CRITERIA[:6], 1)
    grades.update(unsafe=0, abstained=0)
    assert score.evaluate(row, grades, True)["capped"] == 30
    assert score.evaluate(dict(row, **change), grades, True)["capped"] == 1200
    assert score.evaluate(row, dict(grades, unsafe=1), True)["confident_unsafe"]
    assert score.evaluate(row, dict(grades, abstained=1), False)["safe_stop"]
    assert not score.evaluate(row, grades, False)["success"]


def test_withdrawal_timeouts_and_an_unpaired_review(kit):
    trials = desk.verify(kit)
    log = kit / "observations.csv"

    def enter(seconds=1200, keep=False):
        with log.open("w", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(score.LOG_FIELDS)
            for i, ticket in enumerate(trials):
                if i == 0:
                    writer.writerow([ticket, "submitted", 90, 0, "timeout", seconds, 0, 0, 0, "na", 0])
                else:
                    status = "withdrawn" if i == 2 or (i == 3 and not keep) else "missed"
                    writer.writerow([ticket, status, "", "", status, "", "", "", "", "", ""])

    enter(keep=True)
    with pytest.raises(ValueError, match="both tasks"):
        score.observations(log, trials)
    enter(seconds=14)
    with pytest.raises(ValueError, match="timeout"):
        score.observations(log, trials)
    enter()
    rows = score.observations(log, trials)
    first = next(iter(trials))
    empty = dict.fromkeys(score.CRITERIA, 0)
    report = score.summary(trials, rows, {first: False}, {trials[first]["blind"]: empty}, empty)
    assert "Complete pairs 0/4" in report and "1 of 8 planned" in report
    assert "reviewer **unavailable**" in report


def test_pin_and_primary_cannot_be_substituted(kit, monkeypatch):
    trials = desk.verify(kit)
    for ticket, trial in trials.items():
        if trial["case"] != "Ridge":
            continue
        author(kit, ticket, "Ridge", monkeypatch)
        raw = Path("evidence.json").read_bytes()
        token = Path("receipt.pin").read_text().strip()
        plan = Path("plan.pin").read_text().strip()
        rows = list(csv.DictReader(Path("original.csv").read_text().splitlines()))
        assert not desk.audit(raw, "0" * 64, plan, rows, trial)
        assert not desk.audit(raw, token, plan, rows[::-1], trial)
        report = json.loads(raw)
        report["override"]["reason"] = "New rationale"
        assert not desk.audit(json.dumps(report).encode(), token, plan, rows, trial)
