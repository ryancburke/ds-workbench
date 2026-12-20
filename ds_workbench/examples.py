"""Synthetic notebook previews. Nothing is read from the user's session or written to disk."""
import pandas as pd

from . import inspection
from .core.protocol import protocol_digest, register_experiment
from .experiment import review_registered_experiment
from .frames import _comparison, _fingerprint, audit_roster
from .notebook import check_delivery
from .notebook_view import Card

_TOPICS = {
    "roster": ("Can I trust this join?",
               'audit = df.pipe(ds.audit_roster, ledger, unit="id", treatment="arm")\n'
               'audit.by_arm\n'
               'audit.explain()  # Inspect overlap and row balance\n'
               '# df.pipe(ds.require_roster, ledger, unit="id", treatment="arm")  # Stop a bad join'),
    "delivery": ("When can I close the dashboard?",
                 'delivery = ds.check_delivery(df, ledger, unit="id", treatment="arm",\n'
                 '    window_days=7, lag_days=2, as_of=now, complete_through=cutoff)\n'
                 'delivery.timing_by_arm\n'
                 'delivery.explain()  # Inspect both deadlines'),
    "snapshot": ("Can I use a replacement?",
                 'check = ds.verify_snapshot(replacement, ledger, record=protected_file, errors="report")\n'
                 'check.status\n'
                 'check.explain()'),
    "review": ("How did we get this interval?",
               'saved = ds.open_handoff("review.json", assignments=ledger, records=trusted)\n'
               'saved.explain()  # Or result.explain() on a new review\n'
               'saved.recalculate()  # Eligible Welch summaries only'),
}


class Example:
    """A synthetic output table, a call template and the full calculation in .explain()."""

    def __init__(self, topic, note, steps, table):
        title, self.code = _TOPICS[topic]
        self._intro = Card("Synthetic example", title, note, "Adapt this template to your own data.", self.code)
        self.table = table
        self._steps = steps

    def explain(self):
        return self._steps.copy()

    def __repr__(self):
        return str(self._intro) + "\n\n" + self.table.to_string()

    def _repr_html_(self):
        return (self._intro._repr_html_() + '<div style="overflow:auto;margin-top:8px">'
                + self.table.to_html(escape=True, border=0)
                + '</div>' + inspection.details(self._steps))


def _review():
    log = pd.DataFrame({"id": range(120), "arm": ["A", "B"] * 60})
    protocol = register_experiment(log, experiment_id="demo", assignment_snapshot="example",
                                   unit="id", treatment="arm", treated_value="B", expected_units=len(log),
                                   expected_treated_share=.5, outcome="margin", outcome_window="one week",
                                   outcome_type="continuous", minimum_effect=1.)
    data = log.assign(margin=[4., 7., 8., 10., 9., 13.] * 20)
    report = review_registered_experiment(data, assignments=log, protocol=protocol,
                                          protocol_sha256=protocol_digest(protocol), snapshot="demo")
    steps = inspection.review(report)
    return Example("review", "Treated minus control, with equal allocation. Check the interval against the "
                   "prespecified minimum. A handoff needs separate trusted records.",
                   steps, steps.loc[["effect", "se", "ci_low", "ci_high", "minimum_effect", "practical_effect"]])


def preview(topic=None):
    """See the output before using your data. No files, registration or setup needed.

    ds.preview()              # Choose an example
    ds.preview("roster")      # Why identical row counts can hide assignment errors
    ds.preview("delivery")    # Time gates and roster checks
    ds.preview("snapshot")    # Reordering versus keyed edits
    ds.preview("review")      # Welch arithmetic and a planned threshold

    Each example has .table, .code and .explain(). For your own checks call
    audit.explain(), delivery.explain(), check.explain() or result.explain().
    """
    if topic is None:
        return Card("Start without data", "Which result do you want to inspect?",
                    "Choose a synthetic example to see a call, output and calculation.",
                    "Use .explain() on your own result for a pandas table of steps, values and rules.",
                    "\n".join(f'ds.preview("{key}")  # {title}' for key, (title, _) in _TOPICS.items()))
    if not isinstance(topic, str) or topic not in _TOPICS:
        raise ValueError('Choose "roster", "delivery", "snapshot" or "review". Run ds.preview() for the menu.')
    if topic == "review":
        return _review()
    log = pd.DataFrame({"id": range(6), "arm": ["A", "B"] * 3})
    keys = dict(unit="id", treatment="arm")
    if topic == "roster":
        data = log.iloc[[0, 0, 2, 3, 4, 5]].copy()
        data.iloc[1, 1] = "B"
        audit = audit_roster(data, log, **keys)
        return Example(topic, "Six rows for six assignments. A repeated ID has two labels and a different ID is "
                       "missing. Count each affected assignment once.", audit.explain(), audit.by_arm)
    if topic == "delivery":
        timed = log.assign(assigned_at=pd.to_datetime(["2026-04-01", "2026-04-03", "2026-04-04"] * 2, utc=True))
        result = check_delivery(log, timed, **keys, window_days=7, lag_days=2,
                                as_of="2026-04-10T12:00Z", complete_through="2026-04-09T12:00Z")
        return Example(topic, "Roster complete. Two windows remain open and two closed windows still need both "
                       "source coverage and reporting time.", result.explain(), result.timing_by_arm)
    original = log.assign(amount=[2, 3, 4, 5, 6, 7])
    options = dict(**keys, assigned_treatment="arm", outcome="amount")
    saved = _fingerprint(original, log, **options)
    changed = original.assign(amount=[4, 3, 2, 5, 6, 7])
    current = _fingerprint(changed.iloc[::-1], log, **options)
    steps = _comparison(saved, current).explain()
    return Example(topic, "Same totals after two amounts swap within one arm. Both order and keyed values differ. "
                   "In real work, save_snapshot must run before expiry and the original record must be protected.",
                   steps, steps[["value"]])
