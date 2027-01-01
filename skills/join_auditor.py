import json
import pandas as pd
from ds_workbench.core.joins import join_stats
from skills.api_retry import api_call, get_client, skill_entry, tool_input
from skills.models import THINKING_ADAPTIVE, role


_TOOL = {
    "name": "report_join_audit",
    "description": "Report join quality findings",
    "input_schema": {
        "type": "object",
        "properties": {
            "summary": {"type": "string"},
            "findings": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "issue_type": {
                            "type": "string",
                            "enum": [
                                "fan_out", "unmatched_keys", "many_to_many",
                                "null_keys", "duplicate_keys", "type_mismatch", "safe",
                            ],
                        },
                        "severity": {"type": "string", "enum": ["critical", "warning", "info"]},
                        "description": {"type": "string"},
                        "recommendation": {"type": "string"},
                    },
                    "required": ["issue_type", "severity", "description", "recommendation"],
                },
            },
        },
        "required": ["summary", "findings"],
    },
}


@skill_entry("join_auditor")
def audit(
    left_df: pd.DataFrame,
    right_df: pd.DataFrame,
    join_keys: list[str],
    join_type: str = "inner",
    left_name: str = "left",
    right_name: str = "right",
    session=None,
    *,
    semantics: str = "sql",
) -> dict:
    """Audit the proposed join. Use semantics="pandas" for DataFrame.merge null matching."""
    try:
        return _audit(left_df, right_df, join_keys, join_type, left_name, right_name, session,
                      semantics=semantics)
    except Exception as exc:
        from skills.result import SkillResult
        return SkillResult({"error": str(exc)}, skill="join_auditor")


def _audit(
    left_df: pd.DataFrame,
    right_df: pd.DataFrame,
    join_keys: list[str],
    join_type: str = "inner",
    left_name: str = "left",
    right_name: str = "right",
    session=None,
    *,
    semantics: str = "sql",
) -> dict:
    # Exact counts from per-key counts; the join itself is never built (a many-to-many join
    # can be far larger than either table)
    stats = join_stats(left_df, right_df, join_keys, join_type, left_name, right_name, semantics=semantics)
    verdict, reasons = stats.pop("verdict"), stats.pop("verdict_reasons")
    null_rule = ("pandas · nulls match in the same key positions when the remaining keys match"
                 if stats["null_keys_match"] else "SQL/Spark · null keys never match")

    _prompt = f"""You are a senior data engineer auditing a join operation.

Join statistics ({null_rule}):
{json.dumps(stats, indent=2)}

Verdict (set from the statistics): {verdict}{" — " + "; ".join(reasons) if reasons else ""}

The verdict is fixed by the numbers above. Your job is to explain what is wrong and how to
fix it. Report each problem the statistics show:
1. Fan-out: fan_out_factor is rows produced per matched left row; above 1 means duplicate keys
   on the right multiply rows (max_rows_from_one_key shows the worst key)
2. Compare the left and right match percentages. A left join keeps unmatched rows with missing values.
   Report left_rows_dropped separately. Fan-out can hide row loss in an inner join.
3. Explain nulls for the selected semantics and flag any difference in output size between pandas and SQL.
4. Many-to-many keys, which inflate any aggregation done after the join
Make severities consistent with the verdict: critical for what makes it dangerous, warning for
what makes it need review.

For each recommendation give a concrete, non-destructive check first. Avoid silently removing
rows or choosing an arbitrary copy. Examples:
- fan_out: Inspect repeated keys with `{right_name}.loc[{right_name}.duplicated(subset={join_keys}, keep=False)]`
- unmatched_keys: Compare the key types and check whether each row should have a match.
- null_keys: Count incomplete keys with `{left_name}[{stats["join_keys"]}].isna().any(axis=1).sum()`
- many_to_many: Verify the intended unit of analysis and aggregation rule before combining rows.
Reference the actual table names ({left_name}, {right_name}) and key columns ({join_keys}) in every recommendation."""

    # Pass 1: reason with extended thinking
    _r1 = api_call(
        get_client().messages.create,
        **role("analysis"),
        max_tokens=12000,
        thinking=THINKING_ADAPTIVE,
        messages=[{"role": "user", "content": _prompt}],
    )
    _analysis = next((b.text for b in _r1.content if b.type == "text"), "")
    if not _analysis.strip():
        raise RuntimeError("join_auditor Pass 1 returned no text — aborting to avoid empty structured output")

    # Pass 2: format into structured output
    response = api_call(
        get_client().messages.create,
        **role("structured"),
        max_tokens=2048,
        tools=[_TOOL],
        tool_choice={"type": "tool", "name": "report_join_audit"},
        messages=[
            {"role": "user", "content": _prompt},
            {"role": "assistant", "content": _analysis},
            {"role": "user", "content": "Now report your findings using the report_join_audit tool."},
        ],
    )
    result = tool_input(response, _TOOL["name"])
    result["overall_verdict"] = verdict
    result["verdict_reasons"] = reasons
    result["row_count_change"] = {k: stats[k] for k in (
        "left_rows", "right_rows", "result_rows", "fan_out_factor", "row_ratio",
        "left_rows_dropped", "left_rows_dropped_pct", "many_to_many_keys",
        "matched_left_rows", "matched_right_rows", "left_match_pct", "right_match_pct",
        "semantics", "null_keys_match", "sql_result_rows", "pandas_result_rows", "pandas_null_pairs")}
    from skills.result import SkillResult
    sr = SkillResult(result, skill="join_auditor")
    if session is not None:
        session.register("join_auditor", sr)
    return sr
