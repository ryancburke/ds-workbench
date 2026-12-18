"""Create a single synthetic working directory, with no scoring code or other submissions."""
import argparse
from pathlib import Path
import json

from .cases import HERE, INHERITS, SEATS, issue, manifest

GUIDES = ("EXPERIMENTS", "FOLLOW_UP", "REVISIONS", "RESOLUTION", "EVIDENCE", "FRESHNESS")


def prepare(root, seat, filed=None):
    if (seat in INHERITS) != (filed is not None):
        raise ValueError("Provide the original filed work for each successor only.")
    issue(root, seat, filed)
    if SEATS[seat][1] == "Workbench":
        dest = root/"reference"
        dest.mkdir()
        for guide in GUIDES:
            name = guide+".md"
            (dest/name).write_bytes((HERE.parents[1]/"docs"/name).read_bytes())
    return manifest(root)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("seat", choices=SEATS)
    cli.add_argument("destination", type=Path)
    cli.add_argument("--filed", type=Path)
    args = cli.parse_args()
    print(json.dumps(prepare(args.destination, args.seat, args.filed), indent=2))
