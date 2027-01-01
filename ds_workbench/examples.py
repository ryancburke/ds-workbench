"""Synthetic notebook previews. Nothing is read from the user's session or written to disk."""
import pandas as pd

from . import inspection
from .core.protocol import protocol_digest, register_experiment
from .experiment import review_registered_experiment
from .frames import _comparison, _fingerprint, audit_roster
from .notebook import check_delivery
from .notebook_view import Card, ReviewView

_TOPICS = {
    "quality": ("Which values need attention?", 'ds.check_quality(df, key="order_id")'),
    "join": ("Will a merge multiply rows?", 'ds.check_join(orders, customers, on="customer_id", how="left")'),
    "leakage": ("Could a feature reveal the target?", 'ds.check_leakage(train, target="churned")'),
    "roster": ("Can I trust this join?",
               'audit = df.pipe(ds.audit_roster, ledger, unit="id", treatment="arm")\n'
               'audit.table  # Counts by original arm, including overlap\n'
               'audit.unexpected_units, audit.unexpected_conflicts\n'
               'audit.explain()  # Inspect overlap and row balance\n'
               'print(audit.checks.code)  # Reuse with a column or named index\n'
               '# df.pipe(ds.require_roster, ledger, unit="id", treatment="arm")  # Stop a bad join'),
    "delivery": ("When can I close the dashboard?",
                 'delivery = ds.check_delivery(df, ledger, unit="id", treatment="arm",\n'
                 '    window_days=7, lag_days=2, as_of=now, complete_through=cutoff)\n'
                 'delivery.table  # Timing and roster by assigned arm\n'
                 'delivery.eligible_through, delivery.unexpected_units\n'
                 'delivery.explain()  # Inspect both deadlines\n'
                 'print(delivery.checks.code)  # Supply current cutoffs on each call'),
    "snapshot": ("Can I use a replacement?",
                 'check = ds.verify_snapshot(replacement, ledger, record=protected_file, errors="report")\n'
                 'check.table\n'
                 'check.explain()'),
    "review": ("How did we get this interval?",
               'saved = ds.open_handoff("review.json", assignments=ledger, records=trusted)\n'
               'saved.checks  # What was verified?\n'
               'saved.table.value.to_dict()  # Reuse full-precision values\n'
               'saved.explain()  # Or result.explain() on a new review\n'
               '# saved.after_cost(fee).table  # Known fixed fee per treated assignment only'),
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
    review = ReviewView(report)
    return Example("review", "Treated minus control, with equal allocation. Check the interval against the "
                   "prespecified minimum. A handoff needs separate trusted records.",
                   review.explain(), review.table)


def preview(topic=None):
    """See the output before using your data. No files, registration or setup needed.

    ds.preview()              # Choose an example
    ds.preview("quality")     # Missing amounts and repeated IDs
    ds.preview("join")        # Match coverage and duplicate keys
    ds.preview("leakage")     # Features to investigate before training
    ds.preview("roster")      # Why identical row counts can hide assignment errors
    ds.preview("delivery")    # Time gates and roster checks
    ds.preview("snapshot")    # Reordering versus keyed edits
    ds.preview("review")      # Welch arithmetic and a planned threshold

    Both examples and your results have .table and .explain(). Copy an
    example's .code to adapt the call. For your own checks call
    audit.explain(), delivery.explain(), check.explain() or result.explain().
    """
    if topic is None:
        return Card("Start without data", "Which result do you want to inspect?",
                    "Choose a synthetic example to see a call, output and calculation.",
                    "Try .table on the example or your result. Use .explain() for the steps, values and rules.",
                    "\n".join(f'ds.preview("{key}")  # {title}' for key, (title, _) in _TOPICS.items()))
    if not isinstance(topic, str) or topic not in _TOPICS:
        raise ValueError("Choose a topic from ds.preview(). Available topics include " + ", ".join(_TOPICS))
    if topic in ("quality", "join", "leakage"):
        from .data_checks import check_join, check_leakage, check_quality

        if topic == "quality":
            result = check_quality(pd.DataFrame({"order_id": [1, 2, 2], "amount": [25, 30, None]}), key="order_id")
        elif topic == "join":
            orders = pd.DataFrame({"customer_id": [1, 2, 2, 3]})
            customers = pd.DataFrame({"customer_id": [1, 2, 2]})
            result = check_join(orders, customers, on="customer_id", how="left")
        else:
            train = pd.DataFrame({"churned": [0, 1] * 40, "refund": [0, 100] * 40, "tenure": range(80)})
            result = check_leakage(train, target="churned")
        return result._as_example(_TOPICS[topic][1])
    if topic == "review":
        return _review()
    log = pd.DataFrame({"id": range(6), "arm": ["A", "B"] * 3})
    keys = dict(unit="id", treatment="arm")
    if topic in ("roster", "delivery"):
        data = log.iloc[[0, 0, 2, 3, 4, 5]].copy()
        data.iloc[1, 1] = "B"
    if topic == "roster":
        audit = audit_roster(data, log, **keys)
        return Example(topic, "Six rows for six assignments. A repeated ID has two labels and a different ID is "
                       "missing. Six assigned − one missing + zero unexpected + one extra row = six rows.",
                       audit.explain(), audit.table)
    if topic == "delivery":
        timed = log.assign(assigned_at=pd.to_datetime(["2026-04-01", "2026-04-03", "2026-04-04"] * 2, utc=True))
        result = check_delivery(data, timed, **keys, window_days=7, lag_days=2,
                                as_of="2026-04-10T12:00Z", complete_through="2026-04-09T12:00Z")
        return Example(topic, f"Eligible through {result['mature_through']}. Two windows remain open. "
                       "The missing and repeated IDs block closure even after time catches up. "
                       f"Unexpected IDs outside the table · {result.unexpected_units}.", result.explain(), result.table)
    original = log.assign(amount=[2, 3, 4, 5, 6, 7])
    options = dict(**keys, assigned_treatment="arm", outcome="amount")
    saved = _fingerprint(original, log, **options)
    changed = original.assign(amount=[4, 3, 2, 5, 6, 7])
    current = _fingerprint(changed.iloc[::-1], log, **options)
    check = _comparison(saved, current)
    return Example(topic, "Same totals after two amounts swap within one arm. Both order and keyed values differ. "
                   "In real work, save_snapshot must run before expiry and the original record must be protected.",
                   check.explain(), check.table)
