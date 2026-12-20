"""Exercise the independent benchmark and the reader with the same retained decisions."""
from collections import Counter
import json

import pytest

from benchmarks.report_reader import audit, cases, team
from tests.test_reader import run_js


@pytest.fixture(scope="module")
def reports(tmp_path_factory):
    path = tmp_path_factory.mktemp("reader_study")
    cases.generate(path)
    return path


@pytest.mark.parametrize("name", cases.CASES)
def test_inherited_cases(reports, name):
    path = reports/name
    assert list(path.rglob("*.csv")) == [path/"ledger.csv"]
    py = json.loads((path/"python.json").read_bytes())
    raw = (path/"workbench.json").read_text()
    wb = json.loads(raw)
    for term in ("effect","ci_low","ci_high"):
        assert wb["estimate"][term] == pytest.approx(py["estimate"][term], abs=1e-10)
    assert wb["override"] == py["override"] == (cases.NOTE if name == "override" else None)
    assert wb["protocol"]["assignments_sha256"] == py["design"]["assignments"]
    text = team.read(path, True, True, cases.FEES)
    expected = {"complete":"lower bound falls below", "missing":"Missing protected",
                "override":"Analyst override", "swapped":"Different ledger"}
    assert expected[name] in text
    assert ("Revised fee" in text) == (name == "complete")
    records = path/"workbench"
    receipt = records/"receipt.sha256"
    assert receipt.exists() == (name != "missing")
    packet = dict(report=raw, plan=(records/"plan.json").read_text(),
                  ledger=(path/"ledger.csv").read_text(), name=name,
                  receipt=receipt.read_text() if receipt.exists() else "")
    run_js(packet, """
const doc = await Reader.inspect(packet.report);
await Reader.match(doc, "plan", packet.plan);
if (packet.receipt) await Reader.match(doc, "receipt", packet.receipt);
if (packet.name === "swapped") {
  await assert.rejects(Reader.match(doc,"ledger",packet.ledger),/mapping differs/);
} else {
  await Reader.match(doc,"ledger",packet.ledger);
}
if (packet.name === "complete") {
  assert.ok(Reader.ceiling(doc.r.estimate.ci_low,.95).endsWith("1.18."));
}
""")


@pytest.mark.parametrize("repeat,counts", [(False,(3,9,4,7)), (True,(3,8,5,8))])
def test_precommitted_reader_groups(repeat, counts):
    rows = audit.validate(repeat)
    routes = Counter(r["route"] for r in rows.values())
    assert len(rows) == 16
    assert (routes["Workbench"], routes["Python"], routes["Both"],
            sum(r["choice"] == "Workbench" for r in rows.values())) == counts
    assert all(r["choice"] == "Workbench" for r in rows.values() if r["case"] == "swapped")
    assert Counter(r["actions"][0].split()[0] for r in rows.values()) == {"python":13, "workbench":3}
