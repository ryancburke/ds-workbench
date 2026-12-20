"""Parity with actual issued files, including historical reports, without a network or server."""
import json
from pathlib import Path
import re
import shutil
import subprocess

import pandas as pd
import pytest

import ds_workbench as ds
from ds_workbench import reader
from ds_workbench.core.protocol import review_digest
from tests.test_notebook import DESIGN, roster


def issue(folder, *, binary=False, override=None, numeric=False):
    df = roster()
    if numeric:
        df["id"] = range(len(df))
        df["arm"] = df.arm == "B"
    else:
        df.loc[:4, "id"] = ["NA", 'a,"quoted"', "😀", "\ue000", "a\nb"]
    log = df[["id", "arm"]]
    if not binary:
        df["conversion"] = df.conversion*2.35 + df.index % 7
    design = dict(DESIGN, outcome_type="binary" if binary else "continuous",
                  treated_value=True if numeric else "B", minimum_effect=.01,
                  experiment_id="Démo <img src=x> 🎯")
    trial = ds.plan(log, records=folder/"records", **design)
    review = trial.review(df, snapshot="D14", override=override)
    review.export(folder/"review.json")
    ledger = log.iloc[::-1].copy()
    ledger[["arm", "id"]].to_csv(folder/"assignments.csv", index=False, lineterminator="\r\n")
    return dict(report=(folder/"review.json").read_text(), ledger=(folder/"assignments.csv").read_bytes().decode(),
                plan=(folder/"records/plan.json").read_text(), receipt=(folder/"records/receipt.sha256").read_text())


def test_launch_or_save_the_same_offline_reader(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(reader.webbrowser, "open", lambda url: calls.append(url) or True)
    assert reader.main([]) == 0 and calls == [reader.PAGE.resolve().as_uri()]
    dest = tmp_path/"local.html"
    assert reader.main(["--save", str(dest)]) == 0
    assert dest.read_bytes() == reader.PAGE.read_bytes()
    for path in (dest, tmp_path/"oops.json"):
        with pytest.raises(SystemExit) as ex:
            reader.main(["--save",str(path)])
        assert ex.value.code == 2
    text = dest.read_text()
    assert "default-src 'none'" in text and "form-action 'none'" in text
    assert not any(word in text for word in ("innerHTML", "document.write", "fetch(", "localStorage", "<script src="))
    assert len(calls) == 1


def run_js(packet, job):
    node = shutil.which("node")
    if not node:
        pytest.skip("Node is needed only for testing the offline reader")
    script = reader.PAGE.read_text()
    core = re.search('<script id="core">(.+?)</script>', script, re.S)[1]
    result = subprocess.run([node, "-e", """
const assert=require("node:assert/strict");
const fs=require("node:fs");
const crypto=require("node:crypto").webcrypto;
const globalThis={crypto};
const packet=JSON.parse(fs.readFileSync(0,"utf8"));
""" + core + "\n(async()=>{" + job + "})().catch(err=>{console.error(err);process.exit(1)})"],
                            input=json.dumps(packet), capture_output=True, text=True, timeout=15)
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout) if result.stdout else None


MATCH = """
const d = await Reader.inspect(packet.report);
for(const key of ["plan","receipt","ledger"]) await Reader.match(d,key,packet[key]);
assert.equal(d.r.decision_use, packet.use);
"""


@pytest.mark.parametrize("numeric,binary,override", [(True,False,None),(False,False,None),
                                                      (False,True,None),(False,False,dict(reason="why",action="<script>"))])
def test_export_matches_ledger_plan_and_receipt(tmp_path, numeric, binary, override):
    packet = issue(tmp_path, numeric=numeric, binary=binary, override=override)
    math = run_js(dict(**packet, use="override_review" if override else "review_only"),
                  MATCH + "console.log(JSON.stringify(d.math));")
    if binary:
        assert math is None
    else:
        est = json.loads(packet["report"])["estimate"]
        assert math["se"] == pytest.approx(est["se"])
        assert math["df"] == pytest.approx(est["df"])
        assert math["margin"] == pytest.approx(est["ci_high"] - est["effect"])


def test_historical_sample_and_fee_arithmetic():
    from benchmarks.inspection.prepare import HERE
    sample = re.search('<script type="application/json" id="sample">(.+?)</script>', reader.PAGE.read_text(), re.S)[1]
    assert sample.strip() == (HERE/"retained/workbench.json").read_text().strip()
    run_js(sample, """
const d = await Reader.inspect(packet);
assert.ok(Math.abs(d.math.implied-1.9622463487)<1e-8);
const adjust = fee=>Reader.scenario(d.r.estimate,fee,".65");
assert.ok(adjust("1.25").clears && !adjust("1.95").clears);
assert.ok(Math.abs(adjust("1.95").low-0.1089448999)<1e-8);
for(const invalid of ["","-2","Infinity","0,01","no","1e6"]) assert.throws(()=>adjust(invalid));
""")


def test_mismatches_cannot_be_counted_as_success(tmp_path):
    packet = issue(tmp_path)
    wrong = json.loads(packet["report"])
    wrong["arm_summaries"]["control"]["count"] -= 1
    wrong["review_sha256"] = review_digest(wrong)
    run_js(dict(**packet, use="review_only", wrong=json.dumps(wrong,sort_keys=True)), MATCH + r"""
const changed=packet.report.replace('"D14"', '"D16"');
await assert.rejects(Reader.inspect(changed), /contents changed/);
await assert.rejects(Reader.inspect(packet.report.replace('{"','{"a":1,').replace('{\n','{\n"arm_summaries":null,')), /original JSON/);
await assert.rejects(Reader.inspect(packet.wrong),/summaries disagree/);
await assert.rejects(Reader.inspect('{"x":1e9999}'));
await assert.rejects(Reader.inspect("not json"));
await assert.rejects(Reader.inspect("{}"));
await assert.rejects(Reader.match(d,"plan",packet.plan.replace("Démo","Other").replace("D\\u00e9mo","Other")), /Plan mismatch/);
await assert.rejects(Reader.match(d,"receipt","0".repeat(64)), /Receipt mismatch/);
await assert.rejects(Reader.match(d,"ledger",packet.ledger.slice(0,20)));
await assert.rejects(Reader.match(d,"ledger",packet.ledger.replace("0199","0198")),/Duplicate/);
let swap=packet.ledger.replace("0199","TEMP").replace("0198","0199").replace("TEMP","0198");
await assert.rejects(Reader.match(d,"ledger",swap),/mapping differs/);
await assert.rejects(Reader.match(d,"ledger",packet.ledger.replace("0199","199")),/mapping differs/);
""")


def test_missing_outcomes_remain_withheld(tmp_path):
    data = roster()
    trial = ds.plan(data[["id","arm"]], records=tmp_path/"records", **DESIGN)
    withheld = trial.review(data.assign(conversion=float("nan")),snapshot="incomplete").report
    run_js(json.dumps(withheld,sort_keys=True), """
const d=await Reader.inspect(packet);
assert.equal(d.receipt,null);
assert.equal(d.r.decision_use,"withheld");
assert.ok(!d.r.estimate);
await assert.rejects(Reader.match(d,"receipt",""),/No receipt/);
""")


def test_reader_recalculates_critical_values_across_eligible_range():
    import numpy as np
    from scipy.stats import t
    df = np.unique(np.r_[np.geomspace(2, 1e15, 2048), np.linspace(2, 60, 512), np.arange(2, 500)])
    observed = np.asarray(run_js(df.tolist(), "console.log(JSON.stringify(packet.map(Reader.critical95)));"))
    assert np.max(abs(t.ppf(.975, df) - observed)) < 2e-9
    assert np.max(abs(t.cdf(observed, df) - .975)) < 1e-10


def test_recalculation_rejects_symmetric_but_wrong_limits(tmp_path):
    wrong = json.loads(issue(tmp_path)["report"])
    est = wrong["estimate"]
    est.update(ci_low=est["effect"]-est["se"], ci_high=est["effect"]+est["se"])
    wrong["review_sha256"] = review_digest(wrong)
    run_js(json.dumps(wrong, sort_keys=True), """
await assert.rejects(Reader.inspect(packet),/recalculated 95% Welch interval differs/);
""")


def test_highest_fee_in_hundredths_checks_both_neighbors():
    run_js({}, r"""
assert.match(Reader.ceiling(2.1350737635508255,.95),/1\.18\.$/);
assert.match(Reader.ceiling(.95,.95),/0\.00\.$/);
assert.match(Reader.ceiling(.949999,.95),/Even a zero fee misses/);
assert.equal(Reader.ceiling(1e14,0),"");
for (const low of [.01,.4,.7,1.51,2.52,10,102.998,.58,.57,9.99999999999999]) {
  for (const floor of [0,.01,.23,.55,.57]) {
    if (low < floor) continue;
    const fee = +Reader.ceiling(low,floor).split(" ").at(-1).slice(0,-1);
    const passes = x=>Reader.scenario({ci_low:low,effect:low+1,ci_high:low+2},x,String(floor)).clears;
    assert.ok(passes(fee.toFixed(2)));
    assert.ok(!passes((fee+.01).toFixed(2)));
  }
}
""")
