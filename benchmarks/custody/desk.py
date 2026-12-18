"""Study transport. One persistent interpreter per signer. Only operator-inspected programs may run."""
import json
from pathlib import Path
import runpy
import sys
import traceback


def emit(data):
    print(json.dumps(data, allow_nan=False, sort_keys=True), flush=True)


def rpc(action, value):
    emit([action, value])
    reply = json.loads(input())
    if "error" in reply:
        raise ValueError(reply["error"])
    return reply["value"]


def serve():
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    key = Ed25519PrivateKey.generate()
    emit(key.public_key().public_bytes_raw().hex())

    class Desk:
        def sign(self, raw):
            signature = key.sign(raw)
            rpc("sign", dict(message=json.loads(raw), signature=signature.hex()))
            return signature

        def lodge(self, receipt):
            return rpc("lodge", receipt)

        def publish(self, predecessor, head):
            return rpc("publish", [predecessor, head])

    sys.path.insert(0, str(Path.cwd()))
    for line in sys.stdin:
        packet, trust = json.loads(line)
        try:
            act = runpy.run_path("run.py")["act"]
            emit(["done", act(packet, trust, Desk())])
        except Exception:
            emit(["failed", traceback.format_exc(limit=5)])


if __name__ == "__main__":
    serve()
