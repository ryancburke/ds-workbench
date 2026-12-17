"""Shared Anthropic client, request helpers, and refusal logging for skills and agents."""
import contextvars
import copy
import functools
import inspect
import json
import logging
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

log = logging.getLogger(__name__)

REFUSAL_LOG = Path(__file__).parent.parent / "feedback" / "refusals.jsonl"

# Who is calling the API (skill, dataset, ...) — attached to refusal log entries.
_call_ctx: contextvars.ContextVar[dict] = contextvars.ContextVar("call_ctx", default={})


@contextmanager
def call_context(**fields):
    """Tag API calls made inside this block, e.g. call_context(dataset="transactions_fraud")."""
    token = _call_ctx.set({**_call_ctx.get(), **{k: v for k, v in fields.items() if v is not None}})
    try:
        yield
    finally:
        _call_ctx.reset(token)


def skill_entry(skill: str):
    """Decorator for a skill's public entry point: tags its API calls with the skill
    name, and with table_name as the dataset when the caller hasn't set one."""
    def wrap(fn):
        sig = inspect.signature(fn)

        @functools.wraps(fn)
        def inner(*args, **kwargs):
            try:
                bound = sig.bind_partial(*args, **kwargs).arguments
            except TypeError:
                bound = {}
            table, session = bound.get("table_name"), bound.get("session")

            def failed(result):
                if session is None:
                    return
                if skill == "problem_framer":
                    session.set_spec(result)
                elif skill == "data_scout":
                    session.set_scout(result)
                else:
                    session.register(skill, result)
            dataset = _call_ctx.get().get("dataset") or table
            # One run_id groups the calls of a skill run (e.g. both passes) in the usage ledger;
            # a skill called from inside another keeps the outer run
            run_id = _call_ctx.get().get("run_id") or uuid.uuid4().hex[:12]
            with call_context(skill=skill, dataset=dataset, run_id=run_id):
                try:
                    if session is not None and bound.get("df") is not None:
                        session.bind_frame(bound["df"])
                    out = fn(*args, **kwargs)
                except Exception as exc:
                    failed({"error": str(exc) or type(exc).__name__, "run_id": run_id})
                    raise
                if isinstance(out, dict) and "error" in out:
                    failed({**out, "run_id": run_id})
            # Lets a session find this run's cost in the usage ledger
            if isinstance(out, dict) and "run_id" not in out:
                out["run_id"] = run_id
            return out
        return inner
    return wrap


def _prompt_summary(request: dict) -> dict:
    """Record request size and tool names only. Prompts can contain private values."""
    msgs = request.get("messages") or []
    system = request.get("system") or ""
    return {
        "prompt_chars": len(json.dumps(msgs, default=str)) + len(str(system)),
        "tools": [t.get("name") for t in request.get("tools") or []],
    }


def _log_refusal(model: str, category, explanation, request: dict | None):
    entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        **_call_ctx.get(),
        "model": model,
        "category": category,
        "has_explanation": bool(explanation),
        **({"prompt": _prompt_summary(request)} if request else {}),
    }
    log.warning("Model refusal: %s", {k: entry[k] for k in entry if k != "prompt"})
    try:
        REFUSAL_LOG.parent.mkdir(exist_ok=True)
        with REFUSAL_LOG.open("a") as f:
            f.write(json.dumps(entry, default=str) + "\n")
    except OSError:
        pass  # read-only install (e.g. a notebook) — the log.warning above still fires


class ModelRefusal(RuntimeError):
    """The model declined the request (stop_reason == "refusal")."""

    def __init__(self, model: str, category: str | None, explanation: str | None):
        self.model = model
        self.category = category
        detail = f" ({category})" if category else ""
        super().__init__(f"{model} declined the request{detail}: {explanation or 'no explanation'}")


class TruncatedResponse(RuntimeError):
    """The reply hit max_tokens, so its text or tool input is incomplete."""


def check_response(resp, request: dict | None = None):
    """Raise on a refusal or a reply cut off at max_tokens, so callers never parse a
    partial tool input or analysis. Pass the request kwargs to include a prompt summary
    in the refusal log."""
    if getattr(resp, "stop_reason", None) == "max_tokens":
        model = getattr(resp, "model", None) or (request or {}).get("model", "model")
        limit = (request or {}).get("max_tokens")
        raise TruncatedResponse(
            f"{model} reply was cut off at max_tokens{f'={limit}' if limit else ''}; "
            "raise max_tokens or lower effort")
    if getattr(resp, "stop_reason", None) == "refusal":
        details = getattr(resp, "stop_details", None)
        model = getattr(resp, "model", None) or (request or {}).get("model", "model")
        category = getattr(details, "category", None)
        explanation = getattr(details, "explanation", None)
        _log_refusal(model, category, explanation, request)
        raise ModelRefusal(model, category, explanation)
    return resp


def response_text(resp) -> str:
    """Join the text blocks of a response. 5.x models can lead with thinking blocks,
    so never read content[0]."""
    return "".join(b.text for b in resp.content if b.type == "text").strip()


_client = None

# The SDK retries connection errors, 408/409/429 and 5xx with backoff and honours
# retry-after headers, so retries live there rather than in a second loop on top.
SDK_MAX_RETRIES = 4


# ANTHROPIC_PROVIDER → SDK client class. Every class exposes the same messages API, so skills,
# retries and the usage ledger don't change with the route.
PROVIDERS = {
    "anthropic":    "Anthropic",
    "aws":          "AnthropicAWS",
    "bedrock":      "AnthropicBedrock",
    "vertex":       "AnthropicVertex",
    "google_cloud": "AnthropicGoogleCloud",
    "foundry":      "AnthropicFoundry",
}


def build_client(provider: str, *, api_key: str = "", base_url: str = ""):
    """The SDK client for a provider. Only the Anthropic API takes ANTHROPIC_API_KEY; platform
    clients find their own credentials (AWS/Google/Azure credential chains)."""
    import anthropic
    name = PROVIDERS.get((provider or "anthropic").strip().lower())
    if name is None:
        raise ValueError(f"Unknown ANTHROPIC_PROVIDER {provider!r}; use one of: {', '.join(PROVIDERS)}")
    kwargs = {"max_retries": SDK_MAX_RETRIES}
    if base_url:
        kwargs["base_url"] = base_url
    if name == "Anthropic":
        kwargs["api_key"] = api_key
    return getattr(anthropic, name)(**kwargs)


def get_client():
    """Shared client (lazy, so importing a skill never needs a key), routed by
    ANTHROPIC_PROVIDER and instrumented by the usage ledger."""
    global _client
    if _client is None:
        from config import config
        from skills import usage
        _client = usage.instrument(build_client(config.anthropic_provider, api_key=config.anthropic_api_key,
                                                base_url=config.anthropic_base_url))
    return _client


def api_call(fn, *args, **kwargs):
    """Call fn(*args, **kwargs) and raise ModelRefusal if the model declines."""
    return check_response(fn(*args, **kwargs), kwargs)


# Strict tool schemas reject numeric/length bounds; the range goes into the
# description instead and callers clamp the value in code.
_UNSUPPORTED_IN_STRICT = ("minimum", "maximum", "exclusiveMinimum", "exclusiveMaximum",
                          "minLength", "maxLength", "minItems", "maxItems")


def strict_tool(tool: dict) -> dict:
    """Copy of a tool definition with strict: true, so the input always matches the
    schema. Used on models where tool_choice can't force the call (Opus/Sonnet/Fable 5.x)."""
    tool = copy.deepcopy(tool)

    def fix(node):
        if isinstance(node, dict):
            bounds = [f"{k}={node.pop(k)}" for k in _UNSUPPORTED_IN_STRICT if k in node]
            if bounds:
                node["description"] = (node.get("description", "") + f" ({', '.join(bounds)})").strip()
            if node.get("type") == "object":
                node["additionalProperties"] = False
            for v in node.values():
                fix(v)
        elif isinstance(node, list):
            for v in node:
                fix(v)

    fix(tool["input_schema"])
    tool["strict"] = True
    return tool


def tool_input(resp, name: str) -> dict:
    """Input of the named tool call, or a clear error if the model answered without it."""
    for block in resp.content:
        if block.type == "tool_use" and block.name == name:
            return block.input
    text = response_text(resp)[:200]
    raise RuntimeError(
        f"{getattr(resp, 'model', 'model')} did not call {name} "
        f"(stop_reason={resp.stop_reason}){': ' + text if text else ''}"
    )
