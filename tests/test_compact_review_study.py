"""Confirm each alternative sees the same measurements, thresholds and usable evidence."""
from collections import Counter
import json

import pytest

from benchmarks.compact_review import audit, cases, team
from tests.test_reader import run_js


@pytest.fixture(scope="module")
def reports(tmp_path_factory):
    path = tmp_path_factory.mktemp("compact_review")
    cases.generate(path)
    return path


@pytest.mark.parametrize("name", cases.CASES)
def test_decision_cases(reports, name):
    path = reports/name
    assert list(path.rglob("*.csv")) == [path/"ledger.csv"]
    py = json.loads((path/"python.json").read_bytes())
    raw = (path/"workbench.json").read_text()
    wb = json.loads(raw)
    for term in ("effect","ci_low","ci_high"):
        assert wb["estimate"][term] == pytest.approx(py["estimate"][term], abs=1e-10)
    assert wb["protocol"]["assignments_sha256"] == py["design"]["assignments"]
    _,old,new = cases.CASES[name]
    text = team.read(path, old, new, cases.FLOOR, True)
    limit = wb["estimate"]["ci_low"]
    if name in ("narrow","short"):
        assert round(limit-new,2) == cases.FLOOR
    if name == "conflict":
        assert "Assignment CSV mismatch" in text and "Revised net" not in text
    else:
        assert "Revised net" in text and "HOLD" not in text
    assert (name != "conflict" and limit >= 1.65 and limit-new >= cases.FLOOR) == (name in audit.GO)
    records = path/"workbench"
    packet = dict(report=raw, plan=(records/"plan.json").read_text(), ledger=(path/"ledger.csv").read_text(),
                  receipt=(records/"receipt.sha256").read_text(), name=name, new=str(new), minimum=str(cases.FLOOR))
    run_js(packet, """
const doc = await Reader.inspect(packet.report);
await Reader.match(doc, "plan", packet.plan);
await Reader.match(doc, "receipt", packet.receipt);
if (packet.name === "conflict") {
  await assert.rejects(Reader.match(doc,"ledger",packet.ledger),/mapping differs/);
} else {
  await Reader.match(doc,"ledger",packet.ledger);
  const net = Reader.scenario(doc.r.estimate,packet.new,packet.minimum);
  assert.equal(net.clears,packet.name!=="short");
}
""")


def test_published_first_view_observations():
    for repeat, workbench, python in ((False,7,17),(True,4,8)):
        rows = audit.validate(repeat=repeat)
        assert Counter(r["route"] for r in rows.values()) == {"Workbench":workbench,"Python":python}
        assert Counter(r["case"] for r in rows.values()) == {key:2 if repeat else 4 for key in cases.CASES}
        for row in rows.values():
            assert row["decision"] == ("GO" if row["case"] in audit.GO else "HOLD")
        for field in ("model", "first_listed"):
            assert len(Counter(r[field] for r in rows.values())) == 2
            assert set(Counter(r[field] for r in rows.values()).values()) == {len(rows)//2}
