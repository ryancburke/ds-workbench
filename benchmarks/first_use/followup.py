"""Repeat all twelve inputs byte for byte, including the first build's reports."""
import json
from shutil import copyfile

from .prepare import HERE, SEATS, commitment, manifest

EXTRA = {"R"+seat[1:]: values for seat, values in SEATS.items()}


def repeat(original, output):
    inputs = json.loads((HERE/"inputs.json").read_bytes())
    if commitment(inputs) != "cfd7fd4086c1f0627cc63010969c6d6eead1f5ba121820eb5ae2175b15649761":
        raise ValueError("Restore the original manifests.")
    jobs = {}
    for key, issued in inputs.items():
        seat = "R"+key[1:]
        root = output/seat
        root.mkdir(parents=True)
        for folder in ("out", "vault"):
            (root/folder).mkdir()
        for name in issued:
            (root/name).parent.mkdir(exist_ok=True, parents=True)
            copyfile(original/key/name, root/name)
        jobs[seat] = manifest(root)
        if jobs[seat] != issued:
            raise ValueError("Changed inputs for "+seat)
    return jobs
