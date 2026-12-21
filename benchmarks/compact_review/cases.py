"""Generate one shared input per pair of readers. Original outcomes expire before review."""
from pathlib import Path
import random
from tempfile import TemporaryDirectory

from benchmarks.business.cases import table
from benchmarks.report_reader.team import archive

HERE = Path(__file__).parent
# Fee before and after the vendor update, in USD. Shifts in cents set synthetic
# cases on either side of the gross and net thresholds. No power inference.
CASES = {
    "narrow": (310, .45, 1.20),
    "discount": (250, 1.45, .90),
    "short": (268, .45, 1.20),
    "conflict": (319, .45, 1.20),
    "gross": (220, .45, .60),
    "clear": (318, .45, 1.20),
}
FLOOR = .95
SEATS = {
    f"C{6*i+j+1:02d}": (case, model, order)
    for i, (model, order) in enumerate((
        ("6.3","workbench"), ("6.2","python"), ("6.2","workbench"), ("6.3","python")
    ))
    for j,case in enumerate(CASES)
}


def generate(root):
    import ds_workbench as ds
    for ix,(name,(shift,_,_)) in enumerate(CASES.items()):
        rng = random.Random(31081+ix)
        path = root/name
        path.mkdir(parents=True)
        arms = [i%2 for i in range(800)]
        rng.shuffle(arms)
        ledger = [[f"S{i:05}", ("standard","priority")[a]] for i,a in enumerate(arms)]
        log = path/"ledger.csv"
        table(log, ["shop","arm"], ledger)
        trial = ds.plan(log, records=path/"workbench", experiment_id="priority", assignment_snapshot="r14",
                        unit="shop", treatment="arm", treated_value="priority", expected_units=800,
                        expected_treated_share=.5, outcome="margin", minimum_effect=1.65,
                        outcome_type="continuous", outcome_window="21 days")
        with TemporaryDirectory() as tmp:
            src = Path(tmp)/"source.csv"
            cents = [round(rng.gauss(18,5.25 if a else 4.35)*100)+shift*a for a in arms]
            table(src,["shop","arm","margin"], [[*row,f"{n/100:.2f}"] for row,n in zip(ledger,cents)])
            trial.review(src, snapshot="D21").export(path/"workbench.json")
            archive(log, src, path, None)
        if name == "conflict":
            i, j = arms.index(0), arms.index(1)
            ledger[i][1], ledger[j][1] = ledger[j][1], ledger[i][1]
            table(path/"other.csv",["shop","arm"],ledger)
            (path/"other.csv").replace(log)
