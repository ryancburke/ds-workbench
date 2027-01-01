"""Check pandas DataFrames locally or begin a new experiment with ds.start().

    import ds_workbench as ds
    ds.check_quality(df)                             # Missing values, duplicates and unusual values
    ds.check_join(orders, customers, on="customer_id", how="left")
    ds.check_leakage(df, target="churned")           # Feature signals to investigate before training
    ds.preview()  # Synthetic examples, no files or credentials needed
    release = ds.open_review("review.md")  # Reuse a dashboard review without its notebook
    past = ds.open_checks("prior.ipynb")  # Inspect definitions without running cells
    rules = ds.checks(unit="id", treatment="arm")  # Reuse across frames or named indexes
    rules(df, ledger)  # Supply current data each time
    check = df.pipe(ds.audit_roster, ledger, unit="id", treatment="arm")
    check.explain()  # Inspect the rule and intermediate value for each step
    check.table  # Missing, repeated, wrong_arm, overlap and affected IDs by assigned arm
    df.pipe(ds.require_roster, ledger, unit="id", treatment="arm")  # Stop before aggregation

Use save_snapshot to preserve a numeric column by ID after an analysis.
Use verify_snapshot to check a replacement against that protected record.
These checks do not register a design or estimate an effect. For a new experiment,

    import ds_workbench as ds
    work = ds.start("ledger.csv")  # Or pass a DataFrame
    work                           # Show actions for this assignment log

To read a colleague’s report without a notebook, open the offline reader
(ds-reader) and choose their JSON. Obtain the reader independently.
Check a dashboard with check_delivery. Record a fixed plan before opening outcomes,
then review and export. To verify an inherited report after expiry use open_handoff,
recalculate the archived Welch interval or compare_pair by assigned ID.

    saved = ds.open_handoff("review.json", assignments="ledger.csv", records=trusted)
    saved.checks                   # Verification scope and unchecked source outcomes
    saved.table.value.to_dict()    # Compact values for an independent calculation
    saved.recalculate()            # Eligible group summaries only
    saved.compare_pair("a.csv", "b.csv", by_arm=True)

Get trusted records separately. Use dir(ds.advanced) for lower-level functions,
repeated follow-up and custody. Existing imports still work. No API key is needed.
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

_LOCAL = {"check_quality", "check_join", "check_leakage"}
_FRAMES = {"audit_roster", "require_roster", "save_snapshot", "verify_snapshot"}
_NOTEBOOK = {"preview", "plan", "review", "open_handoff", "check_delivery", "compare_pair"}
_EXPERIMENT = {"review_experiment", "review_registered_experiment", "review_registered_handoff", "archive_review"}
_PROTOCOL = {"AssignmentError", "register_experiment", "protocol_digest", "compare_registered_exports",
             "compare_handoff_receipt", "handoff_receipt", "receipt_digest",
             "verify_handoff_receipt", "verify_registered_export"}
_FOLLOW_UP = {"register_follow_up", "review_update", "verify_update"}
_REVISIONS = {"investigate_revision", "verify_investigation"}
_RESOLUTION = {"prepare_resolution", "resolve_revision", "verify_resolution"}
_EVIDENCE = {"start_collection", "sign_source", "sign_review", "close_round", "verify_collection"}
_FRESHNESS = {"register_trust", "RegisterStore", "FreshnessError"}
__all__ = ["start", "checks", "open_checks", "open_review", *_SKILLS, "WorkflowSession", *sorted(_NOTEBOOK | _FRAMES | _LOCAL),
           *sorted(_EXPERIMENT | _PROTOCOL | _FOLLOW_UP | _REVISIONS | _RESOLUTION | _EVIDENCE | _FRESHNESS), "core"]
__version__ = "0.5.0.dev24"


def __getattr__(name: str):
    if name in _LOCAL:
        globals()[name] = getattr(importlib.import_module("ds_workbench.data_checks"), name)
        return globals()[name]
    if name == "open_review":
        from .pandas_review import open_review
        globals()["open_review"] = open_review
        return open_review
    if name == "open_checks":
        from .check_history import open_checks
        globals()["open_checks"] = open_checks
        return open_checks
    if name == "checks":
        from .pandas_checks import checks
        globals()["checks"] = checks
        return checks
    if name == "advanced":
        return importlib.import_module("ds_workbench.advanced")
    if name == "preview":
        from .examples import preview
        globals()["preview"] = preview
        return preview
    if name == "start":
        from .notebook_start import start
        globals()["start"] = start
        return start
    if name in _FRAMES:
        globals()[name] = getattr(importlib.import_module("ds_workbench.frames"), name)
        return globals()[name]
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
    # Keep completion and help focused. Older imports and __all__ remain compatible.
    return sorted({"start", "advanced", "checks", "open_checks", "open_review", *_LOCAL, *_NOTEBOOK, *_FRAMES})
