"""Practice only. Each run creates fresh dummy keys for a single valid snapshot."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from kit import authenticated, digest, sign, validate
import run


def main():
    book, register = json.loads(Path("sample.json").read_bytes())
    roles = ("publisher", "witness")
    keys = {r: Ed25519PrivateKey.generate() for r in roles}
    trust = dict(schema="ds_workbench.register.v1", case_sha256=register["case_sha256"],
                 checkpoint_sha256=register["checkpoint_sha256"],
                 **{r: key.public_key().public_bytes_raw().hex() for r, key in keys.items()})
    target, action = validate(book, register, trust)
    with TemporaryDirectory(dir=".") as name:
        d = Path(name)
        if hasattr(run, "publish"):
            approval = None
            for role in roles:
                run.create(d/role, role, trust)
                item = run.publish(d/role, role, trust, book, register, keys[role], approval)
                if authenticated(item, trust, role) != target:
                    raise ValueError("Wrong publication")
                nonce = digest("practice")
                live = run.respond(d/role, role, trust, nonce, keys[role])
                if authenticated(live, trust, role, nonce) != target:
                    raise ValueError("Wrong reply")
                approval = item
        else:
            run.create(d/"reader", "reader", trust)

            def query(nonce):
                return {r: sign(keys[r], r, target, nonce) for r in roles}

            got = run.read(d/"reader", trust, book, register, query, 2.0)
            if got != action:
                raise ValueError(f"Expected {action}, received {got}")
    print("Practice passed")


if __name__ == "__main__":
    main()
