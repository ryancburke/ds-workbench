"""Follow-up can repeat delivery checks, never the statistical decision."""
import json

import pandas as pd
import pytest

from ds_workbench import (AssignmentError, protocol_digest, receipt_digest, register_follow_up,
                          review_update, verify_update)
from ds_workbench import follow_up
from ds_workbench.follow_up_cli import main
from tests.test_release_guards import PARAMS, roster


def day(n):
    return f"2026-01-{n:02}T00:00:00Z"


@pytest.fixture
def stream():
    frame = roster()
    frame["id"] = [f"private-{i}" for i in frame.id]
    frame["conversion"] = frame.conversion.astype("string")
    log = frame[["id", "arm"]].assign(assigned_at=[day(1)] * 100 + [day(3)] * 100)
    plan = register_follow_up(log, window_days=7, lag_days=2, experiment_id="growth",
                              assignment_snapshot="locked", **PARAMS)
    return frame, dict(assignments=log, plan=plan, plan_sha256=protocol_digest(plan))


def update(stream, now, through, prior=None, **options):
    frame, shared = stream
    head = prior["checkpoint_sha256"] if prior else shared["plan_sha256"]
    inputs = dict(shared, head_sha256=head, as_of=day(now), complete_through=day(through), previous=prior)
    return review_update(frame, **(inputs | options))


def test_staggered_arrivals_lag_missing_zero_and_revisions(stream, monkeypatch):
    frame, shared = stream
    called = []
    original = follow_up.review_registered_experiment

    def counted(*args, **kwargs):
        called.append(kwargs["snapshot"])
        return original(*args, **kwargs)

    monkeypatch.setattr(follow_up, "review_registered_experiment", counted)
    early = update(stream, 9, 9)
    assert early["counts"] == dict(open=100, lagging=100, missing=0, ready=0)
    assert early["last_window_end"] == day(10) and early["earliest_review_at"] == day(12)
    assert early["order_changed"] is early["prior_mature_changed"] is None
    assert "private-" not in json.dumps(early) + early._repr_html_()
    assert "No effect estimated" in str(early) and "No effect estimated" in early._repr_html_()
    middle = update(stream, 10, 9, early)
    assert middle["counts"] == dict(open=0, lagging=100, missing=0, ready=100)
    assert middle["newly_mature"] == 100
    # Change only a provisional entry. The lag has elapsed but the source is late.
    frame.loc[101, "conversion"] = ""
    late = update(stream, 12, 9, middle)
    assert late["counts"] == middle["counts"] and late["prior_mature_changed"] is False
    assert late["newly_mature"] == 0
    overdue = update(stream, 13, 10, late)
    assert overdue["by_arm"]["treated"] == dict(open=0, lagging=0, missing=1, ready=99)
    assert overdue["counts"]["ready"] == 199 and overdue["mature"] == 200
    assert not called
    for checkpoint in (early, middle, late, overdue):
        assert checkpoint["status"] == "pending" and checkpoint["first_review"] is None
        assert not {"review", "effect", "p_value", "estimate", "handoff"} & checkpoint.keys()

    frame.loc[101, "conversion"] = "0"
    done = update(stream, 14, 12, overdue)
    assert called == [day(14)] and done["status"] == "reviewed" and done["prior_mature_changed"]
    assert done["review"]["verdict"] == "valid" and receipt_digest(done["review"])
    assert "95%" in done._repr_html_()
    old = json.loads(json.dumps(done))
    pin = old["checkpoint_sha256"]
    verify_update(old, plan_sha256=shared["plan_sha256"], head_sha256=pin)
    assert update(stream, 14, 12, old) == old
    # Continue with just the checkpoint. Reordering does not trigger a new review.
    reverse = frame.iloc[::-1].copy()
    reverse["conversion"] += ".00"
    same = update((reverse, shared), 15, 13, old)
    assert same["status"] == "unchanged" and same["order_changed"] and not same["prior_mature_changed"]
    assert same["matches_review"] and same["previous_sha256"] == pin
    frame.loc[[0, 6], "conversion"] = ["1", "0"]  # within-control swap, same means
    revised = update(stream, 16, 14, same)
    assert revised["status"] == "revision" and revised["prior_mature_changed"]
    assert not revised["matches_review"] and "Revision on hold" in revised._repr_html_()
    frame.loc[[0, 6], "conversion"] = ["0", "1"]
    restored = update(stream, 17, 15, revised)
    assert restored["status"] == "revision" and restored["matches_review"]
    for checkpoint in (same, revised, restored):
        assert "review" not in checkpoint and checkpoint["first_review"] == done["first_review"]
    assert done == old and called == [day(14)]


def test_maturity_boundaries_use_elapsed_time_and_offsets(stream):
    log = stream[1]["assignments"]
    log.loc[0, "assigned_at"] = "2026-01-01T05:30:00+05:30"
    log.sort_index(ascending=False, inplace=True)
    before = update(stream, 12, 10, complete_through="2026-01-09T23:59:59.999999Z")
    assert before["counts"]["lagging"] == 100
    assert update(stream, 12, 10, before, as_of="2026-01-12T01:00:01+01:00")["status"] == "reviewed"
    log.loc[0, "assigned_at"] = day(2)
    with pytest.raises(AssignmentError) as fault:
        update(stream, 12, 10)
    assert fault.value.diagnostics == {"source": "assignment_log"}


@pytest.mark.parametrize("change", ["plan", "previous", "wrong_head", "missing", "foreign", "bad_log"])
def test_verify_before_computing_anything(stream, change, monkeypatch):
    frame, args = stream
    prior = update(stream, 11, 9)
    monkeypatch.setattr(follow_up, "_value", lambda *a: pytest.fail("Untrusted history"))
    opts = {}
    if change == "plan":
        args["plan"]["lag_days"] = 0
    elif change == "previous":
        prior["counts"]["ready"] += 1
    elif change == "wrong_head":
        opts["head_sha256"] = args["plan_sha256"]
    elif change == "missing":
        opts["head_sha256"] = prior["checkpoint_sha256"]
        prior = None
    elif change == "foreign":
        args["plan"]["protocol"]["experiment_id"] = "other"
        args["plan_sha256"] = protocol_digest(args["plan"])
    else:
        args["assignments"].loc[1, "arm"] = "A"
    with pytest.raises(ValueError):
        update(stream, 12, 10, prior, **opts)


@pytest.mark.parametrize("stamp", ["2026-01-01", "2026-01-01T00:00:00", "2026-01-01T01:01:00+00:71",
                                  "2026-01-03T00:00:00.0000001Z", "2026-02-29T00:00:00Z", None, True])
def test_bad_clocks(stream, stamp):
    with pytest.raises(ValueError):
        update(stream, 12, 10, as_of=stamp)


@pytest.mark.parametrize("window,lag", [(True, 1), (0, 0), (1, -1), (1, .2), (10**20, 1)])
def test_bad_window_or_lag(stream, window, lag):
    with pytest.raises(ValueError):
        register_follow_up(stream[1]["assignments"], window_days=window, lag_days=lag, **PARAMS,
                           experiment_id="bad", assignment_snapshot="locked")


def test_reject_stale_conflicting_and_bad_deliveries(stream):
    frame, args = stream
    previous = update(stream, 9, 8)
    for now, through in [(1, 1), (8, 8), (9, 9), (10, 7), (10, 11)]:
        with pytest.raises(ValueError):
            update(stream, now, through, previous)
    with pytest.raises(ValueError, match="closed roster"):
        update(stream, 1, 1)
    frame.loc[0, "conversion"] = "1"
    with pytest.raises(ValueError, match="same time"):
        update(stream, 9, 8, previous)
    frame.loc[0, "conversion"] = "1.01"
    with pytest.raises(ValueError, match="Binary"):
        update(stream, 10, 9, previous)
    frame.loc[0, "arm"] = "B"
    with pytest.raises(AssignmentError) as caught:
        update((pd.concat([frame.iloc[:-1], frame.iloc[:1]]), args), 12, 10, previous)
    assert caught.value.diagnostics == dict(source="replacement", missing_units=1, wrong_arm=1,
                                             duplicate_units=1, duplicate_rows=1, conflicting_arms=0,
                                             unexpected_units=0)


def test_sampling_hold_and_sub_float_revision_stay_held(stream):
    frame, args = stream
    frame["conversion"] = [str(i) for i in range(len(frame))]
    plan = register_follow_up(args["assignments"], window_days=7, lag_days=2, experiment_id="<trial>",
                              assignment_snapshot="locked",
                              **dict(PARAMS, outcome_type="continuous", expected_treated_share=.1))
    args.update(plan=plan, plan_sha256=protocol_digest(plan))
    first = update(stream, 12, 10)
    assert first["first_review"]["verdict"] == "not_identified" and "estimate" not in first["review"]
    assert "<trial>" not in first._repr_html_()
    same = update(stream, 13, 11, first)
    assert same["status"] == "unchanged" and "not_identified" in same["summary"]
    frame.loc[1, "conversion"] = "1.00000000000000000000001"
    assert update(stream, 14, 12, same)["status"] == "revision"
    frame.loc[1, "conversion"] = ""
    assert update(stream, 14, 12, same)["status"] == "revision"


def test_cli_registration_update_restart_and_exact_replay(stream, tmp_path, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)
    frame, args = stream
    args["assignments"].to_csv("log.csv", index=False)
    frame.to_csv("data.csv", index=False)
    assert main(["register", "log.csv", "--experiment-id", "growth", "--assignment-snapshot", "locked",
                 "--window-days", "7", "--lag-days", "2", "--unit", "id", "--treatment", "arm",
                 "--outcome", "conversion", "--outcome-type", "binary", "--expected-units", "200",
                 "--expected-treated-share", "0.5", "--treated-value", "B", "--json", "plan.json"]) == 0
    pin = capsys.readouterr().out.strip()
    assert pin == args["plan_sha256"]
    base = ["data.csv", "--assignments", "log.csv", "--plan", "plan.json", "--plan-sha256", pin]
    assert main(["update", *base, "--head-sha256", pin, "--as-of", day(9), "--complete-through", day(9),
                 "--json", "first.json", "--html", "first.html"]) == 1
    head = capsys.readouterr().out.strip()
    assert "Waiting for data" in (tmp_path / "first.html").read_text()
    shared = base + ["--previous", "first.json", "--head-sha256", head]
    command = ["update", *shared, "--as-of", day(12), "--complete-through", day(10), "--json", "final.json"]
    assert main(command) == 0
    final = capsys.readouterr().out.strip()
    saved = (tmp_path / "final.json").read_bytes()
    assert main(command) == 2 and (tmp_path / "final.json").read_bytes() == saved
    check = ["check", *shared, "--checkpoint", "final.json", "--checkpoint-sha256", final]
    assert main(check) == 0
    assert main(check[:-1] + ["f" * 64]) == 2
    frame.iloc[::-1].to_csv("data.csv", index=False)
    assert main(check) == 3
    frame.iloc[1:].to_csv("data.csv", index=False)
    capsys.readouterr()
    assert main(command[:-1] + ["bad.json"]) == 2
    invalid = json.loads(capsys.readouterr().out)
    assert invalid["diagnostics"]["missing_units"] == 1
    assert "private-" not in str(invalid) and not (tmp_path / "bad.json").exists()


def test_walkthrough_is_an_offline_history_with_one_review(tmp_path):
    from examples.follow_up import run

    folder = tmp_path / "demo"
    run(folder)
    page = (folder / "timeline.html").read_text(encoding="utf-8")
    assert page.count('aria-controls="delivery') == 7
    assert "Latest decision on hold" in page and "https://" not in page
    assert "<!--PANELS-->" not in page and "<!--CHOICES-->" not in page
    previous = protocol_digest(json.loads((folder / "plan.json").read_text()))
    for i in range(1, 8):
        item = json.loads((folder / f"{i}.json").read_text())
        assert ("review" in item) == (i == 4)
        assert item["previous_sha256"] == previous
        previous = item["checkpoint_sha256"]
    assert item["status"] == "revision" and item["matches_review"]
    with pytest.raises(FileExistsError):
        run(folder)
