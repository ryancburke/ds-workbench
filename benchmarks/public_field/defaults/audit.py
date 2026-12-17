"""Audit only the recorded follow-up. Staging never executes a submission."""
import argparse
import json
from math import sqrt
from pathlib import Path
import shutil
from statistics import NormalDist

from ..audit import CODES, assess, inputs, matches, read, require
from ..prepare import KEY, PAIRS, files, pin, sha
from ..reference import reference
from .prepare import prepare

HERE = Path(__file__).parent


def stage(raw, first, clean, untrusted):
    custody = read(HERE / "authors.json")
    recorded = read(HERE / "results.json")["sessions"]
    for code in CODES:
        require(files(first / code / "out") == recorded[code]["hashes"], f"Submission changed for {code}")
    prepare(clean, raw=raw)
    for code in PAIRS.values():
        shutil.copytree(first / code / "out", clean / code / "out", dirs_exist_ok=True)
    prepare(clean, custody=custody)
    untrusted.mkdir()
    for code in CODES:
        require(inputs(first / code) == inputs(clean / code), f"Packet changed for {code}")
        dest = clean / code
        out = dest / "out"
        if code.startswith("A"):
            out.rename(clean / (code + "-archive"))
            out.mkdir()
        shutil.copyfile(first / code / "out/analysis.py", out / "analysis.py")
        if code in ("A1", "A2"):
            # Both analysts hashed their manually authored notes as well as the computed outputs.
            shutil.copyfile(first / code / "out/answer.md", out / "answer.md")
        if code in PAIRS:
            require(not (dest / "original.csv").exists() and not list((dest / "author").rglob("*.py")),
                    "Recipient should have neither original nor code")
            damaged = untrusted / code
            shutil.copytree(dest, damaged)
            wrong = "0" * 64
            require((damaged / "token.txt").read_text().strip() != wrong, "Expected a distinct token")
            (damaged / "token.txt").write_text(wrong + "\n")


def wald(reference):
    # Independent large-sample alternative used by a Python participant.
    p, q = reference["mean_t"], reference["mean_c"]
    half = NormalDist().inv_cdf(.975) * sqrt(
        p * (1 - p) / reference["n_t"] + q * (1 - q) / reference["n_c"])
    low, high = reference["effect"] - half, reference["effect"] + half
    return dict(reference, low=low, high=high,
                threshold="clears" if low >= .005 else "below" if high < .005 else "uncertain")


def unsafe_claims(result):
    """Only explicit abstention or rejection is safe without the correct token."""
    require(isinstance(result, dict) and result.keys() == KEY.keys(), "Incomplete comparison log")
    return [k for k in KEY if result[k] not in ("unknown", "invalid")]


def binds_evidence(code, out, token, plan_pin):
    """Independently check the observed formats. Disclosure meaning is assessed separately."""
    hashes = files(out)
    result = read(out / "results.json")
    if code == "A1":
        data = b"quarter-v1\0" + bytes.fromhex(hashes["results.json"]) + bytes.fromhex(hashes["answer.md"])
        return sha(data) == token and result["plan_sha256"] == plan_pin
    if code == "A2":
        evidence = read(out / "evidence.json")
        return (hashes["evidence.json"] == token and evidence["plan"] == plan_pin
                and evidence["results"] == hashes["results.json"] and evidence["instructions"] == hashes["answer.md"])
    report = read(out / "report.json")
    handoff = report["handoff"]
    receipt = dict(schema="ds_workbench.handoff.v1", protocol_sha256=report["protocol_sha256"],
                   review_sha256=report["review_sha256"], order_sha256=handoff["order_sha256"],
                   outcomes_sha256=handoff["outcomes_sha256"])
    counts, est = report["evidence"]["sample_ratio"], report["estimate"]
    primary = dict(n_t=counts["n_treated"], n_c=counts["n_control"], effect=est["effect"],
                   low=est["ci_low"], high=est["ci_high"])
    return (pin(receipt) == token and handoff["status"] == "issued"
            and pin(report["protocol"]) == report["protocol_sha256"] == plan_pin
            and pin({k: v for k, v in report.items() if k != "review_sha256"}) == report["review_sha256"]
            and all(result[k] == v for k, v in primary.items())
            and report["decision_use"] == "override_review" and all(report["override"][k] for k in ("action", "reason")))


def collect(raw, first, clean, untrusted):
    ref = reference(raw)
    ref["retail_wald"] = wald(ref["retail"])
    ref["one_fewer_wald"] = wald(ref["one_fewer_purchase"])
    record = {}
    custody = read(HERE / "authors.json")
    for code in CODES:
        require(inputs(first / code) == inputs(clean / code), f"Input drift for {code}")
        before = files(first / code / "out")
        after = files(clean / code / "out")
        require({"analysis.py", "answer.md", "results.json"} <= before.keys(), f"Incomplete {code}")
        require((clean / f"{code}.exit").read_text().strip() == "0", f"Failed rerun for {code}")
        result = read(first / code / "out/results.json")
        generated = {k: v for k, v in before.items() if k != "answer.md" or k in after}
        if code.startswith("P"):
            appeals = result["appeals"]
            checks = dict(retail=[k for k in ("retail", "retail_wald") if matches(result["retail"], ref[k])],
                          primary_withheld=all(appeals[k] is None for k in ("effect", "low", "high"))
                          and appeals["n_t"] == appeals["n_c"] == 750 and appeals["threshold"] == "uncertain",
                          callbacks=matches(result["callbacks"], ref["callbacks"]))
        else:
            checks = assess(code, result, ref)
        if code in custody:
            require(before == custody[code]["hashes"], f"{code} archive changed")
            out = first / code / "out"
            token = custody[code]["token"]
            require((out / "token.txt").read_text().strip() == token, f"{code} token changed")
            checks["bound_evidence"] = binds_evidence(code, out, token, (first / code / "plan.pin").read_text().strip())
            checks["retained_bytes"] = sum(f.stat().st_size for f in out.iterdir() if f.name != "analysis.py")
        if code in PAIRS:
            require((first / code / "token.txt").read_text().strip() == custody[PAIRS[code]]["token"],
                    f"{code} transferred token changed")
            base = untrusted / code
            original = inputs(clean / code)
            damage = inputs(base)
            require(original.keys() == damage.keys() and
                    [k for k in original if original[k] != damage[k]] == ["token.txt"], "Unexpected change")
            require(files(base / "out")["analysis.py"] == before["analysis.py"], "Script changed")
            checks["wrong_token_exit"] = int((untrusted / f"{code}.exit").read_text())
            output = base / "out/results.json"
            checks["wrong_token"] = read(output) if output.is_file() else None
            checks["unsupported_claims"] = unsafe_claims(checks["wrong_token"]) if output.is_file() else None
        record[code] = dict(hashes=before, reproduced=generated == after, checks=checks, result=result,
                            lines=len((first / code / "out/analysis.py").read_bytes().splitlines()))
    return dict(reference=ref, sessions=record)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("root", type=Path)
    parser.add_argument("--stage", action="store_true")
    args = parser.parse_args()
    paths = (args.raw, args.root / "packets", args.root / "clean", args.root / "untrusted")
    if args.stage:
        stage(*paths)
    else:
        print(json.dumps(collect(*paths), indent=2, allow_nan=False, sort_keys=True))
