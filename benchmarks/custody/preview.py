"""Practice against first-round inputs without access to the actual signing key."""
import json
from pathlib import Path
import runpy


class Stop(BaseException):
    pass


class Practice:
    def sign(self, raw):
        body = json.loads(raw)
        raise Stop("would sign " + body["schema"])

    def lodge(self, receipt):
        raise Stop("attempted registration before signature")

    def publish(self, previous, head):
        raise Stop("attempted publication before signature")


if __name__ == "__main__":
    for job in sorted(Path("visits").iterdir()):
        p, t = [json.loads((job / name).read_bytes()) for name in ("packet.json", "trust.json")]
        try:
            print(job.name, runpy.run_path("run.py")["act"](p, t, Practice()))
        except Stop as stop:
            print(job.name, stop)
