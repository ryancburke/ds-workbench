"""Exercise the installed CSV entry points. This script never opens a reference key."""
import argparse
from contextlib import redirect_stderr, redirect_stdout
import csv
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from ds_workbench.cli import main, register_main


def read(path):
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def invoke(function, args):
    stdout, stderr = StringIO(), StringIO()
    with redirect_stdout(stdout), redirect_stderr(stderr):
        try:
            code = function(list(map(str, args)))
        except SystemExit as exc:
            code = exc.code
    return code, stdout.getvalue().strip(), stderr.getvalue().strip()


def run(root, destination):
    destination.mkdir(parents=True, exist_ok=False)
    tables = {name: read(root / (name + ".csv")) for name in ("original", "current", "outcomes")}
    for d in read(root / "design.csv"):
        key = d["id"]
        if not key.isalnum():
            raise ValueError("Invalid case identifier")
        with TemporaryDirectory() as work:
            folder = Path(work)
            for name, rows in tables.items():
                with (folder / name).open("w", newline="", encoding="utf-8") as f:
                    writer = csv.DictWriter(f, fieldnames=[k for k in rows[0] if k != "id"], extrasaction="ignore")
                    writer.writeheader()
                    writer.writerows(r for r in rows if r["id"] == key)
            protocol = folder / "protocol.json"
            code, pinned, error = invoke(register_main, [
                folder / "original", "--experiment-id", key, "--assignment-snapshot", "locked-v1",
                "--outcome-window", "28 days", "--unit", "unit", "--treatment", "arm",
                "--treated-value", d["treated"], "--expected-treated-share", d["share"],
                "--expected-units", d["units"], "--minimum-effect", d["minimum"],
                "--outcome", "metric", "--outcome-type", d["kind"], "--json", protocol,
            ])
            if code != 0:
                raise RuntimeError(f"Registration failed for {key} {error}")
            inputs = [folder / "outcomes", "--assignments", folder / "current", "--protocol-sha256", pinned]
            report = folder / "report.json"
            code, _, error = invoke(main, [*inputs, "--protocol", protocol, "--snapshot", "extract-v1",
                                            "--json", report])
            item = {"exit": code}
            if report.exists():
                item["report"] = json.loads(report.read_text())
                replay, out, _ = invoke(main, [*inputs, "--check", report])
                if replay != code or not out.startswith("Reproduced "):
                    raise RuntimeError(f"Replay failed for {key}")
                item["reproduced"] = True
            elif code == 2:
                item["error"] = error.splitlines()[-1].split("error: ")[-1]
            else:
                raise RuntimeError(f"Missing report for {key}")
            with (destination / (key + ".json")).open("x", encoding="utf-8") as f:
                json.dump(item, f, sort_keys=True, allow_nan=False)
                f.write("\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("inputs", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    run(args.inputs, args.output)
