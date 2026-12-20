"""Show both optional calls next to the inherited pandas cells, preserving the initial tasks."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json

from .prepare import SEATS, prepare, manifest

EXTRA = {"S"+seat[1:]: case for seat, case in SEATS.items()}
EXAMPLES = {
    "join": {
        "wb": 'df.pipe(ds.audit_roster, log, unit="store", treatment="arm", assigned_treatment="offer")  # ds.require_roster to stop',
        "py": 'df.pipe(team.audit, log, key="store", arm="arm", assigned="offer")  # team.guard to stop',
    },
    "refresh": {
        "wb": 'ds.check_delivery(df, log, unit="store", treatment="arm", assigned_treatment="offer", window_days=w, lag_days=d, as_of=t, complete_through=c)',
        "py": 'team.delivery(df, log, key="store", arm="arm", assigned="offer", days=w, delay=d, now=t, through=c)',
    },
    "retention": {
        "wb": 'ds.save_snapshot(df, log, unit="store", treatment="arm", assigned_treatment="offer", outcome=col, record=path)\n# ds.verify_snapshot(new, log, record=path)',
        "py": 'team.save(df, log, path, key="store", arm="arm", assigned="offer", value=col)\n# team.compare(new, log, path)',
    },
}


def repeat(root, seat):
    task, _, first = EXTRA[seat]
    prepare(root, "P"+seat[1:])
    other = "py" if first == "wb" else "wb"
    with (root/"starter.py").open("a") as out:
        out.write("\n# Optional examples for the next cells\n")
        for toolkit in (first, other):
            out.write("# "+EXAMPLES[task][toolkit]+"\n")
    return manifest(root)


def inventory():
    with TemporaryDirectory() as tmp:
        return {seat: repeat(Path(tmp)/seat, seat) for seat in EXTRA}


if __name__ == "__main__":
    print(json.dumps(inventory(), sort_keys=True, indent=2))
