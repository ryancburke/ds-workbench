"""An equivalent portable Markdown guide for the independent team implementation."""
from dataclasses import asdict
import json
from pathlib import Path

import pandas as pd

if __package__:
    from .team import Review as Base, load as read_json
else:
    from _team_json import Review as Base, load as read_json

GUIDE = """# Dashboard review · Team Python

Open this file directly in Python. No previous notebook or data is needed.
Check the settings below against the new request. Adjust the example names and rules.
A new approval adds to the old ones. Use None for both durations only if timing was verified separately.

```python
import team
prior = team.open_review("review.md")
review = prior.replace(unit="site", sum_by_arm="value", window_days=4, lag_days=1,
                       approvals={"legal": "ok"})
print(review.changes_from(prior).to_string())
```

Supply a mapping of file names to DataFrames, an independent schedule and a fresh register
indexed by version. Choose the authorized file explicitly. No fallback to a passing file.

```python
# Set candidate to the authorized version name before running.
result = review(versions, schedule, records, current=candidate)
print(result["table"].to_string())
print(result["by_arm"].to_string())
if result["passed"]:
    print(result["totals"])
else:
    print(result["blockers"])
```

Verify the metric and approvals independently. Only the settings travel.
Use the actual filename if renamed. Save edits from Python under a new name.

## Saved settings

```json
"""


class Review(Base):
    def changes_from(self, previous):
        """Show changes including additions to the approval register."""
        def values(review):
            fields = asdict(review)
            required = fields.pop("approvals")
            return fields | {f"approval.{key}": status for key, status in required.items()}
        old, new = values(previous), values(self)
        rows = {k: {"before": old.get(k), "after": new.get(k),
                    "change": "added" if k not in old else "removed" if k not in new else "changed"}
                for k in sorted(old.keys() | new.keys()) if old.get(k) != new.get(k)}
        return pd.DataFrame.from_dict(rows, orient="index")

    def save(self, path):
        target = Path(path)
        if target.suffix != ".md":
            return super().save(path)
        payload = GUIDE.encode() + self._bytes() + b"```\n"
        try:
            with target.open("xb") as fp:
                fp.write(payload)
        except FileExistsError:
            if target.is_symlink() or target.read_bytes() != payload:
                raise
        return target


def load(path, *, expected_sha256=None):
    """Load a readable policy and settings. The example is never executed."""
    path = Path(path)
    if path.suffix != ".md":
        return Review(**asdict(read_json(path, expected_sha256=expected_sha256)))
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 1024**2:
        raise ValueError("Check file.")
    source = path.read_text()
    data = json.loads(source.removeprefix(GUIDE).removesuffix("```\n"))
    if data.pop("team_review") != 1:
        raise ValueError("Check format.")
    plan = Review(**data)
    if GUIDE + plan._bytes().decode() + "```\n" != source:
        raise ValueError("Check the original definition.")
    if expected_sha256 is not None and plan.sha256 != expected_sha256:
        raise ValueError("Check policy digest.")
    return plan


open_review = load
