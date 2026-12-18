"""Local teaching example. Production roles must maintain separate stores, keys and receipt intake."""
import argparse
import json
from pathlib import Path
from shutil import copyfile

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from ds_workbench import FreshnessError, RegisterStore, register_trust

if __package__:
    from .collect_evidence import run as generate
else:
    from collect_evidence import run as generate


def run(folder):
    folder.mkdir(parents=True)
    generate(folder / "case")

    def snapshot(n):
        base = folder / "case" / f"round-{n}"
        return [json.loads((base / (key+".json")).read_bytes()) for key in ("history", "register")]

    # On a real handoff obtain the case and checkpoint pins independently at enrollment.
    first, pins = snapshot(1)
    keys = {role: Ed25519PrivateKey.generate() for role in ("publisher", "witness", "registrar")}
    trust = register_trust(first, case_sha256=pins["case_sha256"], checkpoint_sha256=pins["checkpoint_sha256"],
                           publisher_key=keys["publisher"].public_key().public_bytes_raw().hex(),
                           witness_key=keys["witness"].public_key().public_bytes_raw().hex(),
                           registrar_key=keys["registrar"].public_key().public_bytes_raw().hex())
    (folder / "trust.json").write_text(json.dumps(trust, indent=2)+"\n")
    stores = {r: RegisterStore.create(folder / (r+".db"), trust=trust, role=r) for r in keys}
    reader = folder / "reader.db"
    prior = {}

    def query(nonce):
        return {r: stores[r].respond(nonce, signing_key=keys[r]) for r in keys}

    def rewound(nonce):
        return {r: prior.get(r, stores[r]).respond(nonce, signing_key=keys[r]) for r in keys}

    def check(title, n, expected, fetch=query, *, new=None, pin=None, recover=False, backup=None):
        book, register = snapshot(n)
        try:
            if new is not None:
                report = RegisterStore.enroll_reader(new, trust=trust, book=book, register=register,
                                                     position_sha256=pin, query=fetch, recover=recover, backup=backup)
            else:
                device = RegisterStore(reader, trust=trust, role="reader")
                report = device.verify_current(book, register=register, query=fetch)
        except FreshnessError as exc:
            status = exc.code
        else:
            status = report["action"]
            (folder / f"live-{n}.json").write_text(json.dumps(report, indent=2)+"\n")
            (folder / f"live-{n}.html").write_text(
                '<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
                '<title>Register check</title>' + report._repr_html_(), encoding="utf-8")
        print(title, status)
        if status != expected:
            raise RuntimeError(f"Unexpected result for {title}")

    for n in range(1, 5):
        book, register = snapshot(n)
        approval = stores["publisher"].publish(book, register=register, signing_key=keys["publisher"])
        if n == 4:
            check("Witness has not caught up", 3, "diverged")
        # A separate witness checks its own independently lodged receipts before countersigning.
        witness = stores["witness"].publish(book, register=register, approval=approval, signing_key=keys["witness"])
        stores["registrar"].publish(book, register=register, signing_key=keys["registrar"],
                                    approval=dict(publisher=approval, witness=witness))
        if n == 3:
            # Only the demo keeps the digest with the files. In practice get it independently.
            earlier = stores["registrar"].position_sha256()
            check("First device", 3, "resume_review", new=reader, pin=earlier)
            for role in ("publisher", "witness"):
                # All connections closed, no writers, default journal mode. Simulate a bad restore.
                path = folder / (role+"-old.db")
                copyfile(folder / (role+".db"), path)
                prior[role] = RegisterStore(path, role=role, trust=trust)
    latest = stores["registrar"].position_sha256()
    check("Old history and matching old register", 3, "superseded")
    check("Authority offline", 4, "unavailable", lambda nonce: {})
    replacement = folder / "replacement.db"
    check("New device, two services rolled back", 3, "diverged", rewound, new=replacement, pin=earlier)
    check("Lost device, stale enrollment digest", 4, "enrollment", new=replacement, pin=earlier, recover=True)
    check("Lost device, no backup", 4, "hold", new=folder/"clean.db", pin=latest, recover=True)
    check("Replacement with an old backup", 4, "hold", new=replacement, pin=latest, recover=True, backup=reader)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    run(parser.parse_args().out)
