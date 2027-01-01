"""Portable, declarative dashboard reviews. Each call checks fresh versions and records."""
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from hashlib import sha256
import json
import math
from pathlib import Path

import pandas as pd
from pandas.api.types import is_integer_dtype, is_scalar

from ._review_io import _decode_json
from .notebook_view import Card
from .pandas_checks import PandasChecks, _metric_values, _name

_SCHEMA = "ds-workbench.pandas-review.v1"
_LIMIT = 1024 * 1024
# Fixed v1 envelope. The loader reads only the settings block and never executes the example.
_GUIDE = """# Dashboard review · DS Workbench

Open this file directly in Python. No previous notebook or data is needed.
Check the settings below against the new request. Adjust the example names and rules.
A new approval adds to the old ones. Use None for both durations only if timing was verified separately.

```python
import ds_workbench as ds
prior = ds.open_review("review.md")
review = prior.replace(unit="site", sum_by_arm="value", window_days=4, lag_days=1,
                       approvals={"legal": "ok"})
print(review.changes_from(prior).to_string())
```

Supply a mapping of file names to DataFrames, an independent schedule and a fresh register
indexed by version. Choose the authorized file explicitly. No fallback to a passing file.

```python
# Set candidate to the authorized version name before running.
result = review(versions, schedule, records, current=candidate)
print(result.table.to_string())
print(result.by_arm.to_string())
if result.passed:
    print(result.totals)
else:
    print(result.blockers)
```

Verify the metric and approvals independently. Only the settings travel.
Use the actual filename if renamed. Save edits from Python under a new name.

## Saved settings

```json
"""
_END = "```\n"


def _approvals(values):
    if values is None:
        return {}
    if not isinstance(values, Mapping):
        raise ValueError('Pass approval columns and exact accepted strings, e.g. approvals={"owner": "signed"}.')
    return {_name(key): _name(value) for key, value in values.items()}


def _observed_status(value):
    """Keep the text seen at review time, never an arbitrary object from the source register."""
    if isinstance(value, str):
        return str(value)
    if is_scalar(value) and pd.isna(value):
        return None
    return "<non-text status>"


def _show_status(value):
    """Keep empty and padded responses distinct from missing evidence."""
    return "missing" if value is None else repr(value)


def make_review(check, approvals, sum_by_arm, extracted, through):
    values = _approvals(approvals)
    extra = [key for key in values if key not in check.required]
    return DashboardReview(check.replace(also_require=extra), tuple(values.items()), sum_by_arm, extracted, through)


@dataclass(frozen=True, repr=False)
class DashboardReview:
    """Reusable rules only. Save this definition once and use current records on every call."""

    checks: PandasChecks
    _pairs: tuple
    sum_by_arm: str | None
    extracted: str
    through: str

    def __post_init__(self):
        if not isinstance(self.checks, PandasChecks):
            raise ValueError("Supply a pandas check definition.")
        values = _approvals(dict(self._pairs))
        names = self.checks.required
        if set(names) != set(values) or len(self._pairs) != len(names):
            raise ValueError(f"Supply an exact approval status for each required column {names!r}.")
        object.__setattr__(self, "_pairs", tuple((key, values[key]) for key in names))
        if self.sum_by_arm is not None:
            self.checks._metric_name(self.sum_by_arm)
        columns = {_name(self.extracted), _name(self.through), *names}
        if self.checks.window_days is not None and len(columns) != len(names) + 2:
            raise ValueError("Use separate columns for extraction, coverage and approvals.")

    @property
    def approvals(self):
        """Column names and exact accepted text. No recorded decisions."""
        return dict(self._pairs)

    def replace(self, *, approvals=None, **changes):
        """Return a new definition. Keep earlier approvals and add or update named statuses.

            weekly.replace(unit="site", window_days=5, lag_days=1, approvals={"risk": "clear"})
            weekly.replace(sum_by_arm="net_cents", extracted="exported_at")

        Use window_days=None and lag_days=None together if timing was confirmed separately.
        To drop an approval, create and review a new definition explicitly.
        """
        if {"required", "also_require", "checks", "_pairs"} & changes.keys():
            raise ValueError("Use approvals to add or update names. Create a new review to remove a requirement.")
        settings = {k: changes.pop(k, getattr(self, k)) for k in ("sum_by_arm", "extracted", "through")}
        return make_review(self.checks.replace(**changes), self.approvals | _approvals(approvals), **settings)

    def changes_from(self, previous):
        """Show only changed settings, including new or dropped approvals, before running a review."""
        if not isinstance(previous, DashboardReview):
            raise TypeError("Compare two dashboard review definitions.")

        def fields(review):
            keys = asdict(review.checks)
            keys.pop("required")
            keys.update(sum_by_arm=review.sum_by_arm, extracted=review.extracted, through=review.through)
            keys.update({"approval." + key: value for key, value in review._pairs})
            return keys

        old, new = fields(previous), fields(self)
        rows = [(k, "added" if k not in old else "removed" if k not in new else "changed",
                 old.get(k), new.get(k)) for k in old | new if old.get(k) != new.get(k)]
        return pd.DataFrame(rows, columns=["setting", "change", "before", "after"], dtype=object).set_index("setting")

    def _bytes(self):
        obj = dict(schema=_SCHEMA, checks=asdict(self.checks), approvals=self.approvals,
                   sum_by_arm=self.sum_by_arm, extracted=self.extracted, through=self.through)
        return (json.dumps(obj, indent=2, sort_keys=True) + "\n").encode()

    @property
    def sha256(self):
        """Digest of these canonical settings. Obtain the expected digest independently."""
        return sha256(self._bytes()).hexdigest()

    def save(self, path):
        """Save review.md with a starter example or JSON for settings alone. No input rows or results."""
        from .notebook import _publish

        path = Path(path)
        data = self._bytes()
        if path.suffix.lower() == ".md":
            data = _GUIDE.encode() + data + _END.encode()
        if path.suffix.lower() not in {".json", ".md"} or len(data) > _LIMIT:
            raise ValueError("Use a .md or .json file up to 1 MiB.")
        _publish(path, data)
        return path

    def __call__(self, versions, schedule, records, *, current):
        """Check every frame against the same log and its own row in the version-indexed register.

            report = weekly({"draft": draft, "latest": latest}, schedule, records, current="latest")
            report.table       # Rule results and metric status by file
            report.approvals   # Required and observed text for each approval
            report.by_arm      # Full counts by file and original assignment
            report.totals      # Selected version only, None on hold or if no sum requested
            report["draft"]    # Inspect any individual check

        No fallback to a different file. Verify record provenance and measurement separately.
        """
        if not isinstance(versions, Mapping) or not versions:
            raise ValueError('Pass a mapping of version names to frames, e.g. {"latest": latest}.')
        files = {_name(key): frame for key, frame in versions.items()}
        current = _name(current)
        if current not in files:
            raise ValueError("Choose current from the supplied version names.")
        if (not isinstance(records, pd.DataFrame) or records.index.nlevels != 1
                or not records.index.is_unique or records.columns.nlevels != 1 or not records.columns.is_unique
                or not all(isinstance(k, str) for k in records.index) or set(records.index) != files.keys()):
            raise ValueError("Index records by version. Supply one row per file, no other versions and unique columns.")
        timed = self.checks.window_days is not None
        needed = list(self.checks.required) + ([self.extracted, self.through] if timed else [])
        missing = [k for k in needed if k not in records]
        if missing:
            raise ValueError(f"Missing record columns {missing!r}. Check the register or update the review mapping.")
        results, approvals = {}, []
        for name, frame in files.items():
            times = {}
            if timed:
                times = dict(as_of=records.at[name, self.extracted], complete_through=records.at[name, self.through])
            flags = {}
            for key, accepted in self._pairs:
                status = records.at[name, key]
                flags[key] = isinstance(status, str) and status == accepted
                approvals.append((name, key, accepted, _observed_status(status), flags[key]))
            try:
                results[name] = self.checks(frame, schedule, evidence=flags, **times)
            except (TypeError, ValueError) as exc:
                raise ValueError(f"Cannot review {name!r}. {exc}") from exc
        totals = None
        if results[current].passed and self.sum_by_arm is not None:
            totals = _totals(files[current], self.checks.treatment, self.sum_by_arm)
        return ReviewResult(self, current, results, totals, tuple(approvals))

    def _card(self):
        c = self.checks
        labels = f"ID {c.unit} · {c.treatment} matched to {c.assigned_treatment or c.treatment}"
        timing = ("Timing off" if c.window_days is None else
                  f"{c.window_days}d + {c.lag_days}d delay · extract {self.extracted} · source {self.through}")
        approvals = ", ".join(f"{key} = {value!r}" for key, value in self._pairs) or "No approvals required"
        metric = "Checks only" if self.sum_by_arm is None else f"Sum {self.sum_by_arm} by {c.treatment} on pass"
        return Card("Reusable dashboard review", metric, labels + " · " + timing, approvals,
                    '# Index fresh records by version. Choose the current file explicitly.\n'
                    'report = weekly(versions, schedule, records, current="latest")\n'
                    'report  # Or report.table, report.approvals, report.by_arm, report.totals\n'
                    '# Add a requirement with weekly.replace(approvals={"risk": "clear"})\n'
                    '# Inspect changes with updated.changes_from(weekly)\n'
                    '# Save with weekly.save("review.md") and reload with ds.open_review("review.md")')

    def __repr__(self):
        return str(self._card())

    def _repr_html_(self):
        return self._card()._repr_html_()


def _totals(frame, arm, metric):
    values = _metric_values(frame, metric)
    integer = is_integer_dtype(values.dtype)
    totals = {}
    for label, group in values.groupby(frame[arm], observed=True, sort=False):
        if integer:
            totals[label] = sum(map(int, group))  # Avoid fixed-width overflow in integer cents.
        else:
            try:
                total = math.fsum(group)
            except (OverflowError, ValueError):
                total = math.nan
            if not math.isfinite(total):
                raise ValueError(f"Use finite values with a finite total for {metric!r}.")
            totals[label] = total
    return totals


@dataclass(frozen=True, repr=False)
class ReviewResult:
    """Snapshot of a dashboard review. Rerun after changing any inputs."""

    review: DashboardReview
    current: str
    _checks: dict
    _totals: dict | None
    _approval_rows: tuple

    def __bool__(self):
        raise ValueError("Use report.passed explicitly.")

    def __getitem__(self, version):
        return self._checks[version]

    @property
    def passed(self):
        return self[self.current].passed

    @property
    def blockers(self):
        return self[self.current].blockers

    @property
    def totals(self):
        """Sum by arm for the selected file. None if held or no calculation was requested."""
        return None if self._totals is None else self._totals.copy()

    @property
    def approvals(self):
        """Required and observed text by version and approval. Nulls become None, other types are flagged."""
        columns = ["version", "approval", "required", "observed", "matched"]
        return pd.DataFrame(self._approval_rows, columns=columns, dtype=object).set_index(["version", "approval"])

    def _display_approvals(self):
        table = self.approvals
        table["required"] = table["required"].map(repr)
        table["observed"] = table["observed"].map(_show_status)
        return table

    @property
    def details(self):
        """Rule results, metric status, counts, approval flags and UTC deadlines by version."""
        table = pd.DataFrame([r._comparison_column() for r in self._checks.values()],
                             index=pd.Index(list(self._checks), name="version"), dtype=object)
        if self.review.checks.window_days is not None:
            for field in ("required_through", "earliest_review_at", "as_of", "complete_through"):
                table[field] = pd.to_datetime(table[field], format="ISO8601", utc=True)
        table.insert(0, "selected", table.index == self.current)
        table.insert(2, "metric_status", "not requested" if self.review.sum_by_arm is None else "unchecked")
        if self._totals is not None:
            table.at[self.current, "metric_status"] = "complete"
        return table

    @property
    def table(self):
        """Passed covers roster, timing and approval rules. Only a selected, eligible sum checks a metric."""
        fields = ["selected", "passed", "metric_status", *("required." + k for k in self.review.checks.required),
                  "affected", "unexpected", "blockers"]
        if self.review.checks.window_days is not None:
            fields.extend(["required_through", "earliest_review_at"])
        return self.details[fields]

    @property
    def by_arm(self):
        return pd.concat({k: r.table for k, r in self._checks.items()}, names=["version", "arm"])

    def _headline(self):
        action = "Pass" if self.passed else "Hold"
        if not self.passed:
            unmet = {key: f"{key} requires {required!r}, observed {_show_status(observed)}"
                     for version, key, required, observed, matched in self._approval_rows
                     if version == self.current and not matched}
            current = self[self.current]
            reasons = " · ".join(unmet.get(k, reason) for k, reason in zip(current.blockers, current.reasons))
            return f"{action} · {self.current} · {reasons} · No totals"
        metric = self.review.sum_by_arm
        if metric is None:
            return f"{action} · {self.current} · Checks only"
        return f"{action} · {self.current} · {metric} by arm · " + " · ".join(
            f"{arm} {value:,}" for arm, value in self._totals.items())

    def _scope(self):
        current = self[self.current]
        timing = ("Timing unchecked." if self.review.checks.window_days is None else
                  f"Required through {current.required_through}. Earliest extract {current.earliest_review_at}.")
        return ("Passed covers the roster and configured timing and approvals. " + timing
                + " Verify the source records and metric definition independently.")

    def __repr__(self):
        lines = [self._headline(), self.table.to_string(), self._scope()]
        if self._approval_rows:
            lines.extend(["Approval evidence · report.approvals", self._display_approvals().to_string()])
        lines.append("Inspect report.by_arm or report.details. Share with report.review.save('review.md').")
        return "\n".join(lines)

    def _repr_html_(self):
        card = Card("Dashboard review", self._headline(), "Only the selected file can supply totals.",
                    self._scope(), caution=not self.passed)
        summary = self.table.drop(columns=["required_through", "earliest_review_at"], errors="ignore")
        approvals = ("<strong>Approval evidence · report.approvals</strong>"
                     + self._display_approvals().to_html(escape=True, border=0)) if self._approval_rows else ""
        return (card._repr_html_() + '<div style="overflow:auto;font:14px/1.5 system-ui">'
                + summary.to_html(escape=True, border=0)
                + approvals
                + '<details><summary>Counts by assigned arm</summary>'
                + self.by_arm.to_html(escape=True, border=0) + '</details>'
                + '<details><summary>Reuse without this notebook</summary>'
                + '<pre style="white-space:pre-wrap">report.review.save("review.md")\n'
                + 'weekly = ds.open_review("review.md")</pre>' + self.review._repr_html_()
                + '</details></div>')


def open_review(path, *, expected_sha256=None):
    """Load a dashboard definition without the old notebook. Inspect the settings before use.

        weekly = ds.open_review("review.md")  # Or a settings-only JSON file
        weekly  # Check names, approvals, timing and sum
        updated = weekly.replace(approvals={"risk": "clear"})
        updated.changes_from(weekly)  # Inspect a proposed change
        report = weekly(versions, schedule, records, current="latest")
        report.table, report.totals

    Use expected_sha256 with weekly.sha256 from a separate trusted record to pin
    settings. No old rows, cutoffs, statuses or result are recovered.
    """
    path = Path(path)
    if (path.suffix.lower() not in {".json", ".md"} or path.is_symlink() or not path.is_file()
            or path.stat().st_size > _LIMIT):
        raise ValueError("Choose a local .md or .json dashboard review file up to 1 MiB.")
    try:
        source = path.read_text(encoding="utf-8")
        if path.suffix.lower() == ".md":
            if not source.startswith(_GUIDE) or not source.endswith(_END):
                raise ValueError("Expected the unedited guide created by review.save('review.md').")
            source = source[len(_GUIDE):-len(_END)]
        data = _decode_json(source)
        settings = data.get("checks")
        if (set(data) != {"schema", "checks", "approvals", "sum_by_arm", "extracted", "through"}
                or data["schema"] != _SCHEMA or not isinstance(settings, dict)
                or set(settings) != set(PandasChecks.__dataclass_fields__)
                or not isinstance(settings["required"], list) or not isinstance(data["approvals"], dict)):
            raise ValueError("Expected a complete dashboard definition saved with weekly.save('weekly.json').")
        review = DashboardReview(PandasChecks(**settings), tuple(data["approvals"].items()),
                                 data["sum_by_arm"], data["extracted"], data["through"])
    except (RecursionError, UnicodeError, json.JSONDecodeError):
        raise ValueError("Could not read the dashboard definition. Choose a valid UTF-8 JSON file.") from None
    if path.suffix.lower() == ".md" and source.encode() != review._bytes():
        raise ValueError("Use the original generated Markdown. Edit settings in Python and save again.")
    if expected_sha256 is not None and (not isinstance(expected_sha256, str) or expected_sha256 != review.sha256):
        raise ValueError("Review settings differ from the expected SHA-256. Check the original policy.")
    return review
