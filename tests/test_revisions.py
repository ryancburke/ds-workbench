"""Read-only revision evidence across multiple horizons, missing files and unit conventions."""
from copy import deepcopy
from decimal import localcontext
import json

import pandas as pd
import pytest

from ds_workbench import (AssignmentError, investigate_revision, protocol_digest, register_follow_up,
                          review_update, verify_investigation)
from ds_workbench import follow_up
from ds_workbench.follow_up_cli import main
from tests.test_release_guards import PARAMS, roster


def day(n):
    return f"2026-03-{n:02d}T12:00:00Z"


def history(days=7, kind="binary", **opts):
    base = roster()
    base.id = [f"private-{k}" for k in base.id]
    base.conversion = base.conversion.astype("string")
    if kind == "continuous":
        base.conversion = [f"{i}.67" for i in range(len(base))]
    log = base[["id", "arm"]].assign(assigned_at="2026-01-01T00:00:00Z")
    config = dict(PARAMS, experiment_id="growth", assignment_snapshot="locked", outcome_type=kind,
                  metric_unit="events" if kind == "binary" else "USD",
                  decimal_places=0 if kind == "binary" else 2, window_days=days)
    plan = register_follow_up(log, **(config | opts))
    return base, dict(assignments=log, plan=plan, plan_sha256=protocol_digest(plan))


def advance(args, df, n, previous=None):
    return review_update(df, **args, as_of=day(n), complete_through=day(n), previous=previous,
                         head_sha256=previous["checkpoint_sha256"] if previous else args["plan_sha256"])


def inspect(args, frame, cp, **options):
    return investigate_revision(frame, **args, checkpoint=cp, checkpoint_sha256=cp["checkpoint_sha256"], **options)


@pytest.mark.parametrize("days", [1, 7, 14, 28])
@pytest.mark.parametrize("kind", ["binary", "continuous"])
def test_same_units_at_different_windows_without_reanalysis(kind, days, monkeypatch):
    base, args = history(days, kind)
    first = advance(args, base, 1)
    monkeypatch.setattr(follow_up, "review_registered_experiment", lambda *a, **k: pytest.fail("Second look"))
    same = base.iloc[::-1].copy()
    if kind == "continuous":
        same["conversion"] += "0"
    second = advance(args, same, 2, first)
    assert second["matches_review"] and second["order_changed"]
    zero = inspect(args, same, second)
    assert zero["vs_review"]["extent"] == "unchanged"
    assert not any(zero["vs_previous"]["by_arm"]["treated"].values())
    revised = same.copy()
    revised.loc[[0, 6], "conversion"] = ["1", "0"] if kind == "binary" else ["-0.58", "7.92"]
    third = advance(args, revised, 3, second)
    saved = deepcopy(third)
    assert third["status"] == "revision" and third["totals_match"]
    assert advance(args, revised, 3, third) == third
    missing = inspect(args, revised, third)
    assert missing["vs_review"]["by_arm"] is None and missing["vs_review"]["extent"] == "unknown"
    assert "Extent unknown" in str(missing)
    verified = inspect(args, revised, third, review_export=base)
    assert verified["vs_review"]["candidate"] == "match"
    assert verified["vs_previous"]["candidate"] == "absent"
    assert verified["vs_review"]["by_arm"] == verified["vs_previous"]["by_arm"]
    amount = 1 if kind == "binary" else 125
    assert verified["vs_review"]["by_arm"]["control"] == dict(
        increased=1, decreased=1, gain_minor=amount, loss_minor=amount, net_minor=0)
    assert f"up by {'1.25' if kind == 'continuous' else '1'} " in str(verified)
    assert "private-" not in json.dumps(verified) + str(verified) + verified._repr_html_()
    assert not {"estimate", "p_value", "review"} & verified.keys()
    assert third == saved
    restored = advance(args, base, 4, third)
    evidence = inspect(args, base, restored, previous_export=revised)
    assert evidence["matches_review"] and evidence.attention and evidence["status"] == "revision"
    assert "independent clearance" in evidence._repr_html_()
    assert evidence["vs_review"]["extent"] == "unchanged"
    assert evidence["vs_previous"]["extent"] == "measured"
    assert evidence["vs_previous"]["by_arm"] == verified["vs_review"]["by_arm"]
    assert evidence["vs_previous"]["as_of"] == day(3) and evidence["vs_review"]["as_of"] == day(1)


def test_wrong_recovery_distinct_from_missing_prior_and_measurable_pair():
    base, args = history(28, "continuous")
    a = advance(args, base, 1)
    one = base.copy()
    one.loc[[1, 3], "conversion"] = ["3.67", "1.67"]
    b = advance(args, one, 2, a)
    two = one.copy()
    two.loc[0, "conversion"] = "0.66"
    c = advance(args, two, 3, b)
    evidence = inspect(args, two, c, review_export=one, previous_export=one.iloc[::-1])
    assert evidence["totals_match"] is False
    assert evidence["vs_review"]["candidate"] == "mismatch" and evidence["vs_review"]["by_arm"] is None
    assert evidence["vs_previous"]["candidate"] == "match"
    assert evidence["vs_previous"]["by_arm"]["control"]["net_minor"] == -1
    assert "Rejected proposed export" in str(evidence)
    assert "net -0.01 USD" in evidence._repr_html_()
    # A rejected recovery alone cannot supply either reference.
    bad = inspect(args, two, c, review_export=one)
    assert all(bad[k]["by_arm"] is None for k in ("vs_review", "vs_previous"))
    two.loc[0, "conversion"] = ""
    d = advance(args, two, 4, c)
    unknown = inspect(args, two, d, review_export=base)
    assert unknown["totals_match"] is None
    assert unknown["vs_review"]["extent"] == "incomplete" and unknown["vs_review"]["by_arm"] is None
    assert "missing outcomes" in str(unknown)


@pytest.mark.parametrize("unit,places", [(None, 2), ("USD", None), (" ", 0), ("USD", -1), ("USD", 19),
                                          ("USD", True), ("events", 1), ("bad\nlabel", 0)])
def test_bad_unit_contract(unit, places):
    with pytest.raises(ValueError):
        history(metric_unit=unit, decimal_places=places)


def test_high_precision_no_rounding_and_plan_commitment():
    base, args = history(7, "continuous", metric_unit="<seconds>", decimal_places=18)
    base.loc[0, "conversion"] = "0.00000000000000000001"
    with pytest.raises(ValueError, match="precision"):
        advance(args, base, 1)
    base.loc[0, "conversion"] = "0.000000000000000001"
    first = advance(args, base, 1)
    revised = base.copy()
    revised.loc[0, "conversion"] = "12.000000000000000002"
    with localcontext() as ctx:
        ctx.prec = 3
        cp = advance(args, revised, 2, first)
        evidence = inspect(args, revised, cp, review_export=base)
    assert evidence["vs_review"]["by_arm"]["control"]["gain_minor"] == 12000000000000000001
    assert "&lt;seconds&gt;" in evidence._repr_html_() and "<seconds>" not in evidence._repr_html_()
    args["plan"]["measurement"]["decimal_places"] = 0
    with pytest.raises(ValueError, match="pinned"):
        inspect(args, revised, cp)


def test_only_post_review_authenticated_delivery_and_no_raw_ids():
    base, args = history()
    early = advance(args, base, 1)
    with pytest.raises(ValueError, match="after the first"):
        inspect(args, base, early)
    second = advance(args, base, 2, early)
    with pytest.raises(ValueError, match="row order"):
        inspect(args, base.iloc[::-1], second)
    with pytest.raises(ValueError, match="retained"):
        inspect(args, base, dict(second, status="revision"))
    with pytest.raises(AssignmentError) as err:
        inspect(args, base, second, previous_export=pd.concat([base, base.iloc[:1]]))
    assert err.value.diagnostics["source"] == "previous_export" and "private-" not in str(err.value)
    args["assignments"].loc[0, "assigned_at"] = day(1)
    with pytest.raises(AssignmentError, match="times"):
        inspect(args, base, second)
    base, legacy = history(metric_unit=None, decimal_places=None)
    cp = advance(legacy, base, 2, advance(legacy, base, 1))
    with pytest.raises(ValueError, match="No registered measurement"):
        inspect(legacy, base, cp)


def test_after_expiry_require_all_three_pins_and_preserve_original_verdict():
    base, args = history(expected_treated_share=.1)
    first = advance(args, base, 1)
    cp = advance(args, base, 2, first)
    evidence = inspect(args, base, cp)
    assert evidence["review_verdict"] == "not_identified" and evidence.attention
    pins = {k: evidence[k] for k in ("plan_sha256", "checkpoint_sha256", "investigation_sha256")}
    saved = json.loads(json.dumps(evidence))
    assert verify_investigation(saved, **pins) == evidence
    for key in pins:
        with pytest.raises(ValueError, match="pins"):
            verify_investigation(saved, **(pins | {key: "0"*64}))
    saved["vs_previous"]["by_arm"]["treated"]["increased"] += 1
    with pytest.raises(ValueError, match="pins"):
        verify_investigation(saved, **pins)


def test_cli_pinned_investigation_and_verification_after_expiry(tmp_path, monkeypatch, capsys):
    base, args = history(28, "continuous")
    monkeypatch.chdir(tmp_path)
    args["assignments"].to_csv("log.csv", index=False)
    base.to_csv("review.csv", index=False)
    revised = base.copy()
    revised.loc[[1, 3], "conversion"] = ["3.67", "1.67"]
    revised.to_csv("now.csv", index=False)
    assert main(["register", "log.csv", "--experiment-id", "growth", "--assignment-snapshot", "locked",
                 "--window-days", "28", "--metric-unit", "USD", "--decimal-places", "2",
                 "--unit", "id", "--treatment", "arm", "--outcome", "conversion", "--outcome-type", "continuous",
                 "--expected-units", "200", "--expected-treated-share", "0.5",
                 "--treated-value", "B", "--json", "plan.json"]) == 0
    pin = capsys.readouterr().out.strip()
    assert pin == args["plan_sha256"]
    shared = ["--plan", "plan.json", "--plan-sha256", pin, "--assignments", "log.csv"]
    assert main(["update", "review.csv", *shared, "--as-of", day(1), "--complete-through", day(1),
                 "--head-sha256", pin, "--json", "start.json"]) == 0
    before = capsys.readouterr().out.strip()
    assert main(["update", "now.csv", *shared, "--as-of", day(2), "--complete-through", day(2),
                 "--head-sha256", before, "--previous", "start.json", "--json", "next.json"]) == 1
    head = capsys.readouterr().out.strip()
    cmd = ["investigate", "now.csv", *shared, "--checkpoint", "next.json", "--checkpoint-sha256", head,
           "--review-export", "review.csv", "--html", "report.html", "--json", "audit.json"]
    assert main(cmd) == 1
    digest = capsys.readouterr().out.strip()
    saved = (tmp_path / "audit.json").read_bytes()
    assert digest == json.loads(saved)["investigation_sha256"]
    assert "down by 2.00" in (tmp_path / "report.html").read_text()
    assert main(cmd) == 2 and (tmp_path / "audit.json").read_bytes() == saved
    other = tmp_path / "expired"
    other.mkdir()
    (other / "audit.json").write_bytes(saved)
    monkeypatch.chdir(other)
    check = ["verify-investigation", "audit.json", "--plan-sha256", pin, "--checkpoint-sha256", head,
             "--investigation-sha256", digest]
    assert main(check) == 0 and "Revision on hold" in capsys.readouterr().out
    assert main(check[:-1] + ["f"*64]) == 2
    assert "private-" not in capsys.readouterr().out
