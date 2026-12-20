"""Review a two-arm experiment in a notebook. Begin with ds.start().

    import ds_workbench as ds
    ds.start()                         # Choose a task without opening a file
    work = ds.start("allocation.csv")   # Independent assignment log or DataFrame
    work                               # Show the next calls for this ledger

Use check_delivery for a provisional dashboard. Use plan before opening outcomes,
review after a restart, or open_handoff to check a colleague's report. No API key
or network connection is needed. Earlier data science skills still load on demand.
"""
import importlib

_SKILLS = {
    "data_quality": "skills.data_quality",
    "eda": "skills.eda",
    "join_auditor": "skills.join_auditor",
    "nl_to_spark": "skills.nl_to_spark",
    "mlops_reviewer": "skills.mlops_reviewer",
    "model_selector": "skills.model_selector",
    "leakage_detector": "skills.leakage_detector",
    "feature_engineering": "skills.feature_engineering",
    "preflight": "skills.preflight",
    "experiment_tracker": "skills.experiment_tracker",
    "causal_inference": "skills.causal_inference",
    "problem_framer": "skills.problem_framer",
    "data_scout": "skills.data_scout",
    "data_verification": "skills.data_verification",
    "decision_synthesis": "skills.decision_synthesis",
}

_NOTEBOOK = {"plan", "review", "open_handoff", "check_delivery"}
_EXPERIMENT = {"review_experiment", "review_registered_experiment", "review_registered_handoff", "archive_review"}
_PROTOCOL = {"AssignmentError", "register_experiment", "protocol_digest", "compare_registered_exports",
             "compare_handoff_receipt", "handoff_receipt", "receipt_digest",
             "verify_handoff_receipt", "verify_registered_export"}
_FOLLOW_UP = {"register_follow_up", "review_update", "verify_update"}
_REVISIONS = {"investigate_revision", "verify_investigation"}
_RESOLUTION = {"prepare_resolution", "resolve_revision", "verify_resolution"}
_EVIDENCE = {"start_collection", "sign_source", "sign_review", "close_round", "verify_collection"}
_FRESHNESS = {"register_trust", "RegisterStore", "FreshnessError"}
__all__ = ["start", *_SKILLS, "WorkflowSession", *sorted(_NOTEBOOK),
           *sorted(_EXPERIMENT | _PROTOCOL | _FOLLOW_UP | _REVISIONS | _RESOLUTION | _EVIDENCE | _FRESHNESS), "core"]
__version__ = "0.5.0.dev5"


def __getattr__(name: str):
    if name == "start":
        from .notebook_start import start
        globals()["start"] = start
        return start
    if name in _NOTEBOOK:
        globals()[name] = getattr(importlib.import_module("ds_workbench.notebook"), name)
        return globals()[name]
    if name in _FRESHNESS:
        globals()[name] = getattr(importlib.import_module("ds_workbench.freshness"), name)
        return globals()[name]
    if name in _EVIDENCE:
        globals()[name] = getattr(importlib.import_module("ds_workbench.evidence"), name)
        return globals()[name]
    if name in _RESOLUTION:
        globals()[name] = getattr(importlib.import_module("ds_workbench.resolution"), name)
        return globals()[name]
    if name in _REVISIONS:
        globals()[name] = getattr(importlib.import_module("ds_workbench.revisions"), name)
        return globals()[name]
    if name in _FOLLOW_UP:
        globals()[name] = getattr(importlib.import_module("ds_workbench.follow_up"), name)
        return globals()[name]
    if name in _EXPERIMENT or name in _PROTOCOL:
        module = "ds_workbench.experiment" if name in _EXPERIMENT else "ds_workbench.core.protocol"
        globals()[name] = getattr(importlib.import_module(module), name)
        return globals()[name]
    if name in _SKILLS:
        module = importlib.import_module(_SKILLS[name])
        globals()[name] = module
        return module
    if name == "WorkflowSession":
        from skills.session import WorkflowSession
        globals()[name] = WorkflowSession
        return WorkflowSession
    if name == "core":
        return importlib.import_module("ds_workbench.core")
    raise AttributeError(f"module 'ds_workbench' has no attribute {name!r}")


def __dir__():
    # help() and notebook completion may getattr every name in dir(). Avoid
    # importing optional assistants and their configuration just to list the API.
    optional = set(_SKILLS) | {"WorkflowSession"}
    return sorted(name for name in __all__ if name not in optional or name in globals())
