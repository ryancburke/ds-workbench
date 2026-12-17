"""Resolve human runs by dataset and target before assessing a workflow."""
from ds_workbench.core.readiness import CHECK_LABEL, check_state

SCOPED = ("data_quality", "leakage_detector", "feature_engineering", "model_selector", "causal_inference")


def human(run):
    return isinstance(run, dict) and run.get("source") != "simulation" and not run.get("label", "").startswith("[Agent]")


def latest_runs(store, skill):
    """Last attempt per exact label, including failures that supersede a prior clean run."""
    runs = {}
    for run in (store or {}).get(skill) or []:
        if human(run):
            runs[run.get("label", "")] = run
    return runs


def current_run(store, skill, label):
    run = latest_runs(store, skill).get(label)
    if not run or run.get("status") != "complete" or run_error(skill, run.get("result")):
        return None
    return run


def run_error(skill, result):
    if not result:
        return "The check returned no result."
    check = check_state(skill, result)
    return check.get("error") if check["state"] == "failed" else None


def latest_results(store):
    """Preserve the most severe check across datasets. Missing checks never transfer."""
    out, scopes = {}, {}
    datasets = set(((store or {}).get("session") or {}).get("datasets") or [])
    priority = {"clean": 0, "caution": 1, "failed": 2, "blocked": 3}
    for skill in (*CHECK_LABEL, "eda"):
        for label, run in latest_runs(store, skill).items():
            result = run.get("result")
            if run.get("status") != "complete" or not result:
                result = {"error": run.get("error") or "Run failed or returned no result"}
            if skill in SCOPED:
                name = run.get("dataset") or label.partition(" → ")[0].partition(": ")[0]
                if not name and len(datasets) == 1:
                    name = next(iter(datasets))
                if name:
                    datasets.add(name)
                    scopes.setdefault(name, {}).setdefault(skill, set()).add(label)
            if skill not in out or priority[check_state(skill, result)["state"]] >= priority[check_state(skill, out[skill])["state"]]:
                out[skill] = result

    gaps, target_mismatch = [], False
    for name in sorted(datasets):
        checks = scopes.get(name, {})
        if "data_quality" not in checks:
            gaps.append(f"{name} needs a quality check")
        modelling = checks.get("feature_engineering", set()) | checks.get("model_selector", set())
        leaks = checks.get("leakage_detector", set())
        target_mismatch |= bool(modelling - leaks)
        if ("causal_inference" not in checks and not leaks) or modelling - leaks:
            gaps.append(f"{name} needs a matching leakage check")
    if gaps and (len(datasets) > 1 or target_mismatch):
        out["coverage"] = {"error": ". ".join(gaps)}
    return out
