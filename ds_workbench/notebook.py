"""Short notebook workflow for a fixed-horizon review and a single independent handoff.

The analyst chooses a separate protected records directory for each experiment.
No assignment rows, outcomes or executable code are written to the handoff.
"""
from __future__ import annotations

import json
import math
from numbers import Real
import os
import re
from pathlib import Path
from tempfile import NamedTemporaryFile

import pandas as pd

from . import inspection
from ._review_io import _load, _read_json, _replay_differences
from .core.causal_stats import _welch
from ._frame_columns import discrepancies, project, timestamp
from .core.protocol import (AssignmentError, _mapping,
                            canonical, check_protocol, compare_handoff_receipt,
                            compare_registered_exports, is_digest, protocol_digest, receipt_digest, register_experiment,
                            verify_handoff_receipt)
from .experiment import review_registered_experiment
from .follow_up import _days, _instant, _schedule, _split, _through, _utc
from .notebook_view import Card, ReviewView, delivery_table
from .pandas_checks import checks


def _frame(value, design, **options):
    if isinstance(value, pd.DataFrame):
        return value
    if isinstance(value, (str, os.PathLike)):
        return _load(Path(value), design, raw=True, **options)
    raise TypeError("Supply a pandas DataFrame or a local CSV path.")


def _records(path):
    if not isinstance(path, (str, os.PathLike)) or not str(path).strip():
        raise ValueError("Choose a separate protected records directory for this experiment.")
    root = Path(path).absolute()
    if root.is_symlink():
        raise ValueError("Use the original records directory directly.")
    return root.resolve()


def _available(path, content):
    """Allow notebook reruns with identical bytes. Never adopt a link or replace a file."""
    if not path.is_symlink() and not path.exists():
        return True
    if path.is_symlink() or not path.is_file() or path.read_bytes() != content:
        raise FileExistsError(f"Different or unsafe file at {path.name}. Keep the original and reconcile first.")
    return False


def _publish(path, content):
    """Publish a complete file exclusively. A concurrent identical writer is harmless."""
    if not _available(path, content):
        return
    with NamedTemporaryFile(dir=path.parent, delete=False) as temp:
        staging = Path(temp.name)
        try:
            temp.write(content)
            temp.flush()
            os.fsync(temp.fileno())
            try:
                os.link(staging, path)
            except FileExistsError:
                if _available(path, content):
                    raise
        finally:
            staging.unlink(missing_ok=True)


def _design(root):
    path = root / "plan.json"
    if path.is_symlink() or not path.is_file():
        raise ValueError("Missing protected plan.json. Get the original records location from the custodian.")
    data = _read_json(path)
    if set(data) != {"protocol", "protocol_sha256"}:
        raise ValueError("Restore the protected plan and its original verification code.")
    check_protocol(data["protocol"], data["protocol_sha256"])
    return data["protocol"], data["protocol_sha256"]


def _receipt(root):
    path = root / "receipt.sha256"
    if path.is_symlink() or not path.is_file():
        raise ValueError("Missing independent receipt. Ask the custodian for the original records location.")
    pin = path.read_text(encoding="utf-8").strip()
    if not is_digest(pin):
        raise ValueError("Invalid receipt record. Recover it independently of the shared report.")
    return pin


def _outside(path, root):
    dest = Path(path).absolute()
    if dest.suffix.lower() != ".json":
        raise ValueError("Give the handoff a .json filename, for example review.json.")
    if dest.is_symlink() or dest.resolve().is_relative_to(root):
        raise ValueError("Keep the shared JSON outside the protected records directory.")
    return dest


def plan(assignments, *, records, experiment_id, assignment_snapshot, outcome_window, unit, treatment,
         treated_value, outcome, outcome_type, expected_treated_share, expected_units, minimum_effect=None):
    """Record the agreed design before opening outcomes. Supply a two-column ledger or CSV.

    Use a new protected records directory per experiment, outside the transfer.
    Rerunning the same registration is safe. Local files cannot prove registration
    time or custody. Keep the approved plan in independently controlled storage.
    Return a Plan. See ds.start(assignments) for a template. At the final close,
    result = trial.review("close.csv", snapshot="final") returns a review.
    Inspect result.explain() and result.report. Call result.export("review.json") to issue a handoff.
    """
    design = dict(unit=unit, treatment=treatment, outcome=outcome, outcome_type=outcome_type,
                  treated_value=treated_value, expected_treated_share=expected_treated_share,
                  expected_units=expected_units, minimum_effect=minimum_effect, experiment_id=experiment_id,
                  assignment_snapshot=assignment_snapshot, outcome_window=outcome_window)
    log = _frame(assignments, design, log=True)
    protocol = register_experiment(log, **design)
    pin = protocol_digest(protocol)
    root = _records(records)
    try:
        root.mkdir(mode=0o700, parents=True)
    except FileExistsError:
        if _design(root)[1] != pin:
            raise ValueError("A different plan is already recorded here. Check the original design and ledger.")
    else:
        _publish(root / "plan.json", canonical(dict(protocol=protocol, protocol_sha256=pin)).encode("ascii"))
    return Plan(root, log.copy(deep=True), protocol, pin)


class Plan(Card):
    def __init__(self, root, log, protocol, pin):
        self._root, self._log, self._pin = root, log, pin
        super().__init__("Plan recorded", protocol["experiment_id"],
                         f"{protocol['expected_units']:,} assignments · {protocol['outcome_window']} · "
                         f"{protocol['outcome']} per {protocol['unit']}",
                         "Keep these records under separate control. When follow-up is complete, review one snapshot.",
                         'result = trial.review(data, snapshot="close-v1")')

    def review(self, data, *, snapshot, override=None):
        """Review one prespecified outcome after confirming full follow-up."""
        protocol, pin = _design(self._root)
        if pin != self._pin:
            raise ValueError("The saved plan has changed. Recover the original protected record.")
        return _review(data, self._log, self._root, protocol, pin, snapshot, override)


def review(data, *, assignments, records, snapshot, override=None):
    """Resume a saved plan in a fresh kernel. Data and assignments may be CSV paths or DataFrames."""
    root = _records(records)
    protocol, pin = _design(root)
    return _review(data, _frame(assignments, protocol, log=True), root, protocol, pin, snapshot, override)


def _review(data, log, root, protocol, pin, snapshot, override):
    result = review_registered_experiment(_frame(data, protocol), assignments=log, protocol=protocol,
                                          protocol_sha256=pin, snapshot=snapshot, override=override)
    return Review(result, root)


class _Reviewed(ReviewView):
    def after_cost(self, fixed_cost):
        """Subtract a known incremental cost per assigned treated unit, in outcome units.

        Use only for a continuous monetary outcome before costs. The constant
        must apply to every assigned treated unit, including non-buyers. Never
        supply a variable, estimated or already deducted fee. This display does
        not alter the plan, shift its threshold or enter the exported review.
        """
        r = self.report
        if (r.get("verdict") != "valid" or r.get("decision_use") != "review_only" or r.get("override")
                or "arm_summaries" not in r or r["protocol"]["outcome_type"] != "continuous"):
            raise ValueError("A cost adjustment requires an eligible continuous review without a hold.")
        if isinstance(fixed_cost, bool) or not isinstance(fixed_cost, Real):
            raise ValueError("Provide a finite nonnegative fixed cost in outcome units.")
        try:
            cost = float(fixed_cost)
        except OverflowError:
            raise ValueError("Fixed cost is too large.") from None
        if not math.isfinite(cost) or cost < 0:
            raise ValueError("Provide a finite nonnegative fixed cost in outcome units.")
        est = self.recalculate()["estimate"] if self._verified else r["estimate"]
        net = {field: est[field] - cost for field in ("effect", "ci_low", "ci_high")}
        if not all(map(math.isfinite, net.values())):
            raise ValueError("Net values exceed the supported numeric range.")
        arms = {name: dict(n=a["count"], mean=a["mean"], sample_sd=math.sqrt(a["sample_variance"]))
                for name, a in r["arm_summaries"].items()}
        return CostSummary(estimate=est, net=net, fixed_cost=cost, gross_arms=arms, unit=r["protocol"]["unit"],
                           outcome=r["protocol"]["outcome"], planned_minimum=r["protocol"]["minimum_effect"])


class Review(_Reviewed):
    """Inspect .report for a copy of the complete result. Export only an issued receipt."""

    def __init__(self, report, root):
        super().__init__(report)
        self._root = root

    def export(self, path):
        """Record one receipt separately and write a single CLI-compatible report with its plan.

        Rerun the same call after an interrupted write. A receipt can accompany a
        statistical hold. It never authorizes a decision. No raw rows are included.
        """
        report = self.report
        if not self.can_export:
            reason = report.get("error") or report["handoff"]["reason"]
            raise ValueError(f"No handoff written. {reason}")
        root = self._root
        dest = _outside(path, root)
        if not dest.parent.is_dir():
            raise ValueError("Choose an existing folder for the shared JSON.")
        if _design(root)[1] != report["protocol_sha256"]:
            raise ValueError("The protected plan changed. Stop and recover the original.")
        pin = receipt_digest(report)
        content = (json.dumps(report, indent=2, allow_nan=False, sort_keys=True) + "\n").encode("utf-8")
        _available(dest, content)
        # Bind the first report before publishing the shared copy. Retries cannot replace it.
        _publish(root / "receipt.sha256", (pin + "\n").encode("ascii"))
        _publish(dest, content)
        return Card("Handoff saved", dest.name,
                    "Send only this JSON. The plan, review, limitations and software versions are included.",
                    "Your colleague can open this JSON in the offline Workbench reader (ds-reader). "
                    "They need separate access to the original assignment log and protected records. "
                    "Keep the original data for exact replay.",
                    f"saved = ds.open_handoff({dest.name!r}, assignments=ledger, records=trusted_records)")


def open_handoff(path, *, assignments, records):
    """Authenticate a report before displaying it. Get records separately from the custodian.

    No outcome export is needed. Missing records stop verification. Accepts
    a report path plus a ledger CSV or DataFrame and an independent directory.

        saved = ds.open_handoff("review.json", assignments="ledger.csv", records=trusted)
        saved.checks                  # Verified inputs, arithmetic and unchecked source outcomes
        saved.table.value.to_dict()   # Decision, arm labels, counts and interval terms
        saved.report                  # Verified plan, original estimate, assumptions and holds
        saved.explain()               # Inspect the checks and interval step by step
        saved.recalculate()           # Check Welch from eligible archived summaries
        saved.compare("rebuilt.csv")  # Check the primary outcome by ID and row order separately
        saved.compare_pair("a.csv", "b.csv", by_arm=True)
        saved.replay("original.csv")  # Full source replay requires the original environment
    """
    root = _records(records)
    protocol, pin = _design(root)
    receipt = _receipt(root)
    report = _read_json(_outside(path, root))
    log = _frame(assignments, protocol, log=True)
    verify_handoff_receipt(assignments=log, report=report, protocol_sha256=pin, receipt_sha256=receipt)
    return Handoff(report, log.copy(deep=True), pin, receipt)


def compare_pair(first, second, *, report, assignments, records, by_arm=False, summarize_deltas=False):
    """Verify a report and compare two rebuilt exports after the original expires.

    Pass paths or DataFrames for both exports and the ledger. Obtain the ledger
    and protected records independently. Only the planned primary outcome is
    compared. A change to an ancillary field is outside the check.

        pair = ds.compare_pair("a.csv", "b.csv", report="review.json",
                               assignments="ledger.csv", records=trusted, by_arm=True)
        pair["differing_from_original"]  # Unknown unless at least one mapping matches

    Set summarize_deltas=True for per-arm changes and a distribution check. This
    may disclose small groups. It never writes a file or replaces missing evidence.
    Use ds.open_handoff for the saved estimate and arithmetic checks.
    """
    saved = open_handoff(report, assignments=assignments, records=records)
    return saved.compare_pair(first, second, by_arm=by_arm, summarize_deltas=summarize_deltas)


class Handoff(_Reviewed):
    def __init__(self, report, log, pin, receipt):
        super().__init__(report, verified=True)
        self._log, self._pin, self._receipt = log, pin, receipt

    def explain(self):
        """Recheck the opened inputs and inspect the saved review. Use saved.checks for scope."""
        return inspection.review(self._checked_report())

    @property
    def checks(self):
        """Recheck the report, ledger and pins captured at open. Reopen to check files again."""
        return inspection.handoff_checks(self.explain())

    def compare(self, replacement):
        """Compare all registered outcomes and row order separately. No statistical rerun."""
        report = self.report
        result = compare_handoff_receipt(_frame(replacement, report["protocol"]), assignments=self._log,
                                         report=report, protocol_sha256=self._pin, receipt_sha256=self._receipt)
        return Comparison(result)

    def compare_pair(self, first, second, *, by_arm=False, summarize_deltas=False):
        """Check each file. Set by_arm=True for aggregate mismatch counts between files by assigned arm.

        Set summarize_deltas=True to include per-arm signed sums (second minus first),
        sums of absolute changes as exact decimal strings and same_distribution.
        Only the primary outcome is covered. No additional columns are checked.
        A match on one file establishes current discrepancies in the other. Neither
        counts nor a match establish editing history. Consider small-group disclosure.
        """
        protocol = self.report["protocol"]
        left, right = (_frame(item, protocol) for item in (first, second))
        a, b = self.compare(left), self.compare(right)
        pair = compare_registered_exports(left, right, assignments=self._log, protocol=protocol,
                                          protocol_sha256=self._pin, by_arm=by_arm, summarize_deltas=summarize_deltas)
        return Pair(first, second, a, b, pair)

    def _checked_report(self):
        saved = self.report
        verify_handoff_receipt(assignments=self._log, report=saved, protocol_sha256=self._pin,
                               receipt_sha256=self._receipt)
        return saved

    def recalculate(self):
        """Check Welch arithmetic from retained arm summaries. Never certify source outcomes."""
        saved = self._checked_report()
        if ("arm_summaries" not in saved or saved["verdict"] != "valid"
                or saved["protocol"]["outcome_type"] != "continuous"):
            raise ValueError("This review lacks eligible Welch summaries. Use the original data for exact replay.")
        arms = saved["arm_summaries"]
        for arm in ("control", "treated"):
            if arms[arm]["count"] != saved["evidence"]["sample_ratio"]["n_" + arm]:
                raise ValueError("Arm count differs from the verified review.")
        estimate = _welch(**arms)
        if canonical(estimate) != canonical(saved["estimate"]):
            raise ValueError("Aggregate arithmetic differs. Check software versions and recover the original.")
        return Arithmetic(status="matched", estimate=estimate, override_declared=saved["override"] is not None)

    def replay(self, original):
        """Require the full recalculated report to match, including versions, order and any override."""
        saved = self._checked_report()
        current = review_registered_experiment(_frame(original, saved["protocol"]), assignments=self._log,
                                               protocol=saved["protocol"], protocol_sha256=self._pin,
                                               snapshot=saved["parameters"]["snapshot"], override=saved["override"])
        if "error" in current:
            raise ValueError("Replay stopped. " + current["error"])
        if canonical(current) != canonical(saved):
            raise ValueError(_replay_differences(saved, current))
        return Card("Exact replay", "Review reproduced",
                    "Every saved field matched the new calculation.",
                    "All original limits and holds still apply. The source and design still need review.")


class _Answer(dict):
    def __str__(self):
        return str(self._card())

    def _repr_html_(self):
        return self._card()._repr_html_()


class CostSummary(_Answer):
    def __init__(self, *, estimate, **fields):
        super().__init__(**fields)
        self._estimate = estimate

    @property
    def table(self):
        """Original and shifted endpoints, in the same units as the registered outcome."""
        return self.explain()[["value"]]

    def explain(self):
        """Show the gross effect and each interval endpoint before and after the fee."""
        return inspection.cost(self._estimate, self["fixed_cost"], self["net"])

    def _repr_html_(self):
        return super()._repr_html_() + inspection.details(self.explain())

    def _card(self):
        net = self["net"]
        means = " · ".join(f"{key} n={arm['n']:,}, mean {arm['mean']:.6g}, SD {arm['sample_sd']:.6g}"
                           for key, arm in self["gross_arms"].items())
        return Card("Fixed cost · separate calculation", f"Net {net['effect']:+.6g} per {self['unit']}",
                    f"95% interval [{net['ci_low']:+.6g}, {net['ci_high']:+.6g}]. "
                    f"Gross {self['outcome']} · {means}.",
                    f"Assumes the additional {self['fixed_cost']:.6g} applies once to every treated assignment. "
                    "The original threshold and limitations still apply. This calculation stays outside the handoff.")


class Arithmetic(_Answer):
    def _card(self):
        est = self["estimate"]
        hold = " Analyst override declared. Decision on hold." if self["override_declared"] else ""
        return Card("Aggregate check only", "Welch calculation matches",
                    f"Treated minus control {est['effect']:+.6g} · 95% interval "
                    f"[{est['ci_low']:+.6g}, {est['ci_high']:+.6g}].",
                    "Source outcomes remain unchecked. No raw-data replay. All original limits apply." + hold,
                    caution=self["override_declared"])


class Pair(_Answer):
    def __init__(self, left, right, first, second, pair):
        counts = {k: pair[k] for k in ("n", "changed_outcomes", "moved_units")}
        changes = [r["outcomes_changed"] for r in (first, second)]
        # Two mismatches cannot identify the original, even if the candidates agree.
        original = {key: (None if all(changes) else counts["changed_outcomes"] if changed else 0)
                    for key, changed in zip(("first", "second"), changes)}
        super().__init__(first=first, second=second, between_rebuilds=counts, differing_from_original=original)
        if "by_arm" in pair:
            self["by_arm"] = pair["by_arm"]
        # Keep local filenames out of the machine-readable result.
        names = [Path(p).name if isinstance(p, (str, os.PathLike)) else "" for p in (left, right)]
        unique = all(n.isprintable() and n for n in names) and names[0] != names[1]
        self._names = names if unique else ["First", "Second"]

    def _card(self):
        first, second = self["first"], self["second"]
        left, right = self._names
        counts = self["between_rebuilds"]
        hold = " The original decision remains on hold." if first["original_hold"] else ""
        if first["outcomes_changed"] != second["outcomes_changed"]:
            match, other = (right, left) if first["outcomes_changed"] else (left, right)
            n = counts["changed_outcomes"]
            detail = (f"{match} matches the original outcomes. {other} differs from the original for "
                      f"{n:,} assigned unit{'s' if n != 1 else ''}.")
        elif first["outcomes_changed"]:
            detail = "Neither preserves the original outcomes. The count against the original is unknown for both."
        else:
            detail = "Both preserve every original outcome."
        arms = ""
        if "by_arm" in self:
            arms = " Differences by assigned arm between files · " + ", ".join(
                f"{r['arm']} {r['changed_outcomes']:,} of {r['n']:,}" for r in self["by_arm"]) + "."
            if "signed_change" in self["by_arm"][0]:
                arms += f" {right} minus {left} in outcome units · " + " · ".join(
                    f"{r['arm']} net {r['signed_change']}, absolute {r['absolute_change']}, "
                    + ("same distribution" if r["same_distribution"] else "different distribution")
                    for r in self["by_arm"]) + ". Check for small groups before sharing."
        return Card("Two rebuilds", f"{left} · {first._card().title}. {right} · {second._card().title}.",
                    f"Between the two files · {counts['changed_outcomes']:,} outcome differences and "
                    f"{counts['moved_units']:,} moved positions among {counts['n']:,} assignments." + arms,
                    detail + " The number and cause of historical edits remain unknown. No analysis was replayed." + hold,
                    caution=bool(hold) or any(row["status"] != "same" for row in (first, second)))


class Comparison(_Answer):
    """Keep the original machine-readable status alongside a direct notebook interpretation."""

    def _card(self):
        titles = {"same": "Outcomes and order match", "order": "Same outcomes, different row order",
                  "values": "Outcomes changed, order matches", "values_and_order": "Outcomes and order changed"}
        if self["outcomes_changed"]:
            action = "Set this file aside and investigate. The receipt cannot identify which units or how many."
        elif self["order_changed"]:
            action = "Each assignment has its original outcome. Confirm the reorder before reuse."
        else:
            action = "The tracked inputs match. Use the original export for exact replay."
        hold = " The original decision remains on hold." if self["original_hold"] else ""
        if self["override_declared"]:
            hold += " Check the declared override."
        return Card("Comparison only", titles[self["status"]], action,
                    "No analysis was replayed. Keep the original limitations." + hold,
                    caution=self["status"] != "same" or self["original_hold"])


def _by_arm(roster, ends, now, watermark, lag_cutoff, issues):
    """Timing groups are exclusive. Assignment defects may overlap for the same unit."""
    rows = {arm: dict(arm=arm, covered=0, open=0, source_only=0, lag_only=0, both=0)
            for arm in sorted(set(roster.values()))}
    if issues is not None:
        for arm, row in rows.items():
            row.update(issues[arm])
    for key, arm in roster.items():
        row, end = rows[arm], ends[key]
        source, lag = end > watermark, end > lag_cutoff
        group = ("open" if end > now else "both" if source and lag else "source_only" if source
                 else "lag_only" if lag else "covered")
        row[group] += 1
    return list(rows.values())


def _cutoff(value):
    # ISO minute precision means zero seconds. Keep the explicit offset and
    # leave the registered follow-up format and stored evidence unchanged.
    if isinstance(value, str):
        value = re.sub(r"(T[0-9]{2}:[0-9]{2})(Z|[+-][0-9]{2}:[0-9]{2})$", r"\1:00\2", value)
    return _instant(timestamp(value))


def check_delivery(data, assignments, *, unit, treatment, window_days, lag_days, as_of, complete_through,
                   assigned_treatment=None):
    """Check membership and elapsed time before trusting an export. No outcome values are used.

    In pandas the ID can be a column or a named index. Extra fields are ignored.
    If the log calls its treatment column "variant", use assigned_treatment="variant".
    Pass timezone-aware pandas timestamps or ISO strings. For example,

        df.pipe(ds.check_delivery, log, unit="id", treatment="arm", window_days=7,
                lag_days=1, as_of=now, complete_through=cutoff)

    A CSV ledger must contain exactly unit, treatment and assigned_at. Times
    require a UTC offset. Use e.g. 2026-10-24T12:00:00Z. The two check cutoffs
    also accept 2026-10-24T12:00Z. Counts remain descriptive on complete deliveries.
    Use register_follow_up and review_update for a pinned history of multiple looks.
    Accepts DataFrames or CSV paths. delivery.timing_by_arm returns a DataFrame
    indexed by assigned arm with both timing and roster counts. The exclusive
    groups are open, source_only, lag_only, both and covered. Use delivery.timing
    for just these counts or delivery.roster for assignment defects. The result
    exposes delivery.eligible_through (latest eligible end),
    delivery.required_through (source cutoff) and
    delivery.earliest_review_at (with lag) as UTC timestamps. Both thresholds
    are inclusive. Run delivery.table for timing and overlapping roster defects,
    or delivery.explain() for the rules and calculations.
    Reuse delivery.checks on fresh DataFrames with fresh cutoffs. Copy
    print(delivery.checks.code) for a new notebook.
    Try ds.preview("delivery") without data. delivery.unexpected_units counts IDs outside the assigned
    population, or is None for unavailable diagnostics. Run
    delivery.export("audit.json") to save a single aggregate snapshot.
    """
    design = dict(unit=unit, treatment=treatment)
    _days(window_days, lag_days)
    if isinstance(assignments, pd.DataFrame):
        ledger = project(assignments, unit, treatment, ledger=True, timed=True,
                         assigned_treatment=assigned_treatment)
    else:
        if assigned_treatment is not None:
            raise ValueError("Use a DataFrame for a log with a different treatment column.")
        ledger = _frame(assignments, design, log=True, timed=True)
    log = _split(ledger, unit, treatment)
    roster = _mapping(log, unit, treatment, source="assignment_log")
    if len(set(roster.values())) != 2:
        raise ValueError("Supply the complete two-arm assignment log.")
    _, starts, ends, earliest = _schedule(ledger, roster, window_days, lag_days)
    now = _cutoff(as_of)
    watermark = _cutoff(complete_through)
    through = _through(now, watermark, lag_days)
    if max(starts.values()) > now:
        raise ValueError("A closed roster cannot contain assignments after the extract time.")
    # Count the ledger once. Repeated or absent export rows cannot change these numbers.
    frame = _frame(data, design, membership_only=True)
    try:
        message, diagnostics, issues = discrepancies(frame, unit, treatment, roster)
    except AssignmentError as exc:
        message, diagnostics, issues = str(exc), exc.diagnostics, None
    by_arm = _by_arm(roster, ends, now, watermark, _through(now, now, lag_days), issues)
    covered = sum(row["covered"] for row in by_arm)
    opened = sum(row["open"] for row in by_arm)
    waiting = len(roster) - covered
    status = "rejected" if diagnostics else "waiting" if waiting else "covered"
    distinct = None if issues is None else len(frame) - diagnostics.get("duplicate_rows", 0)
    result = Delivery(status=status, summary=message, diagnostics=diagnostics, assigned=len(roster),
                    rows=len(frame), distinct=distinct,
                    by_arm=by_arm, as_of=_utc(now), complete_through=_utc(watermark),
                    window_days=window_days, lag_days=lag_days,
                    covered=covered, waiting=waiting, open=opened, lagging=waiting-opened,
                    mature_through=_utc(through), required_through=_utc(max(ends.values())),
                    earliest_review_at=_utc(earliest))
    result.checks = checks(unit=unit, treatment=treatment, assigned_treatment=assigned_treatment,
                           window_days=window_days, lag_days=lag_days)
    return result


class Delivery(_Answer):
    @property
    def table(self):
        """By assigned arm, show timing and any measurable roster defects together."""
        counts = self.timing_by_arm
        counts.insert(0, "assigned", counts[["open", "source_only", "lag_only", "both", "covered"]].sum(axis=1))
        return inspection.with_overlap(counts)

    @property
    def eligible_through(self):
        """Latest eligible window end, inclusive, in UTC. Roster checks are separate."""
        return pd.Timestamp(self["mature_through"])

    def explain(self):
        """Inspect elapsed-time rules, assignment counts and deadlines as a pandas table."""
        return inspection.delivery(self)

    @property
    def required_through(self):
        """Minimum source coverage for the entire cohort."""
        return pd.Timestamp(self["required_through"])

    @property
    def earliest_review_at(self):
        """Earliest possible review with a reconciled file and sufficient source coverage."""
        return pd.Timestamp(self["earliest_review_at"])

    @property
    def unexpected_units(self):
        """Unexpected distinct IDs. Unreadable labels give None, never a false zero."""
        diagnostics = self["diagnostics"]
        return diagnostics.get("unexpected_units") if diagnostics else 0

    @property
    def timing_by_arm(self):
        return pd.DataFrame(self["by_arm"]).set_index("arm")

    @property
    def timing(self):
        """Exclusive counts on the assigned population. Each assignment appears once."""
        return self.timing_by_arm[["open", "source_only", "lag_only", "both", "covered"]]

    @property
    def roster(self):
        """Overlapping defects against the assignment log, or None for unreadable labels."""
        table = self.timing_by_arm
        if "affected" in table:
            return table[["missing", "repeated", "wrong_arm", "affected"]]
        return None

    def export(self, path):
        """Save aggregate diagnostics only. This descriptive snapshot cannot verify a source."""
        path = Path(path)
        if path.suffix.lower() != ".json":
            raise ValueError("Choose a .json filename for the delivery diagnostics.")
        _publish(path, (json.dumps(self, indent=2, allow_nan=False, sort_keys=True) + "\n").encode())
        return Card("Diagnostics saved", path.name, "Aggregate counts and timing only.",
                    "This snapshot cannot verify source data or authorize a decision.")

    def __str__(self):
        return super().__str__() + "\n" + self.table.to_string()

    def _repr_html_(self):
        counts = self.table.reset_index().to_dict("records")
        return super()._repr_html_() + delivery_table(counts) + inspection.details(self.explain())

    def _card(self):
        titles = {"rejected": "Fix the export before review", "waiting": "Wait for complete follow-up",
                  "covered": "Check the outcome data next"}
        unique = "distinct IDs unknown" if self["distinct"] is None else f"{self['distinct']:,} distinct IDs"
        timing = (f"{self['rows']:,} rows · {unique} · {self['assigned']:,} assigned. "
                  f"{self['covered']:,} of {self['assigned']:,} covered by time · "
                  f"{self['open']:,} open · {self['lagging']:,} awaiting coverage")
        details = (f"Eligible through {self['mature_through']}. "
                   f"Earliest review {self['earliest_review_at']} with source coverage through "
                   f"{self['required_through']} and a reconciled file. Supplied ledger only. "
                   "Outcome values have not been checked.")
        return Card("Delivery check", titles[self["status"]], timing, self["summary"] + " " + details,
                    'delivery.table  # Timing and roster by assigned arm\n'
                    'delivery.eligible_through  # Latest eligible window end\n'
                    'delivery.explain()  # Check the timing rules\n'
                    'print(delivery.checks.code)  # Reuse on another frame or named index\n'
                    'delivery.export("audit.json")  # Aggregate diagnostics only',
                    caution=self["status"] != "covered")
