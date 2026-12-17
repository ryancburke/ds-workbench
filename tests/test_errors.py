"""Failure paths surface a clear error instead of an empty one or a made-up result."""
import json

import pytest

import databricks_client as dc
import skills.api_retry as api_retry
from skills import data_quality, eda, leakage_detector
from skills.api_retry import call_context, strict_tool, tool_input
from tests.conftest import refusal_reply, text_reply


def test_text_reply_instead_of_tool_gives_readable_error(fake_api):
    fake_api.responder = lambda kw: text_reply(kw["model"], "Here are my thoughts in prose.")
    out = eda.analyze(dc._gen_ecommerce(100), "ecommerce")
    assert "did not call report_eda" in out["error"]
    assert "prose" in out["error"]  # start of the reply is included for debugging


def test_refusal_is_raised_logged_and_tagged(fake_api):
    fake_api.responder = lambda kw: refusal_reply(kw["model"])
    with call_context(dataset="transactions_fraud"):
        out = leakage_detector.check(dc._gen_transactions_fraud(100), "is_fraud")
    assert "declined" in out["error"]

    entries = [json.loads(line) for line in api_retry.REFUSAL_LOG.read_text().splitlines()]
    assert len(entries) == 1
    entry = entries[0]
    assert entry["skill"] == "leakage_detector"
    assert entry["dataset"] == "transactions_fraud"
    assert entry["category"] == "cyber"
    assert entry["prompt"]["prompt_chars"] > 0
    assert not {"user_head", "system_head"}.intersection(entry["prompt"])
    assert "explanation" not in entry


def test_skill_entry_uses_table_name_as_dataset(fake_api):
    fake_api.responder = lambda kw: refusal_reply(kw["model"])
    data_quality.assess(dc._gen_orders_dirty(50), table_name="orders_dirty")
    entry = json.loads(api_retry.REFUSAL_LOG.read_text().splitlines()[0])
    assert (entry["skill"], entry["dataset"]) == ("data_quality", "orders_dirty")


def test_tool_input_requires_the_named_tool():
    from tests.conftest import tool_reply
    resp = tool_reply("m", "other_tool", {"a": 1})
    with pytest.raises(RuntimeError, match="did not call wanted"):
        tool_input(resp, "wanted")
    assert tool_input(tool_reply("m", "wanted", {"a": 1}), "wanted") == {"a": 1}


def test_strict_tool_moves_bounds_to_description_without_mutating():
    tool = {"name": "t", "input_schema": {"type": "object", "properties": {
        "score": {"type": "integer", "minimum": 0, "maximum": 100, "description": "Score"},
        "items": {"type": "array", "items": {"type": "object", "properties": {"x": {"type": "string"}}}},
    }}}
    strict = strict_tool(tool)
    assert strict["strict"] is True
    score = strict["input_schema"]["properties"]["score"]
    assert "minimum" not in score and "maximum" not in score
    assert "minimum=0" in score["description"] and "maximum=100" in score["description"]
    assert strict["input_schema"]["additionalProperties"] is False
    assert strict["input_schema"]["properties"]["items"]["items"]["additionalProperties"] is False
    assert "minimum" in tool["input_schema"]["properties"]["score"]  # original untouched


def test_truncated_tool_call_is_an_error_not_a_partial_result(fake_api):
    from types import SimpleNamespace as NS
    fake_api.responder = lambda kw: NS(model=kw["model"], stop_reason="max_tokens", content=[
        NS(type="tool_use", name="report_eda", input={"key_insights": []})])
    out = eda.analyze(dc._gen_ecommerce(100), "ecommerce")
    assert "cut off at max_tokens" in out["error"]


def test_skills_accept_a_prior_result_object(fake_api):
    """The notebook flow: ld = leakage.check(...); fe.suggest(df, y, leakage_findings=ld)."""
    from skills import feature_engineering
    from skills.result import SkillResult
    ld = SkillResult({"verdict": "leakage_detected", "findings": [
        {"column": "conversion_score", "severity": "critical", "leakage_type": "direct",
         "description": "derived from target"}]}, skill="leakage_detector")
    feature_engineering.suggest(dc._gen_ecommerce_leakage(100), "converted", leakage_findings=ld)
    prompt = fake_api.calls[0]["messages"][0]["content"]
    assert "conversion_score [direct]" in prompt


def test_leakage_result_lists_columns_to_drop(fake_api):
    from tests.conftest import tool_reply
    def respond(kw):
        if kw.get("tool_choice", {}).get("type") == "tool":
            return tool_reply(kw["model"], "report_leakage", {"verdict": "leakage_detected", "findings": [
                {"column": "conversion_score", "severity": "critical"},
                {"column": "user_id", "severity": "info"}]})
        return text_reply(kw["model"], "analysis")
    fake_api.responder = respond
    out = leakage_detector.check(dc._gen_ecommerce_leakage(100), "converted")
    assert out["drop_columns"] == ["conversion_score"]


def test_every_notebook_skill_returns_an_error_dict_instead_of_raising(fake_api):
    """Notebook contract: a failed call returns {'error': ...} so the cell still renders."""
    import ds_workbench as dw
    fake_api.responder = lambda kw: refusal_reply(kw["model"])
    df = dc._gen_ecommerce(60)
    calls = {
        "data_quality": lambda: dw.data_quality.assess(df, "t"),
        "eda": lambda: dw.eda.analyze(df, "t"),
        "leakage_detector": lambda: dw.leakage_detector.check(df, "converted"),
        "feature_engineering": lambda: dw.feature_engineering.suggest(df, "converted"),
        "model_selector": lambda: dw.model_selector.select(df, "converted"),
        "join_auditor": lambda: dw.join_auditor.audit(dc._gen_sales_with_product_id(30), dc._gen_products(), ["product_id"]),
        "nl_to_spark": lambda: dw.nl_to_spark.generate("q", {"t": df}),
        "mlops_reviewer": lambda: dw.mlops_reviewer.review("x = 1"),
        "experiment_tracker": lambda: dw.experiment_tracker.interpret({"val_auc": 0.8}),
        "causal_inference": lambda: dw.causal_inference.analyze(dc._gen_ab_test_underpowered(), "variant",
                                                                "revenue_30d", treated_value="B"),
    }
    for name, call in calls.items():
        assert "declined" in call().get("error", ""), name


def test_eda_keeps_only_well_formed_charts():
    from skills.eda import _valid_charts
    charts = [{"chart_type": "histogram", "title": "t"}, "a string", {"chart_type": "pie"}, {"title": "no type"}]
    assert _valid_charts(charts) == [{"chart_type": "histogram", "title": "t"}]
    assert _valid_charts([{"chart_type": "bar"}] * 20) == [{"chart_type": "bar"}] * 8
    assert _valid_charts(None) == []
