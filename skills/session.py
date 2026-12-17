"""
WorkflowSession — optional context object for multi-skill DS workflows.

Pass the same session instance to each skill call. Skills will:
  - Warn in their notebook output if recommended prerequisites haven't run yet.
  - Automatically read prior-skill findings so you don't have to pass them explicitly.
  - Register their own result so downstream skills can use it.

Usage in a Databricks notebook::

    from ds_workbench import WorkflowSession, data_quality, leakage_detector
    from ds_workbench import feature_engineering, model_selector

    session = WorkflowSession()

    dq = data_quality.assess(df, "sales", session=session)
    ld = leakage_detector.check(df, "churn", session=session)   # reads DQ automatically
    fe = feature_engineering.suggest(df, "churn", session=session)  # reads LD automatically
    ms = model_selector.select(df, "churn", session=session)    # reads DQ + LD automatically

Skills used without a session continue to work exactly as before.
"""
from __future__ import annotations

from copy import deepcopy

# skill → skills that should run before it
_PREREQS: dict[str, list[str]] = {
    "leakage_detector":    ["data_quality"],
    "feature_engineering": ["data_quality", "leakage_detector"],
    "model_selector":      ["data_quality", "leakage_detector"],
}

# Suggested one-liner per skill for the warning hint
_HINT: dict[str, str] = {
    "data_quality":     "data_quality.assess(df, table_name, session=session)",
    "leakage_detector": "leakage_detector.check(df, target_col, session=session)",
    "eda":              "eda.analyze(df, table_name, session=session)",
    "join_auditor":     "join_auditor.audit(left_df, right_df, keys, session=session)",
}


class WorkflowSession:
    """
    Lightweight context object that links skill calls in a DS workflow.

    Skills register their results here and read prior findings from it,
    enabling automatic cross-skill context and prerequisite warnings.

    Args:
        context: Plain-English description of the business question or task
            (e.g. "Investigating Q3 revenue shortfall by region").
            Skills that accept a ``context`` parameter will use this
            automatically when no explicit value is passed.

    Example::

        session = WorkflowSession(context="Predicting customer churn for Q4 retention campaign")
        dq = data_quality.assess(df, "customers", session=session)
        eda_result = eda.analyze(df, "customers", session=session)  # focuses on churn drivers
    """

    def __init__(self, context: str = "", *, datasets: list[str] | None = None, persist: bool = True,
                 prediction_point: str = "", column_notes: dict[str, str] | None = None,
                 required_checks: list[str] | None = None) -> None:
        """
        Args:
            context: The business question (shown on the team Sessions page).
            datasets: Tables this session is about (used to compare with earlier sessions).
            persist: Save the session for the team Sessions page (best effort; never raises).
            prediction_point: When the model will score, e.g. "1st of each month, predicting
                churn in the next 30 days". Leakage checks use it to reason about timing.
            column_notes: When/how columns are recorded, e.g. {"tickets_mtd": "opened 1st-14th"}.
            required_checks: Checks this work must pass, e.g. ["data_quality", "causal_inference"]
                for a causal question. Default: inferred from what runs. Modelling skills always
                add data quality + leakage (see ds_workbench.core.readiness.required_checks).
        """
        from ds_workbench.core.readiness import required_checks as _validate
        import uuid
        self._results: dict[str, object] = {}
        self.context = context
        self.id = f"nb_{uuid.uuid4().hex[:10]}"
        self.datasets = list(datasets or [])
        self.persist = persist
        self._prediction_point = (prediction_point or "").strip()
        self.column_notes = dict(column_notes or {})
        self.confirmations: list[dict] = []
        self.spec: dict | None = None
        self.scout: dict | None = None
        self.selection: dict | None = None
        self.analysis_table = None            # the DataFrame you built from the plan's recipe
        self._method_override = None
        self._frame_hash = None
        self._assignment_log = None
        self.revision = 0
        self._declared = list(required_checks or [])
        self._decision: dict | None = None
        self._basis = None
        self.required_checks = list(required_checks) if required_checks is not None else None
        if self.required_checks is not None:
            _validate({}, self.required_checks)      # fail fast on an unknown or empty list
        self._runs: list[dict] = []

    def _requirements(self):
        from ds_workbench.core.problem_spec import required_checks
        planned = required_checks(self.spec) if self.spec else ()
        extra = (self.spec or {}).get("required_checks") or []
        checks = [*self._declared, *planned, *extra]
        if self.selection:
            checks.extend(("data_quality", "data_verification"))
        self.required_checks = list(dict.fromkeys(checks)) or None

    def _invalidate(self, *, discard_table=False, discard_verification=False):
        self.revision += 1
        self._basis = None
        self._assignment_log = None
        self.decision = None
        self.confirmations.clear()
        verified = self._results.get("data_verification")
        self._results.clear()
        if verified is not None and not discard_verification:
            self._results["data_verification"] = verified
        if discard_table:
            self.analysis_table = None
            self._frame_hash = None

    def bind_frame(self, df):
        """Keep results for exactly one DataFrame snapshot, including direct skill calls."""
        from ds_workbench.core.experiment import frame_digest
        digest = frame_digest(df)
        if self._frame_hash != digest:
            self._invalidate()
            self._frame_hash = digest
        self.analysis_table = df

    def _design(self):
        # Exclude sign-off metadata so that confirming an unchanged specification
        # can retain results. Detect edits to the question or assignment in place.
        spec = {k: v for k, v in (self.spec or {}).items()
                if k not in {"note", "status", "confirmed_by", "confirmed_at"}}
        return spec, self.selection, self.datasets, self.column_notes

    def _ensure_current(self):
        previous = self.revision
        if self._basis is not None and self._basis != self._design():
            self._invalidate(discard_table=True, discard_verification=True)
            self._requirements()
        if self.analysis_table is not None:
            self.bind_frame(self.analysis_table)
        if self._assignment_log is not None:
            from ds_workbench.core.experiment import frame_digest
            log, prior = self._assignment_log
            if frame_digest(log) != prior:
                self._invalidate()
        if self.persist and self.revision != previous:
            self._save()

    @property
    def decision(self):
        self._ensure_current()
        return deepcopy(self._decision)

    @decision.setter
    def decision(self, value):
        self._decision = value

    @property
    def prediction_point(self):
        return self._prediction_point

    @prediction_point.setter
    def prediction_point(self, value):
        value = (value or "").strip()
        if value != self._prediction_point:
            self._prediction_point = value
            self._invalidate()
            if self.persist:
                self._save()

    @property
    def method_override(self):
        return self._method_override

    @method_override.setter
    def method_override(self, value):
        if value not in (None, "analyze", "did"):
            raise ValueError("method_override must be analyze, did or None")
        if value != self._method_override:
            self._method_override = value
            self._invalidate(discard_table=True)
            if self.persist:
                self._save()

    # ── Problem spec (problem_framer.frame drafts it; a person confirms it) ────

    def set_spec(self, spec: dict) -> None:
        """Attach a ProblemSpec (called by problem_framer.frame). Its required checks become
        this session's declared checks; its question becomes the context if none was set."""
        self._invalidate(discard_table=True, discard_verification=True)
        self.selection = self.scout = self._method_override = None
        auto_context = not self.context or self.context == (self.spec or {}).get("question")
        self.spec = None if spec.get("error") else deepcopy(dict(spec))
        self._requirements()
        if auto_context:
            self.context = (self.spec or {}).get("question", "")
        if self.persist:
            self._save()

    def set_scout(self, report: dict) -> None:
        """Attach a Data Scout report (called by data_scout.scout)."""
        self._invalidate(discard_table=True, discard_verification=True)
        self.selection = None
        self.scout = None if report.get("error") else deepcopy(dict(report))
        self._requirements()
        if self.persist:
            self._save()

    # ── Investigation plan (ds_workbench.core.plan) ────────────────────────────

    def _state(self) -> dict:
        self._ensure_current()
        df = self.analysis_table
        return {"confirmations": self.confirmations, "method_override": self.method_override,
                "revision": self.revision, "spec": self.spec, "scout": self.scout, "selection": self.selection,
                "results": dict(self._results), "decision": self._decision,
                "analysis_table": ({"name": "analysis_table", "columns": list(df.columns), "rows": len(df), "data_digest": self._frame_hash}
                                   if df is not None else None)}

    def plan(self):
        """The investigation plan for this session's question: ordered steps with their status,
        the causal method (if any) and why, the analysis-table recipe and column contract, and
        the next action. Its mandatory checks are declared as this session's required checks."""
        from ds_workbench.core.plan import build_plan
        from skills.result import SkillResult
        p = build_plan(self._state())
        return SkillResult(p, skill="investigation_plan")

    def next(self) -> dict:
        """The next action, as text: run a step, do a human step, fix a failure, or done."""
        return self.plan()["next"]

    def run_next(self, df=None, **kwargs):
        """Run the plan's next step.

        Model steps run with arguments taken from the plan (spec, contract, selection); pass
        keyword arguments to override them. The two human steps stay human: select tables with
        select_tables(); build the analysis table from the recipe and pass it here as df.
        """
        p = self.plan()
        nxt = p["next"]
        step = next((s for s in p["steps"] if s["id"] == nxt["step"]), None)
        if step is None:
            raise ValueError(nxt["text"])
        if nxt["kind"] in ("fix", "stop"):
            raise ValueError(nxt["text"])
        if step["id"] == "select":
            raise ValueError("Choosing tables is your call: session.select_tables([...], note=...)")
        if step["id"] == "assemble":
            if df is None:
                raise ValueError("Build the analysis table from the plan's recipe, then run_next(df)")
            return self.set_analysis_table(df)
        return _run_step(self, step, p, df, kwargs)

    def decide(self, inputs: dict | None = None):
        """Decision summary: status computed in code (is the evidence enough?), plus a narrative
        where every claim cites the evidence. Works at any point — "insufficient evidence" is a
        valid result. inputs (optional): cost, units, value_per_outcome_unit, roi_threshold."""
        from skills.decision_synthesis import synthesize
        return synthesize(session=self, inputs=inputs)

    def set_decision(self, result: dict) -> None:
        self.decision = None if result.get("error") else deepcopy(dict(result))
        if self.persist:
            self._save()

    def set_analysis_table(self, df):
        """Register the analysis table you built; its columns must meet the plan's contract."""
        from ds_workbench.core.plan import build_plan
        state = self._state()
        state["analysis_table"] = {"name": "analysis_table", "columns": list(df.columns), "rows": len(df)}
        p = build_plan(state)
        missing = [v for v in p["contract"].values() if not v.startswith("<") and " " not in v
                   and v not in df.columns]
        if missing:
            raise ValueError(f"The analysis table is missing contract column(s) {missing}; "
                             f"expected: {p['contract']}")
        self.bind_frame(df)
        if self.persist:
            self._save()
        return self.plan()

    def select_tables(self, tables: list[str], note: str = "") -> dict:
        """Choose which tables to verify and analyse (your call, not the scout's). Recorded
        with who and when; tables the scout rejected or never listed are allowed but flagged."""
        from datetime import datetime, timezone
        from skills import usage
        from skills.api_retry import _call_ctx
        tables = list(dict.fromkeys(t for t in ([tables] if isinstance(tables, str) else tables) if t))
        if not tables:
            raise ValueError("select at least one table")
        rec = {c["table"]: c["recommendation"] for c in (self.scout or {}).get("candidates", [])}
        self._invalidate(discard_table=True, discard_verification=True)
        self.selection = {
            "tables": tables, "note": note, "user": usage.current_user(dict(_call_ctx.get())),
            "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "outside_shortlist": [t for t in tables if rec.get(t) in (None, "reject")] if self.scout else [],
        }
        self._requirements()
        if self.persist:
            self._save()
        return deepcopy(self.selection)

    def confirm_spec(self, note: str = "", *, protocol_sha256: str | None = None) -> dict:
        """Confirm the problem spec as the definition of this work (recommended before data
        discovery). For a registered experiment, pin the independently recorded
        digest to this question before running checks. Only a person confirms a spec."""
        from ds_workbench.core.problem_spec import confirm
        from skills import usage
        from skills.api_retry import _call_ctx
        if not self.spec:
            raise ValueError("No problem spec yet: run problem_framer.frame(question, session=session) first")
        if protocol_sha256 is not None:
            from ds_workbench.core.protocol import is_digest
            if not is_digest(protocol_sha256):
                raise ValueError("Supply the recorded protocol SHA-256.")
            self.spec["protocol_sha256"] = protocol_sha256
        self.decision = None
        self.spec = confirm(self.spec, user=usage.current_user(dict(_call_ctx.get())), note=note)
        self._ensure_current()
        if self.persist:
            self._save()
        return self.spec

    # ── Availability confirmations (the user's judgment, never the model's) ───

    def confirm_available(self, columns, *, note: str, dataset: str = "") -> list[dict]:
        """Record that you have checked these columns exist at the prediction point.

        A confirmed column no longer blocks readiness; its leakage finding shows as info with
        your name, the time and your note. The confirmation applies only to this dataset and
        this session's prediction point: if either changes, the finding blocks again.

        Args:
            columns: A column name or a list of them.
            note: Required — how you know (e.g. "snapshot taken at 00:00 on the 1st; verified
                in the pipeline DAG").
            dataset: The table; defaults to the session's dataset when it has exactly one.

        Example::

            session.confirm_available("tickets_mtd", note="Counted up to the prediction date; see ETL job 42")
        """
        from ds_workbench.core.readiness import make_confirmation
        from skills import usage
        from skills.api_retry import _call_ctx

        if not self.prediction_point:
            raise ValueError("Set a prediction point first (WorkflowSession(prediction_point=...)): "
                             "availability only means something relative to when the model scores.")
        if not dataset:
            ld = self.get_result("leakage_detector") or {}
            dataset = ld.get("dataset") or (self.datasets[0] if len(self.datasets) == 1 else "")
        if not dataset:
            raise ValueError("Say which dataset these columns are in: confirm_available(..., dataset='...')")
        user = usage.current_user(dict(_call_ctx.get()))
        new = [make_confirmation(c, dataset=dataset, prediction_point=self.prediction_point,
                                 note=note, user=user)
               for c in ([columns] if isinstance(columns, str) else list(columns))]
        self.decision = None
        self.confirmations.extend(new)
        if self.persist:
            self._save()
        return new

    # ── Registration ──────────────────────────────────────────────────────────

    def register(self, skill: str, result, *, assignments=None) -> None:
        """Record a completed skill result. Called automatically by each skill."""
        from datetime import datetime, timezone
        from skills.api_retry import _call_ctx
        self._ensure_current()
        self.decision = None
        if skill == "data_verification":
            self._invalidate(discard_table=True, discard_verification=True)
            self._requirements()
        if skill in ("data_quality", "leakage_detector"):
            for name in ("feature_engineering", "model_selector"):
                self._results.pop(name, None)
        if skill == "causal_inference":
            from ds_workbench.core.experiment import frame_digest
            self._assignment_log = ((assignments, frame_digest(assignments))
                                    if assignments is not None else None)
        self._basis = deepcopy(self._design())
        self._results[skill] = deepcopy(result)
        # Skills register from inside their run, so the run_id is in the call context
        run_id = result.get("run_id") or _call_ctx.get().get("run_id")
        self._runs.append({"skill": skill, "revision": self.revision, "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                           "status": "error" if result.get("error") else "complete",
                           "run_id": run_id, "label": skill})
        if self.persist:
            self._save()

    def _save(self) -> None:
        try:
            from skills import team_sessions, usage
            from skills.api_retry import _call_ctx
            team_sessions.save_session(
                self.id, owner=usage.current_user(dict(_call_ctx.get())), question=self.context,
                datasets=self.datasets, results=dict(self._results), runs=self._runs, source="notebook",
                prediction_point=self.prediction_point, confirmations=self.confirmations,
                required_checks=self.required_checks, spec=self.spec, scout=self.scout,
                selection=self.selection, analysis_table=self._state()["analysis_table"],
                decision=self._decision, method_override=self.method_override, revision=self.revision)
        except Exception:
            pass  # persistence must never break an analysis

    # ── Lookup ────────────────────────────────────────────────────────────────

    def has_run(self, skill: str) -> bool:
        self._ensure_current()
        return skill in self._results

    def get_result(self, skill: str):
        """Return the most recent result for a skill, or None."""
        self._ensure_current()
        return deepcopy(self._results.get(skill))

    def get_findings(self, skill: str) -> list:
        """Return the findings list from a prior skill run, or []."""
        r = self.get_result(skill)
        return list(r.get("findings", [])) if r else []

    # ── Prerequisite warnings ─────────────────────────────────────────────────

    def prerequisite_warnings(self, current_skill: str) -> list[str]:
        """
        Return a list of HTML warning strings for missing prerequisites.
        Empty list when all prerequisites have been satisfied.
        Called by each skill before it runs.
        """
        required = _PREREQS.get(current_skill, [])
        missing  = [s for s in required if not self.has_run(s)]
        if not missing:
            return []

        warnings = []
        current_label = current_skill.replace("_", " ").title()
        for skill in missing:
            friendly = skill.replace("_", " ").title()
            hint     = _HINT.get(skill, f"{skill}.(…, session=session)")
            warnings.append(
                '<div style="background:#fffde7;border-left:4px solid #f9a825;'
                'padding:8px 12px;font-size:12px">'
                f'<strong style="color:#e65100">⚡ Run {friendly} first</strong><br>'
                '<span style="color:#5d4037;font-size:11px">'
                f'{current_label} produces better results with {friendly} context. '
                f'Add before this call: '
                f'<code style="background:#fef9e7;padding:1px 5px;border-radius:3px">'
                f'{hint}</code>'
                '</span></div>'
            )
        return warnings

    # ── Session digest ────────────────────────────────────────────────────────

    def digest(self):
        """Return a single consolidated SkillResult summarising all skill runs.

        Surfaces blockers, cautions, cleared checks, and a recommended next
        step.  No API call — instant synthesis of already-computed results.

        Example::

            dq = data_quality.assess(df, "customers", session=session)
            ld = leakage_detector.check(df, "churn",   session=session)
            ms = model_selector.select(df, "churn",    session=session)
            session.digest()   # ← renders consolidated view
        """
        from skills.result import SkillResult

        self._ensure_current()
        if not self._results and not self.revision:
            return SkillResult(
                {"error": "No skills have been run in this session yet."},
                skill="session_digest",
            )
        data = build_digest(dict(self._results), confirmations=self.confirmations,
                            required_checks=self.required_checks)
        return SkillResult(data, skill="session_digest")

    # ── Repr ──────────────────────────────────────────────────────────────────

    def __repr__(self) -> str:
        ran = list(self._results.keys())
        ctx = f" | context: '{self.context}'" if self.context else ""
        return f"WorkflowSession({len(ran)} completed: {', '.join(ran) or 'none'}{ctx})"


def _run_step(session, step: dict, plan: dict, df, overrides: dict):
    """Call the skill a plan step names, with arguments from the plan; overrides win."""
    from ds_workbench.core.problem_spec import primary_question
    sk = step["skill"]
    spec = session.spec or {}
    question = spec.get("question") or session.context
    table = session.analysis_table if df is None else df
    if sk == "frame":
        from skills.problem_framer import frame
        return frame(overrides.pop("question", question), session=session, **overrides)
    if sk == "scout":
        from skills.data_scout import scout
        return scout(session=session, **overrides)
    if sk == "data_verification":
        from skills.data_verification import verify
        return verify(session=session, **overrides)
    if sk == "decision_synthesis":
        return session.decide(inputs=overrides.pop("inputs", None))
    if table is None:
        raise ValueError("No analysis table yet: build it from the plan's recipe and run_next(df)")
    if sk == "data_quality":
        from skills.data_quality import assess
        return assess(table, table_name=overrides.pop("table_name", "analysis_table"), session=session, **overrides)
    if sk == "causal_inference":
        from skills import causal_inference
        if step.get("method") == "did":
            kwargs = {"outcome_col": "outcome", "group_col": "treated_group", "time_col": "period",
                      "unit_col": "unit_id" if "unit_id" in table.columns else None, "context": question}
            kwargs.update(overrides)
            if "treatment_start" not in kwargs:
                raise ValueError("Difference-in-differences needs treatment_start: run_next(treatment_start=...)")
            return causal_inference.did(table, session=session, **kwargs)
        reserved = {"treated", "outcome", "outcome_pre"}
        randomized = step.get("randomized")
        covariates = [c for c in table.columns if c not in reserved and table[c].nunique() > 1 and not c.endswith("_id")]
        # Without randomisation the pre-period outcome is the best proxy for how units were chosen:
        # adjust for it, don't only use it for variance reduction
        if randomized is not True and "outcome_pre" in table.columns:
            covariates.append("outcome_pre")
        kwargs = {"treatment_col": "treated", "outcome_col": "outcome", "covariates": covariates,
                  "pre_outcome_col": "outcome_pre" if "outcome_pre" in table.columns else None,
                  "randomized": randomized, "context": question}
        kwargs.update(overrides)
        return causal_inference.analyze(table, session=session, **kwargs)
    target = overrides.pop("target_col", "target")
    if sk == "leakage_detector":
        from skills.leakage_detector import check
        q = primary_question(spec)
        return check(table, target, session=session, prediction_point=q.get("prediction_point", ""), **overrides)
    if sk == "feature_engineering":
        from skills.feature_engineering import suggest
        return suggest(table, target, session=session, **overrides)
    if sk == "model_selector":
        from skills.model_selector import select
        return select(table, target, session=session, **overrides)
    if sk == "eda":
        from skills.eda import analyze
        return analyze(table, table_name=overrides.pop("table_name", "analysis_table"), session=session, **overrides)
    raise ValueError(f"No runner for step {step['id']}")


# ── Standalone digest builder (used by WorkflowSession.digest and Dash card) ──

def build_digest(results: dict, confirmations: list | None = None,
                 required_checks: list | None = None) -> dict:
    """Synthesise a dict of {skill: result} into a structured digest.

    ``results`` is a plain-dict mapping of skill name → result dict; ``confirmations`` are
    people's availability confirmations (WorkflowSession.confirm_available).
    Returns a dict suitable for SkillResult(…, skill='session_digest').
    """
    from ds_workbench.core.readiness import CHECK_LABEL, assess
    readiness = assess(results, confirmations=confirmations, declared=required_checks)
    from skills.team_sessions import headline
    skills_run = [k for k, v in results.items() if v is not None]
    blockers, cautions = readiness["blockers"], readiness["cautions"]
    cleared = [{"skill": k, "summary": headline(k, results[k])} for k in skills_run
               if readiness["checks"][k]["state"] == "clean"]
    ld = results.get("leakage_detector") or {}

    # ── Overall verdict: from the readiness policy, never computed here ───────
    overall = readiness["status"]

    # ── Next step ─────────────────────────────────────────────────────────────
    ld_blockers = [b for b in blockers if b["source"] == "leakage_detector"]
    dq_blockers = [b for b in blockers if b["source"] == "data_quality"]
    if readiness["failed"]:
        f = readiness["failed"][0]
        next_step = f"Re-run {CHECK_LABEL.get(f['skill'], f['skill'])} — it failed: {f['error'][:100]}"
    elif readiness["missing"] and not blockers:
        next_step = f"Run {CHECK_LABEL.get(readiness['missing'][0], readiness['missing'][0])} — required before this is ready"
    elif ld_blockers:
        n = len(ld_blockers)
        cols = ", ".join(b["column"] for b in ld_blockers[:3] if b["column"] != "—")
        next_step = (f"Drop {n} leaking column{'s' if n > 1 else ''}{f' ({cols})' if cols else ''}, or confirm "
                     "availability with session.confirm_available(...), then re-run leakage_detector")
    elif dq_blockers:
        n = len(dq_blockers)
        next_step = f"Fix {n} critical data quality issue{'s' if n > 1 else ''} before training"
    elif blockers:
        next_step = blockers[0].get("action") or "Resolve the blocking findings before proceeding"
    elif cautions:
        next_step = "Review the flagged checks before proceeding"
    elif "causal_inference" in skills_run:
        next_step = "Review the effect interval and assumptions with session.decide()"
    else:
        next_step = "Review the evidence and confirm whether it addresses the question"

    return {
        "skills_run":      skills_run,
        "overall_verdict": overall,
        "missing":         readiness["missing"],
        "failed":          readiness["failed"],
        "blockers":        blockers,
        "cautions":        cautions,
        "cleared":         cleared,
        "confirmed":       readiness["confirmed"],
        "leakage_caveat":  ld.get("caveat", ""),
        "next_step":       next_step,
    }
