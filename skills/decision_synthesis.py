"""Deterministic, local decision reports. Only computed statements enter the report."""
from ds_workbench.core.decision import decision_readiness, report
from skills.result import SkillResult


def synthesize(session=None, inputs: dict | None = None, state: dict | None = None) -> SkillResult:
    """Summarise the current investigation, including unresolved checks and assumptions."""
    try:
        if session is not None:
            state = session._state()
        if not state:
            raise ValueError("decide() needs a session or a state")
        declared = session.required_checks if session is not None else None
        decision = decision_readiness(state, inputs, declared=declared)
        data = report(decision, state)
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        data = {"error": str(exc)}
    result = SkillResult(data, skill="decision_synthesis")
    if session is not None:
        session.set_decision(result)
    return result
