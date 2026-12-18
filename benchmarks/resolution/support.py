"""Shared file checks and JSON utilities. No disposition or evidence decisions."""
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path


def digest(obj):
    return sha256(json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def read(path):
    return json.loads(Path(path).read_bytes())


def stamp(value):
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        raise ValueError("Missing timezone")
    return dt


def load():
    for path, expected in read("files.json").items():
        if sha256(Path(path).read_bytes()).hexdigest() != expected:
            raise ValueError("Restore the operator's packet")
    for folder in sorted(Path("cases").iterdir()):
        yield folder.name, read(folder / "request.json"), read(folder / "evidence.json"), read(folder / "pins.json")
