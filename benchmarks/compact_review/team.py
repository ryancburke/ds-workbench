"""Independent fixed-fee review using the team's pandas and SciPy archive.

python -m benchmarks.compact_review.team CASE_FOLDER ORIGINAL_FEE REVISED_FEE NET_FLOOR
"""
import argparse
from math import floor, isfinite, sqrt
from pathlib import Path

from scipy.stats import t
from benchmarks.first_use import team_analysis as team


def read(path, original, revised, minimum, details=False):
    if not all(isfinite(x) and 0 <= x < 1e12 for x in (original,revised,minimum)):
        raise ValueError("Provide nonnegative dollar amounts.")
    report = team._load(path/"python.json")
    arms, est, design = (report[key] for key in ("arms","estimate","design"))
    records = path/"python"
    plan = (records/"plan.json").is_file() and design == team._load(records/"plan.json")
    pin = (records/"pin.json").is_file() and team._digest(report) == team._load(records/"pin.json")
    try:
        labels = team._table(path/"ledger.csv","shop","arm",ledger=True).arm
        counts = {"priority":arms["treated"]["n"], "standard":arms["control"]["n"]}
        roster = team._assignments(labels) == design["assignments"] and labels.value_counts().to_dict()==counts
    except (OSError,ValueError,KeyError):
        roster = False
    arithmetic = team._welch(arms) == est
    valid = plan and pin and roster and arithmetic and not report["override"]
    checks = {"plan.json":plan,"pin.json":pin,"ledger.csv":roster,"Welch limits":arithmetic}
    lines = ["Team Python   /   Priority service   /   21-day gross margin per assigned shop (USD)",
             f"priority minus standard     {arms['treated']['n']} + {arms['control']['n']} shops     two-sided 95% Welch interval", "",
             "   |   ".join(f"{key}  {'matched' if ok else 'FAILED'}" for key,ok in checks.items())]
    if valid:
        # Keep the original team's end-to-end verification in addition to the itemized checks.
        team.verify(path/"ledger.csv", path/"python.json", records=records)
        lines.append("Protected plan and report digest verified. All assignments agree by shop ID and arm.")
    else:
        lines.append("HOLD   Fee comparison withheld. Resolve failed records or analyst overrides first.")
        if not roster:
            lines += ["Assignment CSV mismatch. Reconcile IDs and arms with the custodian even if totals agree.",
                      "A fingerprint cannot identify which shops changed or how many."]
    lines += ["", "Sample                 Count           Mean       Sample variance"]
    for role, name in (("treated","priority"),("control","standard")):
        row = arms[role]
        lines.append(f"{name:<22}{row['n']:>6}     {row['mean']:>11.6f}      {row['variance']:>13.7f}")
    lines += ["", "                     Fee     Estimate      95% low     95% high       Floor    Lower bound"]

    def line(label, cost, threshold):
        d,lo,hi = (est[k]-cost for k in ("effect","ci_low","ci_high"))
        charge = "—" if label=="Saved gross" else f"{cost:.2f}"
        result = ("meets" if lo>=threshold else "below") if valid else "read only"
        return f"{label:<17}{charge:>7} {d:>12.7f} {lo:>12.7f} {hi:>12.7f} {threshold:>11.2f}    {result}"

    lines.append(line("Saved gross",0,design["minimum"]))
    if valid:
        lines += [line("Original net",original,minimum), line("Revised net",revised,minimum),
                  "", "One known fee per assigned priority shop. Compare unrounded lower limits separately."]
        limit = est["ci_low"]
        cents = floor((limit-minimum)*100)
        if limit-(cents+1)/100 >= minimum:
            cents += 1
        if limit-cents/100 < minimum:
            cents -= 1
        if cents >= 0:
            lines.append(f"Highest fee meeting the net rule in $0.01 increments is {cents/100:.2f}.")
        else:
            lines.append("Even a zero fee misses the net floor.")
    if details:
        a,b = (arms[key] for key in ("treated","control"))
        x,y = (g["variance"]/g["n"] for g in (a,b))
        df = est["df"]
        lines += ["",f"Variance / n   priority {x:.15g}    standard {y:.15g}",
                  f"SE {sqrt(x+y):.15g}    Welch df {df:.15g}    t multiplier {t.ppf(.975,df):.15g}",
                  "Limits = difference of means ± multiplier × SE. Subtract the fee from both limits.",
                  f"Gross lower bound {est['ci_low']!r}"]
        if valid:
            lines.append(f"Revised net lower bound {est['ci_low']-revised!r}")
    lines += ["","Review only. No raw outcomes replayed. Confirm measurement, follow-up, randomization,",
              "independence and the single planned analysis separately."]
    return "\n".join(lines)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("path",type=Path)
    for name in ("original","revised","minimum"):
        cli.add_argument(name,type=float)
    cli.add_argument("--details",action="store_true")
    print(read(**vars(cli.parse_args())))
