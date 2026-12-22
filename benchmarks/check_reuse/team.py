"""Operations' pandas checks for two text-labeled arms. Use a named key index or column.

    check = rules(key="shop", arm="arm", assigned="offer", required="owner_signoff")
    r = check(frame, ledger, evidence={"owner_signoff": signed})
    r["passed"], r["table"], r["unexpected"], r["blockers"]
    timed = check.replace(key="outlet", days=5, delay=1)
    r = timed(frame, ledger, now=extract, through=cutoff, evidence={"owner_signoff": signed})
    r["required_through"], r["earliest"]

External flags are analyst assertions for the current version. Never verifies outcomes.
"""
from collections.abc import Mapping
from dataclasses import dataclass, replace

import numpy as np
import pandas as pd

if __package__:
    from benchmarks.notebook_return import ops
else:
    import ops


@dataclass(frozen=True, kw_only=True)
class rules:
    """Check each frame with the current ledger and booleans for required names.

    Set days and delay together for timing. Then supply now and through on each call.
    Counts by assigned arm in table include overlap and distinct affected. unexpected
    counts IDs outside the ledger. Only passed combines all rules. See help(team).
    """

    key: str
    arm: str
    assigned: str | None = None
    days: int | None = None
    delay: int | None = None
    required: tuple = ()

    def __post_init__(self):
        if self.days is not None or self.delay is not None:
            if type(self.days) is not int or type(self.delay) is not int or self.days < 1 or self.delay < 0:
                raise ValueError("Check window and delay in days.")
        keys = (self.required,) if isinstance(self.required, str) else tuple(self.required)
        if len(set(keys)) != len(keys) or any(not isinstance(k, str) or not k.strip() for k in keys):
            raise ValueError("Use unique requirement names.")
        object.__setattr__(self, "required", keys)

    def replace(self, **updates):
        """Adapt only changed parameters, e.g. check.replace(key="outlet", days=5, delay=1)."""
        return replace(self, **updates)

    def assess(self, frame, ledger, *, now=None, through=None, evidence=None):
        """Return roster and timing details plus passed, blockers and per-version evidence."""
        evidence = {} if evidence is None else evidence
        if not isinstance(evidence, Mapping) or set(evidence).difference(self.required):
            raise ValueError("Check evidence keys.")
        missing = []
        for name in self.required:
            v = evidence.get(name)
            if v is None or v is pd.NA:
                missing.append(name)
            elif not isinstance(v, (bool, np.bool_)):
                raise ValueError("Evidence must be Boolean or unknown.")
            elif not v:
                missing.append(name)
        cols = dict(key=self.key, arm=self.arm, assigned=self.assigned)
        if self.days is None:
            if now is not None or through is not None:
                raise ValueError("Set days and delay first.")
            result = ops.reconcile(frame, ledger, **cols)
        else:
            if now is None or through is None:
                raise ValueError("Supply both cutoffs.")
            result = ops.readiness(frame, ledger, **cols, days=self.days, delay=self.delay,
                                   now=now, through=through)
        bad = [k for k in ("missing", "repeated", "wrong_arm", "open", "source_only", "lag_only", "both")
               if k in result["table"] and result["table"][k].sum()]
        if result["unexpected"]:
            bad.append("unexpected")
        return dict(result, evidence=dict(evidence), blockers=tuple(bad + missing),
                    passed=bool(result.get("ready", result["ok"]) and not missing))

    __call__ = assess

    def guard(self, frame, ledger, **options):
        """Use frame.pipe(check.guard, ledger, ...) to stop on a blocker."""
        result = self(frame, ledger, **options)
        if not result["passed"]:
            raise ValueError(result["blockers"])
        return frame
