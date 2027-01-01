"""Operations' standalone pandas release reviews. Inputs use text labels and integer cents.

    weekly = team.open_review("team.json")
    weekly = weekly.replace(unit="outlet", window_days=5, lag_days=1, approvals={"finance": "approved"})
    r = weekly(versions, schedule, records, current="latest")
    r["table"], r["by_arm"], r["passed"], r["totals"]
    weekly.save("carry.json")

The table includes all deadlines, blockers and approval flags. Provide fresh version-indexed
records with extracted and through columns for timed rules. Additional approvals extend the policy.
"""
from dataclasses import asdict, dataclass, replace
import hashlib
import json
from pathlib import Path

import pandas as pd

if __package__:
    from benchmarks.check_reuse.team import rules
else:
    from team_rules import rules


def _sum(frame, key, arm):
    values = frame[key]
    if not pd.api.types.is_integer_dtype(values.dtype) or values.isna().any():
        raise ValueError("Check the integer metric.")
    return {k: sum(map(int, series)) for k, series in values.groupby(frame[arm], observed=True)}


@dataclass(frozen=True)
class Review:
    unit: str
    treatment: str
    assigned_treatment: str
    window_days: int | None
    lag_days: int | None
    approvals: dict
    sum_by_arm: str

    def __post_init__(self):
        if not isinstance(self.approvals, dict):
            raise ValueError("Map approvals to their accepted strings.")
        names = [self.unit, self.treatment, self.assigned_treatment, self.sum_by_arm,
                 *self.approvals, *self.approvals.values()]
        if any(not isinstance(s, str) or not s.strip() or s.strip() != s for s in names):
            raise ValueError("Use exact nonempty names and statuses.")
        if len({self.unit, self.treatment, self.sum_by_arm}) < 3 or self.assigned_treatment == self.unit:
            raise ValueError("Supply separate columns for ID, arm and metric.")
        self._checks()

    def _checks(self):
        return rules(key=self.unit, arm=self.treatment, assigned=self.assigned_treatment,
                     days=self.window_days, delay=self.lag_days, required=tuple(self.approvals))

    def replace(self, *, approvals=None, **changes):
        """Keep unmentioned settings and approvals. Use None for both durations to turn timing off."""
        return replace(self, approvals=self.approvals | (approvals or {}), **changes)

    def _bytes(self):
        return (json.dumps({"team_review": 1, **asdict(self)}, indent=2, sort_keys=True) + "\n").encode()

    @property
    def sha256(self):
        return hashlib.sha256(self._bytes()).hexdigest()

    def save(self, path):
        data = self._bytes()
        path = Path(path)
        try:
            with path.open("xb") as fp:
                fp.write(data)
        except FileExistsError:
            if path.is_symlink() or path.read_bytes() != data:
                raise
        return path

    def run(self, versions, schedule, records, *, current):
        """Check each file. Return passed, blockers, totals, table, by_arm and individual checks."""
        if (current not in versions or not records.columns.is_unique or not records.index.is_unique
                or set(records.index) != set(versions)):
            raise ValueError("Choose one file and match each version to one record.")
        check = self._checks()
        reports, summary = {}, {}
        for name, frame in versions.items():
            row = records.loc[name]
            flags = {k: isinstance(row[k], str) and row[k] == v for k, v in self.approvals.items()}
            times = {} if self.window_days is None else dict(now=row.extracted, through=row.through)
            r = reports[name] = check(frame, schedule, evidence=flags, **times)
            summary[name] = dict(passed=r["passed"], blockers=r["blockers"], unexpected=r["unexpected"],
                                 affected=int(r["table"].affected.sum()), **flags)
            if times:
                summary[name].update(required_through=r["required_through"], earliest_review_at=r["earliest"])
        selected = reports[current]
        totals = _sum(versions[current], self.sum_by_arm, self.treatment) if selected["passed"] else None
        return dict(passed=selected["passed"], blockers=selected["blockers"], totals=totals, checks=reports,
                    table=pd.DataFrame.from_dict(summary, orient="index"),
                    by_arm=pd.concat({k: r["table"] for k, r in reports.items()}, names=["version", "arm"]))

    __call__ = run


def load(path, *, expected_sha256=None):
    """Reload a portable review. Optionally compare its digest with an independent record."""
    def unique(pairs):
        if len(pairs) != len(dict(pairs)):
            raise ValueError("Duplicate key.")
        return dict(pairs)
    path = Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 1024**2:
        raise ValueError("Check policy file.")
    data = json.loads(path.read_bytes(), object_pairs_hook=unique)
    if data.pop("team_review") != 1:
        raise ValueError("Unrecognized format.")
    plan = Review(**data)
    if expected_sha256 is not None and plan.sha256 != expected_sha256:
        raise ValueError("Policy changed.")
    return plan


open_review = load
