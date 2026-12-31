"""Portable, declarative dashboard reviews. Each call checks fresh versions and records."""
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from hashlib import sha256
import json
import math
from pathlib import Path

import pandas as pd
from pandas.api.types import is_float_dtype, is_integer_dtype

from ._review_io import _read_json
from .notebook_view import Card
from .pandas_checks import PandasChecks, _name

_SCHEMA = "ds-workbench.pandas-review.v1"
_LIMIT = 1024 * 1024


def _approvals(values):
    if values is None:
        return {}
    if not isinstance(values, Mapping):
        raise ValueError('Pass approval columns and exact accepted strings, e.g. approvals={"owner": "signed"}.')
    return {_name(key): _name(value) for key, value in values.items()}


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
            if _name(self.sum_by_arm) in {self.checks.unit, self.checks.treatment}:
                raise ValueError("Sum a numeric column distinct from ID and treatment.")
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

    def _bytes(self):
        obj = dict(schema=_SCHEMA, checks=asdict(self.checks), approvals=self.approvals,
                   sum_by_arm=self.sum_by_arm, extracted=self.extracted, through=self.through)
        return (json.dumps(obj, indent=2, sort_keys=True) + "\n").encode()

    @property
    def sha256(self):
        """Digest of these canonical settings. Obtain the expected digest independently."""
        return sha256(self._bytes()).hexdigest()

    def save(self, path):
        """Save the complete definition to JSON. Never store frames, cutoffs, verdicts or code."""
        from .notebook import _publish

        path = Path(path)
        data = self._bytes()
        if path.suffix.lower() != ".json" or len(data) > _LIMIT:
            raise ValueError("Use a .json file up to 1 MiB.")
        _publish(path, data)
        return path

    def __call__(self, versions, schedule, records, *, current):
        """Check every frame against the same log and its own row in the version-indexed register.

            report = weekly({"draft": draft, "latest": latest}, schedule, records, current="latest")
            report.table       # Approvals and blockers by file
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
        results = {}
        for name, frame in files.items():
            times = {}
            if timed:
                times = dict(as_of=records.at[name, self.extracted], complete_through=records.at[name, self.through])
            flags = {}
            for key, accepted in self._pairs:
                status = records.at[name, key]
                flags[key] = isinstance(status, str) and status == accepted
            try:
                results[name] = self.checks(frame, schedule, evidence=flags, **times)
            except (TypeError, ValueError) as exc:
                raise ValueError(f"Cannot review {name!r}. {exc}") from exc
        totals = None
        if results[current].passed and self.sum_by_arm is not None:
            totals = _totals(files[current], self.checks.treatment, self.sum_by_arm)
        return ReviewResult(self, current, results, totals)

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
                    'report  # Or report.table, report.by_arm, report.totals\n'
                    '# Add a requirement with weekly.replace(approvals={"risk": "clear"})\n'
                    '# Save with weekly.save("weekly.json") and reload with ds.open_review("weekly.json")')

    def __repr__(self):
        return str(self._card())

    def _repr_html_(self):
        return self._card()._repr_html_()


def _totals(frame, arm, metric):
    if metric not in frame:
        raise ValueError(f"Selected file lacks {metric!r}. Check the sum_by_arm setting.")
    values = frame[metric]
    integer = is_integer_dtype(values.dtype)
    if (not integer and not is_float_dtype(values.dtype)) or values.isna().any():
        raise ValueError(f"Use a complete integer or floating-point column for {metric!r}.")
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
    def details(self):
        """All counts, approval flags and UTC deadlines by version."""
        table = pd.DataFrame([r._comparison_column() for r in self._checks.values()],
                             index=pd.Index(list(self._checks), name="version"), dtype=object)
        if self.review.checks.window_days is not None:
            for field in ("required_through", "earliest_review_at", "as_of", "complete_through"):
                table[field] = pd.to_datetime(table[field], format="ISO8601", utc=True)
        return table

    @property
    def table(self):
        """Compact status for each version. Only current is eligible to supply totals."""
        return self.details[["passed", *("required." + k for k in self.review.checks.required),
                             "affected", "unexpected", "blockers"]]

    @property
    def by_arm(self):
        return pd.concat({k: r.table for k, r in self._checks.items()}, names=["version", "arm"])

    def _headline(self):
        action = "Pass" if self.passed else "Hold"
        reasons = " · ".join(self[self.current].reasons)
        if not self.passed:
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
        return timing + " Verify the source records and metric independently."

    def __repr__(self):
        return "\n".join([self._headline(), self.table.to_string(), self._scope(),
                          "Inspect report.by_arm or report.details. Save the rules with report.review.save('weekly.json')."])

    def _repr_html_(self):
        card = Card("Dashboard review", self._headline(), "Only the selected file can supply totals.",
                    self._scope(), caution=not self.passed)
        return (card._repr_html_() + '<div style="overflow:auto;font:14px/1.5 system-ui">'
                + self.table.to_html(escape=True, border=0)
                + '<details><summary>Counts by assigned arm</summary>'
                + self.by_arm.to_html(escape=True, border=0) + '</details>'
                + '<details><summary>Reuse without this notebook</summary>'
                + '<pre style="white-space:pre-wrap">report.review.save("weekly.json")\n'
                + 'weekly = ds.open_review("weekly.json")</pre>' + self.review._repr_html_()
                + '</details></div>')


def open_review(path, *, expected_sha256=None):
    """Load a dashboard definition without the old notebook. Inspect the settings before use.

        weekly = ds.open_review("weekly.json")
        weekly  # Check names, approvals, timing and sum
        report = weekly(versions, schedule, records, current="latest")
        report.table, report.totals

    Use expected_sha256 with weekly.sha256 from a separate trusted record to pin
    settings. No old rows, cutoffs, statuses or result are recovered.
    """
    path = Path(path)
    if (path.suffix.lower() != ".json" or path.is_symlink() or not path.is_file()
            or path.stat().st_size > _LIMIT):
        raise ValueError("Choose a local .json dashboard review file up to 1 MiB.")
    try:
        data = _read_json(path)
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
    if expected_sha256 is not None and (not isinstance(expected_sha256, str) or expected_sha256 != review.sha256):
        raise ValueError("Review settings differ from the expected SHA-256. Check the original policy.")
    return review
