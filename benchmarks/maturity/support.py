"""Shared starting point. The facilitator pins the incoming packet and prior aggregate state."""
from hashlib import sha256
import json
from pathlib import Path

import pandas as pd


def fingerprint(obj):
    return sha256(json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def read(path):
    return pd.read_csv(path, dtype="string", keep_default_na=False)


def load():
    pins = json.loads(Path("pins.json").read_text())
    for name, digest in pins.items():
        if sha256(Path(name).read_bytes()).hexdigest() != digest:
            raise ValueError("Restore the pinned inputs")
    previous = json.loads(Path("previous.json").read_text()) if "previous.json" in pins else None
    log = read("roster.csv")
    plan = json.loads(Path("plan.json").read_text())
    enrolled = dict(zip(log.account, log.arm))
    if len(enrolled) != len(log) or len(log) != plan["protocol"]["expected_units"]:
        raise ValueError("Invalid roster")
    deliveries = []
    for item in json.loads(Path("schedule.json").read_text()):
        frame = read(item["file"])
        if len(frame) != len(log) or dict(zip(frame.account, frame.arm)) != enrolled:
            raise ValueError("Invalid delivery roster")
        deliveries.append((item["file"], item["as_of"], item["complete_through"], frame))
    return log, plan, previous, deliveries
