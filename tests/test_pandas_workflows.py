"""An existing DataFrame chain must not change its semantics or require a new plan."""
from decimal import Decimal
import json

import pandas as pd
import pytest

import ds_workbench as ds
from tests.test_assignment_diagnostics import mixed, COUNTS
from tests.test_release_guards import roster

KEY = dict(unit="id", treatment="arm", assigned_treatment="allocation")


def ledger():
    return roster()[["id", "arm"]].rename(columns={"arm": "allocation"}).set_index("id").assign(
        owner="team", assigned_at=pd.Timestamp("2026-03-08 01:00", tz="America/New_York")).iloc[::-1]


def test_guard_retains_unsorted_index_columns_nullable_extension_arrays_and_input():
    df = roster().iloc[::-1].astype({"arm": "category", "conversion": "Int64"})
    df.index = pd.Index([11, 12] * 100, name="load")
    df.attrs["note"] = "untouched"
    log = ledger()
    original, independent = df.copy(), log.copy()
    assert ds.require_roster(df, log, **KEY) is df
    actual = df.pipe(ds.require_roster, log, **KEY)
    pd.testing.assert_frame_equal(actual, original)
    pd.testing.assert_frame_equal(df, original)
    pd.testing.assert_frame_equal(log, independent)
    assert actual.attrs == original.attrs
    assert df.pipe(ds.audit_roster, log, **KEY).matches
    assert df.set_index("id").pipe(ds.audit_roster, log.reset_index(), **KEY).matches


def test_overlaps_count_distinct_assignments_and_unassigned_extras_separately():
    df = mixed().iloc[::-1].set_index("id")
    audit = df.pipe(ds.audit_roster, ledger(), **KEY)
    assert not audit.matches and audit["diagnostics"] == dict(source="delivery", **COUNTS)
    assert audit["distinct"] == 197 and audit["affected"] == 7
    assert audit.by_arm.sum().to_dict() == dict(assigned=200, rows=199, missing=4, repeated=2,
                                              wrong_arm=2, affected=7)
    assert audit.by_arm.loc["A", "affected"] == 4
    assert "private-account" not in str(audit) + audit._repr_html_() + json.dumps(audit.to_dict(), indent=2)
    with pytest.raises(ds.AssignmentError) as error:
        df.pipe(ds.require_roster, ledger(), **KEY).groupby("arm").size()
    assert error.value.diagnostics == audit["diagnostics"]


def test_exact_labels_names_and_escaped_output():
    df = pd.DataFrame(dict(id=["NA", "007"], arm=["<img>", "b"]))
    log = df.set_index("id")
    audit = ds.audit_roster(df, log, unit="id", treatment="arm")
    assert "&lt;img&gt;" in audit._repr_html_() and "<img>" not in audit._repr_html_()
    assert not ds.audit_roster(df.assign(arm=[True, False]), log.assign(arm=[1, 0]),
                               unit="id", treatment="arm").matches
    assert not ds.audit_roster(df.iloc[:0], log, unit="id", treatment="arm").matches


@pytest.mark.parametrize("bad", [
    lambda x: x.set_index("id", drop=False), lambda x: x.drop(columns="arm"),
    lambda x: x.assign(id=pd.NA), lambda x: x.assign(id=[1, "1"] * 100),
    lambda x: pd.concat([x, x[["arm"]]], axis=1), lambda x: x.assign(arm=True, id=False),
])
def test_unmeasurable_cases_never_pass_or_advertise_zero_defects(bad):
    for method in (ds.audit_roster, ds.require_roster):
        with pytest.raises(ds.AssignmentError):
            method(bad(roster()), ledger(), **KEY)


@pytest.mark.parametrize("bad", [lambda x: x.iloc[::2], lambda x: pd.concat([x, x.iloc[:1]])])
def test_log_must_be_independent_unique_and_two_arm(bad):
    with pytest.raises(ds.AssignmentError):
        ds.require_roster(roster(), bad(ledger()), **KEY)


def test_native_times_index_and_extra_fields_keep_elapsed_time_across_dst():
    now = pd.Timestamp("2026-03-09T01:00:00-04:00")
    log = ledger()
    options = dict(**KEY, window_days=1, lag_days=0, as_of=now, complete_through=now.to_pydatetime())
    early = mixed().set_index("id").pipe(ds.check_delivery, log, **options)
    assert early["open"] == 200 and early["diagnostics"] == dict(source="delivery", **COUNTS)
    later = now + pd.Timedelta(hours=1)
    options.update(as_of=later, complete_through=later)
    assert roster().pipe(ds.check_delivery, log, **options)["covered"] == 200
    narrow = log.drop(columns="owner").rename(columns={"allocation": "arm"}).reset_index()
    assert ds.start(narrow).check_delivery(roster(), window_days=1, lag_days=0,
                                           as_of=later, complete_through=later)["covered"] == 200
    for invalid in [pd.NaT, now.tz_localize(None), now + pd.Timedelta(nanoseconds=1)]:
        with pytest.raises(ValueError):
            ds.check_delivery(roster(), log.assign(assigned_at=invalid), **options)
        with pytest.raises(ValueError):
            ds.check_delivery(roster(), log, **dict(options, as_of=invalid))


def test_snapshot_tracks_individual_values_and_order_separately_after_expiry(tmp_path):
    record = tmp_path / "post.json"
    df = roster().set_index("id")
    for _ in range(2):
        df.pipe(ds.save_snapshot, ledger(), record=record, outcome="conversion", **KEY)
    assert not any(unit in json.loads(record.read_text()).values() for unit in df.index)
    original = record.read_bytes()
    for changed in [False, True]:
        candidate = roster().astype({"conversion": "Int64"}).assign(cost=100)
        if changed:
            candidate.loc[[0, 6], "conversion"] = [1, 0]
            assert candidate.groupby("arm").conversion.sum().tolist() == df.groupby("arm").conversion.sum().tolist()
        for moved in [False, True]:
            current = candidate.iloc[::-1] if moved else candidate
            check = current.pipe(ds.verify_snapshot, ledger(), record=record)
            assert check.matches is not changed and check["outcomes_changed"] is changed
            assert check["order_changed"] is moved and "No analysis" in check._repr_html_()
            if changed or moved:
                with pytest.raises(FileExistsError):
                    current.pipe(ds.save_snapshot, ledger(), record=record, outcome="conversion", **KEY)
    assert record.read_bytes() == original and list(tmp_path.iterdir()) == [record]


def test_preserve_high_precision_before_float_conversion(tmp_path):
    dest = tmp_path / "one.json"
    frame = roster().assign(margin=Decimal("23.000000000000000000000000001"))
    ds.save_snapshot(frame, ledger(), outcome="margin", record=dest, **KEY)
    assert ds.verify_snapshot(frame.assign(margin="23.0000000000000000000000000010"),
                              ledger(), record=dest).matches
    assert not ds.verify_snapshot(frame.assign(margin=23.0), ledger(), record=dest).matches


def test_missing_replaced_and_corrupt_evidence_cannot_be_used(tmp_path):
    path = tmp_path / "s.json"
    df, log = roster(), ledger()
    with pytest.raises(FileNotFoundError):
        df.pipe(ds.verify_snapshot, log, record=path)
    assert not path.exists()
    for invalid in [mixed(), df.assign(conversion=pd.NA), df.assign(conversion=float("inf"))]:
        with pytest.raises(ValueError):
            ds.save_snapshot(invalid, log, outcome="conversion", record=path, **KEY)
        assert not path.exists()
    ds.save_snapshot(df, log, outcome="conversion", record=path, **KEY)
    opposite = {"A": "B", "B": "A"}
    with pytest.raises(ds.AssignmentError, match="differs"):
        ds.verify_snapshot(df.assign(arm=df.arm.map(opposite)), log.assign(allocation=log.allocation.map(opposite)),
                           record=path)
    with pytest.raises(ds.AssignmentError):
        ds.verify_snapshot(mixed(), log, record=path)
    link = tmp_path / "link.json"
    link.symlink_to(path)
    with pytest.raises(ValueError):
        ds.verify_snapshot(df, log, record=link)
    original = path.read_text()
    for bad in [original.replace('"assigned":200', '"assigned":201'), '{"assigned":200,' + original[1:], "{}"]:
        path.write_text(bad)
        with pytest.raises(ValueError):
            ds.verify_snapshot(df, log, record=path)


def test_stable_counts_assigned_series_and_stop_at_audit(tmp_path):
    log = ledger().allocation
    audit = roster().pipe(ds.audit_roster, log, unit="id", treatment="arm")
    assert audit["diagnostics"] == dict(source="delivery", **dict.fromkeys(COUNTS, 0))
    assert audit.raise_for_mismatch() is None
    broken = mixed().pipe(ds.audit_roster, log, unit="id", treatment="arm")
    with pytest.raises(ds.AssignmentError) as error:
        broken.raise_for_mismatch()
    assert error.value.diagnostics == broken["diagnostics"]
    with pytest.raises(ds.AssignmentError):
        ds.require_roster(roster(), log.reset_index(drop=True), **KEY)
    record = tmp_path / "series.json"
    ds.save_snapshot(roster(), log, unit="id", treatment="arm", outcome="conversion", record=record)
    assert ds.verify_snapshot(roster(), ledger(), record=record).status == "same"
    assert ds.verify_snapshot(roster().iloc[::-1], log, record=record).status == "reordered"
    assert ds.verify_snapshot(roster().assign(conversion=1), log, record=record).status == "changed"


def test_report_expected_failures_without_claiming_change_or_swallowing_program_errors(tmp_path, monkeypatch):
    record = tmp_path / "s.json"

    def verify(frame):
        return ds.verify_snapshot(frame, ledger(), record=record, errors="report")

    def rejected(frame, reason):
        result = verify(frame)
        assert not result.matches and result.status == "unverified" and result["reason"] == reason
        assert result["order_changed"] is result["outcomes_changed"] is None
        assert "Unverified" in str(result) and "Unverified" in result._repr_html_()

    rejected(roster(), "missing_record")
    assert not record.exists()
    ds.save_snapshot(roster(), ledger(), record=record, outcome="conversion", **KEY)
    assert verify(roster()).matches
    rejected(mixed(), "invalid_roster")
    rejected(roster().assign(conversion=pd.NA), "invalid_values")
    with pytest.raises(TypeError):
        verify("wrong.csv")
    with pytest.raises(ValueError):
        ds.verify_snapshot(roster(), ledger(), record=record, errors="ignore")
    record.write_text("{}")
    rejected(roster(), "invalid_record")

    def unexpected(path):
        raise RuntimeError("unexpected")

    monkeypatch.setattr("ds_workbench.frames._read_record", unexpected)
    with pytest.raises(RuntimeError, match="unexpected"):
        verify(roster())


def test_timing_and_roster_slices_keep_unknown_distinct_from_zero():
    args = dict(**KEY, window_days=1, lag_days=0, as_of="2026-03-10T12:00Z", complete_through="2026-03-10T12:00Z")
    for frame in [mixed(), roster(), roster().drop(columns="arm")]:
        result = frame.pipe(ds.check_delivery, ledger(), **args)
        assert result.timing.sum(axis=1).to_dict() == {"A": 100, "B": 100}
        if "arm" not in frame:
            assert result.roster is None
        else:
            assert result.roster.affected.sum() == (7 if frame.index.has_duplicates else 0)


def test_deadlines_are_native_timestamps_without_changing_json_keys():
    options = dict(**KEY, window_days=1, lag_days=2,
                   as_of="2026-03-10T12:00Z", complete_through="2026-03-10T12:00Z")
    for frame, expected in [(mixed(), 1), (roster(), 0), (roster().drop(columns="arm"), None)]:
        delivery = ds.check_delivery(frame, ledger(), **options)
        assert delivery.unexpected_units == expected
        assert delivery.required_through == pd.Timestamp("2026-03-09T06:00Z")
        assert delivery.earliest_review_at == pd.Timestamp("2026-03-11T06:00Z")
        assert json.loads(json.dumps(delivery))["earliest_review_at"] == "2026-03-11T06:00:00Z"


def test_rejected_readings_never_pass_a_dict_truth_test(tmp_path):
    record = tmp_path / "s.json"
    absent = ds.verify_snapshot(roster(), ledger(), record=record, errors="report")
    assert absent.roster_matches is None
    ds.save_snapshot(roster(), ledger(), record=record, outcome="conversion", **KEY)
    edited = ds.verify_snapshot(roster().assign(conversion=1), ledger(), record=record)
    assert edited.roster_matches and not edited.matches
    assert "assigned IDs and arms match" in str(edited)
    for result in (ds.audit_roster(mixed(), ledger(), **KEY), absent, edited):
        with pytest.raises(ValueError, match="matches"):
            bool(result)
        assert json.loads(json.dumps(result.to_dict(), indent=2)) == dict(result)
