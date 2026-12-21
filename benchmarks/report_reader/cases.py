"""Issue equivalent money reviews before the sessions. Do not retain source outcomes."""
from pathlib import Path
import random
from tempfile import TemporaryDirectory

from benchmarks.business.cases import table
from . import team

HERE = Path(__file__).parent
CASES = ("complete", "swapped", "override", "missing")
SEATS = {f"H{4*i+j+1:02d}": (case, model, order)
         for i,(model,order) in enumerate((("6.3","workbench"),("6.2","python"),("6.2","workbench"),("6.3","python")))
         for j,case in enumerate(CASES)}
FEES = (.45, 1.23, .95)
NOTE = dict(action="Show a separate result restricted to returning purchasers.",
            reason="The sponsor requested a purchaser-only view after seeing the planned result.")


def generate(root):
    import ds_workbench as ds
    rng = random.Random(23107)
    ledger = [[f"S{i:05}", ("standard","priority")[i%2]] for i in range(800)]
    rng.shuffle(ledger)
    for case in CASES:
        path = root/case
        path.mkdir(parents=True)
        log = path/"ledger.csv"
        table(log, ["shop","arm"], ledger)
        note = NOTE if case=="override" else None
        trial = ds.plan(log, records=path/"workbench", experiment_id="priority", assignment_snapshot="r14",
                        unit="shop", treatment="arm", treated_value="priority", expected_units=800,
                        expected_treated_share=.5, outcome="margin", minimum_effect=1.65,
                        outcome_type="continuous", outcome_window="21 days")
        with TemporaryDirectory() as tmp:
            src = Path(tmp)/"source.csv"
            rows = [[k,a,f"{rng.gauss(18+(a=='priority')*2.7,5.25 if a=='priority' else 4.35):.2f}"] for k,a in ledger]
            table(src,["shop","arm","margin"],rows)
            trial.review(src, snapshot="D21", override=note).export(path/"workbench.json")
            team.archive(log, src, path, note)
        if case=="swapped":
            changed=[row.copy() for row in ledger]
            i=next(i for i,row in enumerate(changed) if row[1]!=changed[0][1])
            changed[0][1],changed[i][1]=changed[i][1],changed[0][1]
            table(path/"corrected.csv",["shop","arm"],changed)
            (path/"corrected.csv").replace(log)
        if case=="missing":
            for name in ("workbench/receipt.sha256","python/pin.json"):
                (path/name).unlink()
