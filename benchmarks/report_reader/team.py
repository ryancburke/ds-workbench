"""Independent team Python reader for the same fixed-horizon money decision."""
from math import sqrt
from scipy.stats import t
from benchmarks.first_use import team_analysis as team


def archive(ledger, data, root, override):
    """Retain the protected digest of the complete record, including any analyst note."""
    import tempfile
    from pathlib import Path
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        design = team.plan(ledger, records=tmp/"pins", unit="shop", arm="arm", treated="priority",
                           metric="margin", expected_n=800, share=.5, window_days=21, minimum=1.65)
        report = team.review(ledger, data, records=tmp/"pins", output=tmp/"report.json")
    report["override"] = override
    protected = root/"python"
    protected.mkdir()
    team.save(design, protected/"plan.json")
    team.save(team._digest(report), protected/"pin.json")
    team.save(report, root/"python.json")


def read(root, checked, details, fees):
    """Return a compact plain-text report with labeled checks and net comparisons."""
    path = root/"python.json"
    saved = team._load(path)
    design = saved["design"]
    names = {"treated":design["treated"], "control":"standard"}
    a,b = (saved["arms"][role] for role in names)
    estimate = saved["estimate"]
    error = None
    if checked:
        records = root/"python"
        try:
            if not (records/"pin.json").is_file():
                raise ValueError("Missing protected report pin. Obtain it from the custodian.")
            team.verify(root/"ledger.csv",path, records=records)
            labels = team._table(root/"ledger.csv","shop","arm",ledger=True).arm
            team._require(labels.value_counts().to_dict()=={names[k]:v["n"] for k,v in saved["arms"].items()},
                          "Different ledger counts")
        except (ValueError, KeyError, OSError) as exc:
            error = str(exc)
    if error:
        status = "HOLD · "+error
    elif checked:
        status = "Matched · independent plan, protected report digest, full assignment ledger and Welch arithmetic."
    else:
        status = "Unverified. Check the protected records before relying on this report."
    lines = ["Team Python · 21-day margin per assigned shop · priority minus standard",status]
    if saved["override"]:
        note = saved["override"]
        lines.extend(["Decision on hold · Analyst override", note["action"], note["reason"]])
    for key, label in names.items():
        arm = saved["arms"][key]
        lines.append(f'{label} ({key}) · n {arm["n"]}, mean {arm["mean"]:.9g}, variance {arm["variance"]:.9g}')
    d,lo,hi = (estimate[key] for key in ("effect","ci_low","ci_high"))
    lines += [f'Gross {d:.9g} [95% Welch interval {lo:.9g}, {hi:.9g}] · registered minimum {design["minimum"]}',
              "Saved lower bound "+("meets" if lo>=design["minimum"] else "falls below")+" the gross floor.",
              "The original outcome rows are unavailable. Confirm follow-up, measurement, randomization, "
              "independence and a single prespecified analysis separately."]
    if details:
        x,y = (g["variance"]/g["n"] for g in (a,b))
        se = sqrt(x+y)
        df = (x+y)**2/(x*x/(a["n"]-1)+y*y/(b["n"]-1))
        lines += [f'Variance / n · priority {x:.12g}, standard {y:.12g}',
                  f'SE {se:.12g} · Welch df {df:.12g} · t multiplier {t.ppf(.975,df):.12g}',
                  "Two-sided 95% limits = difference ± multiplier × SE. Review the saved assumptions separately."]
    if fees:
        if error or not checked or saved["override"]:
            lines.append("Fee comparison unavailable. Require matched records and no hold.")
        else:
            lines.append("Separate scenario. One fixed fee per assigned priority shop. Gross target unchanged.")
            for tag,fee in zip(["Original","Revised"],fees[:2]):
                result = "meets" if lo-fee >= fees[2] else "falls below"
                lines.append(f"{tag} fee {fee:g} · net {d-fee:.9g} [95% {lo-fee:.9g}, {hi-fee:.9g}] "
                             f"· lower bound {result} the separate net floor {fees[2]:g}")
    return "\n".join(lines)
