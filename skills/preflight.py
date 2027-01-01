"""
Pre-flight training readiness check.

Checks data quality, leakage and any additional requirements and results
from the current session. No API calls.

Usage (standalone):
    dq  = data_quality.assess(df, "orders")
    ld  = leakage_detector.check(df, "churned")
    pf  = preflight.check(dq, ld)

Usage (with session — pulls results automatically):
    pf  = preflight.check(session=session)
"""
from __future__ import annotations
from ds_workbench.core.readiness import CHECK_LABEL, MODELLING_CHECKS, assess
from skills.result import SkillResult


def check(
    dq_result=None,
    leakage_result=None,
    session=None,
    confirmations: list | None = None,
) -> SkillResult:
    """Assess readiness for model training. Data quality and leakage are required.

    Pass one or both results directly or use a WorkflowSession. Session mode
    considers all current results, declared requirements and confirmations.
    Explicit results or confirmations override their counterparts for this call only.
    """
    if session is None and dq_result is None and leakage_result is None:
        return SkillResult(
            {"error": "Provide at least one of dq_result, leakage_result, or session."},
            skill="preflight",
        )

    results = {}
    declared = ()
    if session is not None:
        # Refresh the frame and design once, even when both training inputs are supplied.
        state = session._state()
        results = state["results"]
        declared = session.required_checks or ()
        if confirmations is None:
            confirmations = state["confirmations"]
    if dq_result is not None:
        results["data_quality"] = dq_result
    if leakage_result is not None:
        results["leakage_detector"] = leakage_result

    readiness = assess(results, declared=(*declared, *MODELLING_CHECKS), confirmations=confirmations)
    checks = readiness["checks"]
    dq_result = results.get("data_quality")
    leakage_result = results.get("leakage_detector")
    dq_score = dq_result.get("overall_score") if isinstance(dq_result, dict) and not dq_result.get("error") else None

    cleared = []
    if checks["data_quality"]["state"] == "clean":
        cleared.append(f"Data quality{f' score {dq_score}/100' if dq_score is not None else ''} — no blocking issues")
    if checks["leakage_detector"]["state"] == "clean":
        n = len(checks["leakage_detector"]["confirmed"])
        cleared.append("No unconfirmed leakage" + (f" — {n} column{'s' if n != 1 else ''} confirmed available "
                                                   "by a person" if n else ""))
    for skill, check_result in checks.items():
        if skill not in MODELLING_CHECKS and skill in CHECK_LABEL and check_result["state"] == "clean":
            cleared.append(f"{CHECK_LABEL[skill]} — no blocking issues")

    return SkillResult(
        {
            "verdict":           readiness["status"],
            "blockers":          [{"source": b["source"], "column": b["column"], "reason": b["issue"],
                                   "action": b["action"]} for b in readiness["blockers"]],
            "cautions":          [{"source": c["source"], "column": c["column"], "reason": c["issue"]}
                                  for c in readiness["cautions"]],
            "missing":           readiness["missing"],
            "failed":            readiness["failed"],
            "cleared":           cleared,
            "confirmed":         readiness["confirmed"],
            "leakage_caveat":    (leakage_result or {}).get("caveat", "") if isinstance(leakage_result, dict) else "",
            "summary":           readiness["summary"],
            "dq_score":          dq_score,
            "dq_available":      checks["data_quality"]["state"] not in ("missing", "failed"),
            "leakage_available": checks["leakage_detector"]["state"] not in ("missing", "failed"),
        },
        skill="preflight",
    )
