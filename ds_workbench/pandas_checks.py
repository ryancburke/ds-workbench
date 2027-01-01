"""Reusable pandas rules. Keep schemas separate from each delivery and its evidence."""
from collections.abc import Mapping
from dataclasses import dataclass, replace
from html import escape

import numpy as np
import pandas as pd
from pandas.api.types import is_float_dtype, is_integer_dtype

from . import inspection
from .follow_up import _days
from .notebook_view import Card

_ROSTER = ("assigned", "missing", "repeated", "wrong_arm", "overlap", "affected")
_REASONS = {
    "missing": "missing IDs", "repeated": "repeated IDs", "wrong_arm": "IDs with wrong labels",
    "unexpected": "unexpected IDs", "open": "windows still open",
    "source_only": "waiting for source coverage", "lag_only": "waiting for reporting delay",
    "both": "waiting for coverage and delay",
}


def _name(value):
    if not isinstance(value, str) or not value.isprintable() or not value or value.strip() != value:
        raise ValueError("Use nonempty names without surrounding whitespace or control characters.")
    return str(value)


def _metric_values(frame, metric):
    """Validate a metric without coercion, imputation or changes to the caller's frame."""
    if metric not in frame:
        raise ValueError(f"Missing metric column {metric!r}. Check the column name.")
    values = frame[metric]
    floating = is_float_dtype(values.dtype)
    if not (floating or is_integer_dtype(values.dtype)) or values.isna().any():
        raise ValueError(f"Use a complete integer or floating-point column for {metric!r}.")
    if floating and not np.isfinite(values).all():
        raise ValueError(f"Use finite values for {metric!r}.")
    return values


@dataclass(frozen=True, kw_only=True)
class PandasChecks:
    """One reusable set of rules. Call on each new frame, or use .guard in a pipe."""

    unit: str
    treatment: str
    assigned_treatment: str | None = None
    window_days: int | None = None
    lag_days: int | None = None
    required: tuple[str, ...] = ()

    def __post_init__(self):
        for key in ("unit", "treatment", "assigned_treatment"):
            if key != "assigned_treatment" or self.assigned_treatment is not None:
                object.__setattr__(self, key, _name(getattr(self, key)))
        if self.unit in (self.treatment, self.assigned_treatment):
            raise ValueError("Use different columns for IDs and assignments.")
        if self.window_days is not None or self.lag_days is not None:
            _days(self.window_days, self.lag_days)
            if "assigned_at" in (self.unit, self.treatment, self.assigned_treatment):
                raise ValueError("Reserve assigned_at for the assignment timestamp.")
        names = (self.required,) if isinstance(self.required, str) else self.required
        if not isinstance(names, (list, tuple)):
            raise ValueError("Pass required as a name or a list of names.")
        names = tuple(_name(k) for k in names)
        if len(set(names)) != len(names) or set(names) & (set(_REASONS) | {"unreadable"}):
            raise ValueError("Use unique requirement names distinct from built-in blockers.")
        object.__setattr__(self, "required", names)

    def review(self, *, approvals=None, sum_by_arm=None, extracted="extracted", through="through"):
        """Make a dashboard review you can save and rerun without the original notebook.

            release = check.review(approvals={"owner": "signed", "finance": "approved"},
                                   sum_by_arm="cents")
            report = release({"draft": draft, "latest": latest}, schedule, records, current="latest")
            report.table, report.approvals, report.by_arm, report.totals
            release.save("review.md")
            release = ds.open_review("review.md")

        Index records by version. Give an exact approved string for every required
        field. Extra approvals add requirements. Timed checks use the extracted
        and through columns in each record. Only the explicitly selected version
        can supply totals, and only if all its checks pass.
        """
        from .pandas_review import make_review

        return make_review(self, approvals, sum_by_arm, extracted, through)

    def save(self, path):
        """Save settings only. Reopen with ds.open_checks("rules.json").use().

        Identical reruns are safe. Choose a new filename if your rules change.
        """
        from .check_history import save_checks

        return save_checks(self, path)

    def replace(self, *, also_require=(), **changes):
        """Change settings on a copy. Existing requirements carry forward.

            check.replace(unit="outlet", window_days=5, lag_days=1, also_require="finance")
            check.replace(window_days=None, lag_days=None)  # Only if timing is verified separately

        Use required=("owner_signoff", "finance") to replace the entire list.
        Supply fresh Boolean evidence for every name on each version.
        """
        extra = (also_require,) if isinstance(also_require, str) else also_require
        if not isinstance(extra, (tuple, list)):
            raise ValueError("Pass also_require as a name or list of names.")
        if extra:
            if "required" in changes:
                raise ValueError("Choose also_require to add names or required to replace the list.")
            changes["required"] = self.required + tuple(extra)
        return replace(self, **changes)

    @property
    def code(self):
        """A portable definition with no rows, cutoffs or previous approval values."""
        args = [f"unit={self.unit!r}", f"treatment={self.treatment!r}"]
        if self.assigned_treatment is not None:
            args.append(f"assigned_treatment={self.assigned_treatment!r}")
        if self.window_days is not None:
            args.extend([f"window_days={self.window_days}", f"lag_days={self.lag_days}"])
        if self.required:
            args.append(f"required={self.required!r}")
        return "import ds_workbench as ds\ncheck = ds.checks(" + ", ".join(args) + ")"

    def _example(self):
        args = ["df", "schedule"]
        if self.window_days is not None:
            args.extend(["as_of=extract_time", "complete_through=source_cutoff"])
        if self.required:
            args.append(f"evidence={dict.fromkeys(self.required)!r}")
        example = self.code + "\nresult = check(" + ", ".join(args) + ")\nresult"
        if self.window_days is not None:
            example += "\n# UTC deadlines: result.required_through, result.earliest_review_at"
        return example + "\n# Compare releases with before.compare(after).T"

    def __repr__(self):
        return self._example()

    def _repr_html_(self):
        return Card("Reusable pandas check", "Run on the current delivery",
                    "Use an ID column or a named index. Supply an independent schedule.",
                    "Replace placeholders for this version. Missing requirements block the check.",
                    self._example())._repr_html_()

    def _evidence(self, evidence):
        if evidence is None:
            evidence = {}
        if not isinstance(evidence, Mapping) or set(evidence).difference(self.required):
            raise ValueError("Pass only declared requirement names in the evidence mapping.")
        states = {}
        for name in self.required:
            flag = evidence[name] if name in evidence else None
            if flag is None or flag is pd.NA:
                states[name] = None
            elif isinstance(flag, (bool, np.bool_)):
                states[name] = bool(flag)
            else:
                raise ValueError(f"Supply a boolean for {name!r}, or None if unknown.")
        return states

    def __call__(self, data, assignments, *, as_of=None, complete_through=None, evidence=None):
        """Check the supplied frame and log now. Inspect .passed, .blockers and .table.

        Timed rules require both current cutoffs. Pass evidence as a mapping
        of declared names to booleans independently checked for this version.
        A missing requirement, None, pd.NA or False blocks the result.

            result = check(df, schedule, as_of=row.extracted, complete_through=row.through,
                           evidence={"owner_signoff": row.owner_signoff == "signed",
                                     "finance": row.finance == "approved"})
            result.required_through, result.earliest_review_at  # UTC cutoffs
            before.compare(result).T  # One row per version of the same check
        """
        from .frames import audit_roster
        from .notebook import check_delivery

        if not isinstance(data, pd.DataFrame) or not isinstance(assignments, (pd.Series, pd.DataFrame)):
            raise TypeError("Supply the current pandas frame and independent assignment log.")
        flags = self._evidence(evidence)
        keys = dict(unit=self.unit, treatment=self.treatment, assigned_treatment=self.assigned_treatment)
        if self.window_days is None:
            if as_of is not None or complete_through is not None:
                raise ValueError("Add window_days and lag_days before supplying time cutoffs.")
            audit = audit_roster(data, assignments, **keys)
        else:
            if as_of is None or complete_through is None or not isinstance(assignments, pd.DataFrame):
                raise ValueError("Supply a DataFrame with assigned_at and fresh as_of and complete_through cutoffs.")
            audit = check_delivery(data, assignments, **keys, window_days=self.window_days,
                                   lag_days=self.lag_days, as_of=as_of, complete_through=complete_through)
        return CheckResult(self, audit, flags)

    def _metric_name(self, metric):
        name = _name(metric)
        if name in (self.unit, self.treatment):
            raise ValueError(f"Choose a metric distinct from the ID and treatment columns, got {name!r}.")
        return name

    def guard(self, data, assignments, *, metric=None, **options):
        """Check the live inputs before aggregation. Return the frame unchanged or raise ValueError.

            df.pipe(check.guard, schedule, metric="net_cents").groupby("arm")["net_cents"].sum()

        By default this checks the roster and configured timing and evidence only.
        Set metric to require a complete, finite integer or floating-point column.
        Verify its meaning and the downstream calculation separately.
        """
        result = self(data, assignments, **options)
        if not result.passed:
            raise ValueError("Stop before aggregation. " + " · ".join(result.reasons))
        if metric is not None:
            _metric_values(data, self._metric_name(metric))
        return data


def checks(*, unit, treatment, assigned_treatment=None, window_days=None, lag_days=None, required=()):
    """Define reusable rules for frames with one row per assigned ID.

    The ID may be a column or a named index. Supply the log on every call.
    Name its assignment column with assigned_treatment if it differs.
    Both time settings are optional together, in elapsed 24-hour days.

        check = ds.checks(unit="shop", treatment="arm", assigned_treatment="offer")
        result = check(df, schedule)
        print(result)  # Compact counts by original arm
        result.passed, result.blockers, result.roster
        result.unexpected_count  # Integer, e.g. 1 for one unassigned ID
        df.pipe(check.guard, schedule, metric="cents")  # Also require complete, finite amounts
        timed = check.replace(window_days=7, lag_days=2, required="owner_signoff")
        result = timed(df, schedule, as_of=now, complete_through=cutoff,
                       evidence={"owner_signoff": signed})
        result.timing  # Open, source only, delay only, both, covered
        result.required_through, result.earliest_review_at  # UTC cutoffs
        release = check.replace(required=("owner_signoff", "finance"))
        current = release(df, schedule, evidence={"owner_signoff": True, "finance": False})
        current.blockers  # ("finance",) if the roster is correct
        result.explain()  # Scope, calculations and policy
        print(result.checks)  # Definition and call with placeholders for the current version
        past = ds.open_checks("previous.ipynb")  # Inspect definitions without running the notebook
        check.save("daily.json")  # Optional settings file for computed definitions
        weekly = check.review(approvals={"owner": "signed"}, sum_by_arm="cents")
        weekly.save("review.md")  # A complete dashboard review for ds.open_review

    Use actual booleans for independently verified requirements. A passing
    check covers only the configured rules. No outcome or signature is verified.
    """
    return PandasChecks(unit=unit, treatment=treatment, assigned_treatment=assigned_treatment,
                        window_days=window_days, lag_days=lag_days, required=required)


def _counts_html(counts):
    """Keep the two original arms side by side even in a narrow notebook output."""
    def table(title, labels):
        columns = "".join(f'<th scope="col" style="padding:6px">{escape(str(arm))}</th>' for arm in counts.index)
        body = []
        for field, label in labels.items():
            cells = "".join(f'<td style="padding:4px 6px">{n:,}</td>' for n in counts[field])
            body.append(f'<tr><th scope="row" style="text-align:left;padding:4px 6px">{label}</th>{cells}</tr>')
        return ('<div style="flex:1 1 285px;min-width:0;overflow:auto">'
                '<table style="width:100%;font-size:13px;text-align:right;border-collapse:collapse">'
                f'<caption style="text-align:left;font-weight:bold;padding:6px">{title}</caption>'
                '<thead><tr style="background:#edf4f2"><th scope="col" style="text-align:left;padding:6px">'
                f'Count</th>{columns}</tr></thead><tbody>{"".join(body)}</tbody></table></div>')

    parts = []
    if "affected" in counts:
        parts.append(table("Roster by assigned arm", dict(
            assigned="Assigned", missing="Missing", repeated="Repeated", wrong_arm="Wrong arm",
            overlap="Repeated and wrong", affected="Affected IDs")))
    if "covered" in counts:
        parts.append(table("Follow-up by assigned arm", dict(
            assigned="Assigned", open="Window open", source_only="Waiting for source",
            lag_only="Waiting for delay", both="Waiting for both", covered="Covered")))
    return ('<section style="display:flex;flex-wrap:wrap;gap:14px;color:#153541;background:white;'
            'padding:8px;border-radius:12px;font:14px/1.5 system-ui;overflow-wrap:break-word">'
            + "".join(parts) + "</section>")


class CheckResult:
    """Snapshot of the rules and aggregate checks. Run the rules again after any input changes."""

    def __init__(self, rules, audit, flags):
        self._rules = rules
        self._audit = audit
        self._flags = flags
        counts = self.table
        issues = {}
        if "affected" not in counts:
            issues["unreadable"] = "Assignment counts unavailable"
        for key, label in _REASONS.items():
            n = self.unexpected_units if key == "unexpected" else counts[key].sum() if key in counts else 0
            if n:
                issues[key] = f"{n:,} {label}"
        verified = audit.matches if rules.window_days is None else audit["status"] == "covered"
        if not verified and not issues:
            issues["unreadable"] = "Could not verify the delivery"
        for name, value in flags.items():
            if value is not True:
                issues[name] = name + (" missing" if value is None else " failed")
        self._issues = issues

    def __bool__(self):
        raise ValueError("Use result.passed explicitly, or check.guard for live data.")

    @property
    def checks(self):
        """The reusable definition only. Supply fresh inputs on every run."""
        return self._rules

    @property
    def code(self):
        return self.checks.code

    @property
    def passed(self):
        return not self._issues

    @property
    def blockers(self):
        """Names of all unmet checks. Use .reasons for counts and descriptions."""
        return tuple(self._issues)

    @property
    def reasons(self):
        return tuple(self._issues.values())

    @property
    def table(self):
        return self._audit.table

    @property
    def roster(self):
        table = self.table
        return table[list(_ROSTER)] if "affected" in table else None

    @property
    def timing(self):
        return self._audit.timing if self.checks.window_days is not None else None

    @property
    def unexpected_count(self):
        """Distinct IDs outside the schedule, or None if the roster is unreadable."""
        return self._audit.unexpected_units

    unexpected_units = unexpected_count

    @property
    def required_through(self):
        return getattr(self._audit, "required_through", None)

    @property
    def earliest_review_at(self):
        return getattr(self._audit, "earliest_review_at", None)

    def explain(self):
        """Fresh pandas table of rules, arithmetic and independently supplied flags."""
        rows = [(f"required.{k}", v, "Caller must supply True for this version") for k, v in self._flags.items()]
        rows.append(("passed", self.passed, "Requires every configured rule. Outcome values are unchecked."))
        return pd.concat([self._audit.explain(), inspection._table(rows)])

    def compare(self, later):
        """Show aggregate checks side by side for two versions with the same rules.

            before.compare(after).loc[["passed", "affected", "blockers"]].T

        Confirm that both used the intended independent log. This compares
        counts and declared flags. Equal totals cannot prove individual matches.
        """
        if not isinstance(later, CheckResult) or self.checks != later.checks:
            raise ValueError("Compare results from the same check definition. Rerun both with the intended rules.")

        return pd.DataFrame({"before": self._comparison_column(), "after": later._comparison_column()}, dtype=object)

    def _comparison_column(self):
        counts = self.table
        out = {"passed": self.passed, "blockers": self.blockers,
               **{f"required.{k}": v for k, v in self._flags.items()},
               "assigned": self._audit["assigned"], "rows": self._audit["rows"],
               "unexpected": self.unexpected_count}
        for key in (*_ROSTER[1:], "open", "source_only", "lag_only", "both", "covered"):
            if key in counts:
                out[key] = int(counts[key].sum())
            elif key in _ROSTER:
                out[key] = None
        if self.checks.window_days is not None:
            for key in ("as_of", "complete_through", "required_through", "earliest_review_at"):
                out[key] = self._audit[key]
        return out

    def _summary(self):
        title = "Checks passed" if self.passed else "Hold · " + " · ".join(self.reasons)
        outside = self.unexpected_units
        detail = (f"{self._audit['assigned']:,} assigned · {self._audit['rows']:,} rows · "
                  f"{'Unknown' if outside is None else outside} unexpected IDs · Metric unchecked")
        for key, value in self._flags.items():
            if value is True:
                detail += f" · {key} met"
        if self.checks.window_days is None:
            action = ("Timing unchecked. Use check.replace(window_days=days, lag_days=lag) "
                      "with fresh as_of and complete_through.")
        else:
            action = f"Coverage required through {self.required_through}. Earliest extract {self.earliest_review_at}."
        return title, detail, action

    def __repr__(self):
        title, detail, action = self._summary()
        parts = [title, detail]
        for table in (self.roster, self.timing):
            if table is not None:
                parts.append(table.to_string())
        parts.extend([action, 'Add metric="cents" to check.guard(...) to require complete, finite amounts.',
                      "Use result.explain() for rules or result.compare(later) for changes.",
                      'In a new notebook use past = ds.open_checks("previous.ipynb") and inspect past before past.use()'])
        return "\n".join(parts)

    def _repr_html_(self):
        title, detail, action = self._summary()
        card = Card("Pandas · configured checks", title, detail,
                    action + ' Verify source approvals independently. Add metric="cents" to check.guard(...) '
                    'to require complete, finite amounts.',
                    caution=not self.passed)
        table = _counts_html(self.table)
        example = ('<details style="padding:10px 14px;overflow-wrap:anywhere"><summary>Compare two versions</summary>'
                   '<p>Run the same rule with fresh inputs for each file. Check both against the intended log.</p>'
                   '<code>before.compare(after).loc[["passed", "affected", "blockers"]].T</code>'
                   '<p>Use <code>before.compare(after)</code> for approvals, counts and deadlines. '
                   'Matching counts alone cannot establish that the same IDs changed.</p></details>'
                   '<details style="padding:10px 14px"><summary>Reuse in another notebook</summary>'
                   '<p>To keep the version loop, approvals and calculation together, use '
                   '<code>check.review(...).save("review.md")</code> and reopen with '
                   '<code>ds.open_review("review.md")</code>.</p>'
                   '<p>Save your notebook. In a new one, run <code>past = ds.open_checks("previous.ipynb")</code> '
                   'and display <code>past</code>. For computed or imported rules, save '
                   '<code>result.checks.save("rules.json")</code> or copy these settings. Supply fresh inputs.</p>'
                   '<pre style="white-space:pre-wrap;overflow-wrap:anywhere"><code>'
                   + escape(self.checks._example()) + '</code></pre></details>')
        return card._repr_html_() + table + example + inspection.details(self.explain())
