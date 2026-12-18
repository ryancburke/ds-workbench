"""Common packet loader and aggregate digest. No decisions or value comparisons."""
from hashlib import sha256
import json
from pathlib import Path


def digest(obj):
    return sha256(json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def read(path):
    return json.loads(Path(path).read_text())


def load():
    import pandas as pd

    for name, pin in read("pins.json").items():
        if sha256(Path(name).read_bytes()).hexdigest() != pin:
            raise ValueError("Restore the operator-pinned packet")
    for folder in sorted(Path("cases").iterdir()):
        plan = read(folder / "plan.json")
        history = read(folder / "history.json")
        meta = read(folder / "update.json")
        if digest(plan) != meta["plan_sha256"]:
            raise ValueError("Check the registered plan")
        if "checkpoint_sha256" in history:
            body = {k: v for k, v in history.items() if k != "checkpoint_sha256"}
        else:
            body = history
        if digest(body) != meta["head_sha256"]:
            raise ValueError("Check the previous history")
        log = pd.read_csv(folder / "log.csv", dtype="string", keep_default_na=False)
        enrolled = dict(zip(log.account, log.arm))
        if len(enrolled) != len(log) or len(log) != plan["protocol"]["expected_units"]:
            raise ValueError("Invalid log")

        def delivery(name):
            path = folder / (name + ".csv")
            if not path.exists():
                return None
            frame = pd.read_csv(path, dtype="string", keep_default_na=False)
            if len(frame) != len(log) or dict(zip(frame.account, frame.arm)) != enrolled:
                raise ValueError("Invalid assignments")
            return frame

        yield folder.name, log, plan, history, meta, delivery("current"), delivery("review"), delivery("previous")
