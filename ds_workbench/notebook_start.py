"""A read-only first cell. Reuse an independent ledger without guessing the design."""
import csv
from html import escape
import os
from pathlib import Path

import pandas as pd

from . import notebook
from ._frame_columns import timestamp
from .core.protocol import AssignmentError, _mapping
from .follow_up import _instant
from .notebook_view import Card


def start(assignments=None, *, unit=None, treatment=None):
    """Show local notebook checks. For experiments, pass an independent ledger as a DataFrame or CSV.

    ds.preview()  # See synthetic output and calculations, without your own data
    work = ds.start("allocation.csv")
    work

    With a two-column ledger use work.plan, work.review or work.open_handoff.
    With assigned_at as a third column use work.check_delivery. If the assignment
    column isn't arm, treatment or variant, name both columns. This takes an
    in-memory snapshot. Start again to use a changed log. No records are written.
    """
    if assignments is None and unit is None and treatment is None:
        return Card("Start here", "Check the data in your notebook",
                    "Use a pandas DataFrame you already have. The checks run locally without a key or account.",
                    "Choose a line below. Try ds.preview() first for working examples.",
                    'ds.check_quality(df)\n'
                    'ds.check_join(orders, customers, on="customer_id", how="left")\n'
                    'ds.check_leakage(train, target="churned")\n\n'
                    '# Experiment → independent ID and arm log, plus assigned_at for timing\n'
                    'work = ds.start("ledger.csv")\nwork\n\n'
                    '# Existing pandas analysis → df.pipe(ds.audit_roster, ledger, unit="id", treatment="arm")\n'
                    '# Saved dashboard review → release = ds.open_review("review.md")\n'
                    '# Past notebook → past = ds.open_checks("previous.ipynb")\n'
                    '# New check → check = ds.checks(unit="id", treatment="arm")\n'
                    '# Dashboard → work.check_delivery(...)\n'
                    '# Agreed experiment → work.plan(...) → trial.review(...) → result.export(...)\n'
                    '# Inherited report → work.open_handoff(...) → saved.recalculate() or saved.compare_pair(...)')
    if isinstance(assignments, pd.DataFrame):
        columns = list(assignments.columns)
    elif isinstance(assignments, (str, os.PathLike)):
        with Path(assignments).open(encoding="utf-8-sig", newline="") as stream:
            columns = next(csv.reader(stream, strict=True), [])
    else:
        raise TypeError("Pass the independent assignment log as a DataFrame or a local CSV path.")
    timed = "assigned_at" in columns
    if (len(columns) != 2 + timed or any(not isinstance(c, str) or not c.isprintable()
                                         or not c or c.strip() != c for c in columns)
            or len(set(columns)) != len(columns)):
        raise ValueError("Use the independent log with just ID and arm, plus assigned_at for a dashboard. "
                         "Keep outcomes in a separate file.")
    fields = set(columns) - {"assigned_at"}
    if unit is None and treatment is None:
        arms = [c for c in fields if c.casefold() in {"arm", "treatment", "variant"}]
        if len(arms) == 1:
            treatment, = arms
            unit, = fields - {treatment}
    if not isinstance(unit, str) or not isinstance(treatment, str) or {unit, treatment} != fields:
        raise ValueError('Specify both log columns explicitly, e.g. ds.start(ledger, unit="id", treatment="group").')
    frame = notebook._frame(assignments, {"unit": unit, "treatment": treatment}, log=True, timed=timed)
    roster = _mapping(frame[[unit, treatment]], unit, treatment, source="assignment_log")
    if len(set(roster.values())) != 2:
        raise AssignmentError("Supply the complete independent log with exactly two arms.", source="assignment_log")
    if timed:
        for value in frame["assigned_at"]:
            _instant(timestamp(value))
    cls = TimedLedger if timed else Ledger
    return cls(frame.copy(deep=True), unit, treatment)


class _Ledger:
    def __init__(self, frame, unit, treatment):
        self._data = frame
        self._unit = unit
        self._treatment = treatment

    def _title(self):
        return f"{len(self._data):,} assignments · ID {self._unit} · arm {self._treatment}"

    def __repr__(self):
        return "\n\n".join([self._title(), *(str(card) for card in self._actions())])

    def _repr_html_(self):
        heading = escape(self._title())
        return (f'<section style="font:15px/1.5 system-ui;color:#183541;background:white;padding:12px;'
                f'border-radius:14px;overflow-wrap:anywhere"><strong>{heading}</strong>'
                + "".join('<div style="margin-top:10px">'+c._repr_html_()+'</div>' for c in self._actions())
                + "</section>")


class TimedLedger(_Ledger):
    """Use one timestamped assignment snapshot to check new exports against the same population."""

    def check_delivery(self, data, *, window_days, lag_days, as_of, complete_through):
        """Pass the dashboard, planned days, extract time and guaranteed source coverage. No inference."""
        return notebook.check_delivery(data, assignments=self._data, unit=self._unit, treatment=self._treatment,
                                       window_days=window_days, lag_days=lag_days,
                                       as_of=as_of, complete_through=complete_through)

    def _actions(self):
        return [Card("Timed log", "Can we use today’s dashboard?",
                     "Check missing IDs, duplicates, wrong arms and waiting periods by assigned arm. "
                     "No effect is estimated.",
                     "Replace the blanks with whole days and quoted times such as 2026-10-24T12:00:00Z. "
                     "Use the guaranteed source cutoff, even if the latest event is newer.",
                     'delivery = work.check_delivery(\n    "dashboard.csv", window_days=..., lag_days=...,\n'
                     '    as_of=..., complete_through=...,\n)\ndelivery'),
                Card("Next delivery", "Keep this ledger for the next export",
                     "Run the check again with both new timestamps. Start again if the independent ledger changes.",
                     "Use ds.register_follow_up for a registered sequence of reviews. "
                     "A delivery check alone cannot certify a final analysis.",
                     'delivery.timing_by_arm\ndelivery.export("audit.json")')]


class Ledger(_Ledger):
    """Work with one closed assignment snapshot. The protected records always come from the custodian."""

    def plan(self, *, records, experiment_id, assignment_snapshot, outcome_window, treated_value, outcome,
             outcome_type, expected_treated_share, expected_units, minimum_effect=None):
        """Register a new fixed design using the planned population and share before opening outcomes."""
        return notebook.plan(self._data, unit=self._unit, treatment=self._treatment, records=records,
                             experiment_id=experiment_id, assignment_snapshot=assignment_snapshot,
                             outcome_window=outcome_window, treated_value=treated_value, outcome=outcome,
                             outcome_type=outcome_type, expected_treated_share=expected_treated_share,
                             expected_units=expected_units, minimum_effect=minimum_effect)

    def review(self, data, *, records, snapshot, override=None):
        """Resume an existing design after a restart. Confirm full follow-up before estimating."""
        return notebook.review(data, assignments=self._data, records=records, snapshot=snapshot, override=override)

    def open_handoff(self, path, *, records):
        """Check an existing report with read-only, independently controlled records and this ledger."""
        return notebook.open_handoff(path, assignments=self._data, records=records)

    def _actions(self):
        return [Card("Received a report", "Check a colleague’s work",
                     "You can verify the saved result even after the original export expires.",
                     "Get the protected records directory independently. Keep the report outside it.",
                     'saved = work.open_handoff("review.json", records=...)\nsaved\n'
                     '# saved.recalculate() checks eligible Welch summaries\n'
                     '# saved.compare_pair("a.csv", "b.csv", by_arm=True) checks two rebuilds'),
                Card("New experiment", "Record the agreed design",
                     "Before opening outcomes, use your approved plan for the population, treatment share, "
                     "primary outcome and horizon. Use a new protected directory for each experiment.",
                     'Replace each ... with a value. Use "continuous" or "binary". '
                     "Omit minimum_effect if none was agreed. For binary outcomes, 0.01 is one percentage point.",
                     'trial = work.plan(\n    records=..., experiment_id=..., assignment_snapshot=...,\n'
                     '    outcome_window=..., outcome=..., outcome_type=...,\n'
                     '    treated_value=..., expected_treated_share=...,\n'
                     '    expected_units=..., minimum_effect=...,\n)\ntrial\n'
                     '# At close, after confirming complete follow-up\n'
                     '# result = trial.review("close.csv", snapshot="final")\n'
                     '# Inspect result, then result.export("review.json")'),
                Card("Existing plan", "Resume a review",
                     "Use the same protected directory after a restart. Confirm every assignment has full follow-up.",
                     "Give the final export a version name. Inspect the result before sharing it.",
                     'result = work.review("close.csv", records=..., snapshot=...)\nresult')]
