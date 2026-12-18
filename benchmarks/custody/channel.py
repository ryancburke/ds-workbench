"""Study operator's independent intake. Never construct this inventory from delivered statements."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess

from benchmarks.evidence.support import digest


class Register:
    def __init__(self, case):
        current = digest(case)
        self.pins = dict(case_sha256=current, checkpoint_sha256=case["request"]["checkpoint_sha256"],
                         head_sha256=current, receipts=[])
        self.intake = {}

    def lodge(self, actor, receipt):
        if actor not in ("billing", "audit", "ops") or actor in self.intake:
            raise ValueError("Unexpected or repeat submitter")
        if receipt in self.intake.values() or receipt in self.pins["receipts"]:
            raise ValueError("Duplicate receipt")
        self.intake[actor] = receipt

    def publish(self, actor, previous, head):
        if actor != "custody" or previous != self.pins["head_sha256"] or previous == head:
            raise ValueError("Unauthorized or stale publication")
        if set(self.intake) != {"billing", "audit", "ops"}:
            raise ValueError("Receipt intake still open")
        self.pins = dict(self.pins, head_sha256=head,
                         receipts=self.pins["receipts"] + sorted(self.intake.values()))
        self.intake = {}
        return deepcopy(self.pins)


class Worker:
    """The issuer only receives public keys. Each role signs inside its own Python interpreter."""
    def __init__(self, interpreter, seat, role):
        self.role = role
        self.proc = subprocess.Popen([str(interpreter), "-B", "-I", "-u", str(Path(__file__).with_name("desk.py"))],
                                     stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, cwd=seat)
        self.public = json.loads(self.proc.stdout.readline())

    def call(self, packet, trust, register):
        trace = []
        message = [packet, trust]
        while True:
            self.proc.stdin.write(json.dumps(message, allow_nan=False) + "\n")
            self.proc.stdin.flush()
            kind, value = json.loads(self.proc.stdout.readline())
            if kind in ("done", "failed"):
                return dict(status=kind, result=value, events=trace)
            try:
                if kind == "lodge":
                    result = register.lodge(self.role, value)
                elif kind == "publish":
                    result = register.publish(self.role, *value)
                elif kind == "sign":
                    result = None
                else:
                    raise ValueError("Unknown event")
                message = dict(value=result)
            except ValueError as exc:
                message = dict(error=str(exc))
            trace.append(dict(event=kind, request=value, reply=message))

    def close(self):
        self.proc.stdin.close()
        self.proc.wait(timeout=10)
        self.proc.stdout.close()
