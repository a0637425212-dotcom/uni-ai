"""NVIDIA / OpenAI-compatible provider: request shapes, JSON ladder, error mapping, usage, fallback rules.

No network: the SDK client is replaced by a scripted fake.
"""

import json
import logging
from types import SimpleNamespace

import httpx
import openai
import pytest

from app.config import Settings
from app.engine.nvidia_models import _parse, benchmark_candidates, list_models, validate_model
from app.engine.openai_compat import OpenAICompatibleProvider, extract_json, nvidia_provider
from app.engine.pipeline import run
from app.engine.providers import (
    AnthropicProvider,
    ChainProvider,
    NullProvider,
    ProviderError,
    ProviderResult,
    build_provider,
)
from app.engine.schemas import OptimizeRequest
from tests.test_pipeline import PROMPT, compile_payload, eval_payload

FAKE_KEY = "nvapi-test-0000-not-a-real-key"
SCHEMA = {"type": "object", "required": ["a"], "properties": {"a": {"type": "string"}}}
_REQ = httpx.Request("POST", "https://integrate.api.nvidia.com/v1/chat/completions")


def status_error(cls: type[openai.APIStatusError], code: int) -> openai.APIStatusError:
    return cls(f"error {code}", response=httpx.Response(code, request=_REQ), body=None)


def completion(data=None, *, content=None, finish="stop", model="moonshotai/kimi-k3.1-pro", tokens=(120, 40)):
    text = content if content is not None else json.dumps(data)
    return SimpleNamespace(
        choices=[SimpleNamespace(finish_reason=finish, message=SimpleNamespace(content=text))],
        usage=SimpleNamespace(prompt_tokens=tokens[0], completion_tokens=tokens[1]),
        model=model,
    )


class FakeClient:
    def __init__(self, script):
        self.script = list(script)
        self.calls: list[dict] = []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    async def _create(self, **kwargs):
        self.calls.append(kwargs)
        item = self.script.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


def provider(script, **kw) -> tuple[OpenAICompatibleProvider, FakeClient]:
    client = FakeClient(script)
    p = OpenAICompatibleProvider(
        name="nvidia",
        base_url="https://integrate.api.nvidia.com/v1",
        api_key=None,
        model=kw.pop("model", "moonshotai/kimi-k3.1-pro"),
        paid=False,
        reasoning_effort=kw.pop("reasoning_effort", "low"),
        max_tokens_cap=kw.pop("max_tokens_cap", 8192),
        client=client,
    )
    return p, client


# --- request shape, usage, latency ---------------------------------------------------------------


async def test_structured_request_and_usage():
    p, client = provider([completion({"a": "ok"})])
    out = await p.generate_json(system="sys", user="hello", schema=SCHEMA, max_tokens=16000)
    assert out.data == {"a": "ok"}
    assert (out.input_tokens, out.output_tokens) == (120, 40)
    assert out.provider == "nvidia" and out.model == "moonshotai/kimi-k3.1-pro"
    assert out.latency_ms >= 0
    sent = client.calls[0]
    assert sent["response_format"]["type"] == "json_schema"
    assert sent["response_format"]["json_schema"]["schema"] == SCHEMA
    assert sent["extra_body"] == {"reasoning_effort": "low"}
    assert sent["max_tokens"] == 8192  # capped
    assert "JSON Schema" in sent["messages"][0]["content"]
    assert p.json_mode_for() == "json_schema"


async def test_ladder_steps_down_and_remembers_per_model():
    p, client = provider([status_error(openai.BadRequestError, 400), completion({"a": "1"}), completion({"a": "2"})])
    await p.generate_json(system="s", user="u", schema=SCHEMA)
    assert client.calls[1]["response_format"] == {"type": "json_object"}
    assert p.json_mode_for() == "json_object"
    await p.generate_json(system="s", user="u", schema=SCHEMA)
    assert len(client.calls) == 3  # second request started at the remembered rung
    assert client.calls[2]["response_format"] == {"type": "json_object"}


async def test_last_rung_drops_optional_params():
    err = status_error(openai.UnprocessableEntityError, 422)
    p, client = provider([err, err, err, completion({"a": "ok"})])
    await p.generate_json(system="s", user="u", schema=SCHEMA)
    last = client.calls[-1]
    assert "response_format" not in last and "extra_body" not in last
    assert p.json_mode_for() == "prompt"


async def test_every_shape_rejected_is_bad_request():
    err = status_error(openai.UnprocessableEntityError, 422)
    p, client = provider([err] * 4)
    with pytest.raises(ProviderError) as info:
        await p.generate_json(system="s", user="u", schema=SCHEMA)
    assert info.value.kind == "bad_request" and len(client.calls) == 4


# --- error mapping ---------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("exc", "kind"),
    [
        (status_error(openai.AuthenticationError, 401), "auth"),
        (status_error(openai.PermissionDeniedError, 403), "auth"),
        (status_error(openai.NotFoundError, 404), "bad_request"),
        (status_error(openai.RateLimitError, 429), "rate_limited"),
        (status_error(openai.InternalServerError, 500), "unavailable"),
        (openai.APITimeoutError(request=_REQ), "timeout"),
        (openai.APIConnectionError(request=_REQ), "unavailable"),
        (openai.OpenAIError("sdk"), "unavailable"),
    ],
)
async def test_errors_map_to_provider_kinds(exc, kind):
    p, _ = provider([exc])
    with pytest.raises(ProviderError) as info:
        await p.generate_json(system="s", user="u", schema=SCHEMA)
    assert info.value.kind == kind


@pytest.mark.parametrize(
    ("resp", "kind"),
    [
        (completion({"a": "x"}, finish="length"), "invalid_output"),
        (completion({"a": "x"}, finish="content_filter"), "refused"),
        (completion({"b": "x"}), "invalid_output"),  # required key missing
        (completion(content=""), "invalid_output"),
        (completion(content="I can't produce JSON today."), "invalid_output"),
        (SimpleNamespace(choices=[], usage=None, model="m"), "unavailable"),
    ],
)
async def test_unusable_replies(resp, kind):
    p, _ = provider([resp])
    with pytest.raises(ProviderError) as info:
        await p.generate_json(system="s", user="u", schema=SCHEMA)
    assert info.value.kind == kind


@pytest.mark.parametrize(
    "text",
    [
        '{"a": "1"}',
        '<think>plan the answer {not json}</think>\n{"a": "1"}',
        '```json\n{"a": "1"}\n```',
        'Here you go:\n{"a": "1"}\nHope that helps.',
    ],
)
def test_extract_json_tolerates_reasoning_and_fences(text):
    assert extract_json(text) == {"a": "1"}


async def test_unconfigured_provider_is_auth_error():
    p = OpenAICompatibleProvider(name="nvidia", base_url="x", api_key=None, model="m", paid=False)
    assert not p.configured and p.credentials == "none"
    with pytest.raises(ProviderError) as info:
        await p.generate_json(system="s", user="u", schema=SCHEMA)
    assert info.value.kind == "auth"


# --- full engine ------------------------------------------------------------------------------------


async def test_pipeline_runs_on_nvidia_with_skill_router(registry):
    compiled = compile_payload("Write a perfume ad for Instagram...", ["marketing.copywriting"])
    p, client = provider([completion(compiled), completion(eval_payload(9))])
    res = (await run(OptimizeRequest(prompt=PROMPT, mode="deep"), registry, p, 2)).response
    assert res.engine_mode == "ai" and res.provider == "nvidia"
    assert res.model == "moonshotai/kimi-k3.1-pro"
    assert res.usage is not None
    assert (res.usage.calls, res.usage.input_tokens, res.usage.output_tokens) == (2, 240, 80)
    assert res.usage.provider_ms <= res.latency_ms
    assert "marketing.copywriting" in {s.id for s in res.skills}
    # the router's candidate skills reach the model
    assert "marketing.copywriting" in client.calls[0]["messages"][0]["content"]


async def test_pipeline_falls_back_to_labelled_local_on_rate_limit(registry):
    p, _ = provider([status_error(openai.RateLimitError, 429)])
    res = (await run(OptimizeRequest(prompt=PROMPT), registry, p, 2)).response
    assert res.engine_mode == "local" and res.provider is None and res.usage is None
    assert any("local engine" in w.lower() for w in res.warnings)


# --- provider selection and the paid-fallback gate --------------------------------------------------


def _settings(monkeypatch, **env) -> Settings:
    for k in ("NVIDIA_API_KEY", "ANTHROPIC_API_KEY", "UNI_NVIDIA_API_KEY", "UNI_ANTHROPIC_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    return Settings(_env_file=None)


def test_default_is_local_and_needs_no_key(monkeypatch):
    s = _settings(monkeypatch)
    assert s.engine_provider == "local"
    assert isinstance(build_provider(s), NullProvider)


def test_nvidia_settings_come_from_env(monkeypatch):
    s = _settings(
        monkeypatch,
        UNI_ENGINE_PROVIDER="nvidia",
        UNI_ENGINE_ROUTING="fixed",
        NVIDIA_API_KEY=FAKE_KEY,
        NVIDIA_MODEL="nvidia/nemotron-3.5-bolt-e4b",
    )
    p = build_provider(s)
    assert isinstance(p, OpenAICompatibleProvider)
    assert p.name == "nvidia" and not p.paid and p.configured
    assert p.model == "nvidia/nemotron-3.5-bolt-e4b"
    assert str(p._client.base_url).startswith("https://integrate.api.nvidia.com/v1")


def test_paid_fallback_is_off_by_default(monkeypatch):
    s = _settings(monkeypatch, UNI_ENGINE_PROVIDER="nvidia", NVIDIA_API_KEY=FAKE_KEY, ANTHROPIC_API_KEY="sk-ant-test")
    p = build_provider(s)
    assert not isinstance(p, ChainProvider) and not p.paid


def test_paid_fallback_only_when_authorized(monkeypatch):
    s = _settings(
        monkeypatch,
        UNI_ENGINE_PROVIDER="nvidia",
        NVIDIA_API_KEY=FAKE_KEY,
        ANTHROPIC_API_KEY="sk-ant-test",
        UNI_ENGINE_PAID_FALLBACK="true",
    )
    p = build_provider(s)
    assert isinstance(p, ChainProvider) and p.paid
    assert [x.name for x in p.providers] == ["nvidia", "anthropic"]


class _Scripted:
    def __init__(self, name, paid, result):
        self.name, self.model, self.paid, self.credentials, self.configured = name, f"{name}-m", paid, "api_key", True
        self.result, self.called = result, 0

    async def generate_json(self, **_):
        self.called += 1
        if isinstance(self.result, ProviderError):
            raise self.result
        return self.result


async def test_chain_fails_over_only_on_retryable_kinds():
    ok = ProviderResult(data={"a": "1"}, input_tokens=1, output_tokens=1, model="claude", provider="anthropic")
    busy = _Scripted("nvidia", False, ProviderError("rate_limited", "busy"))
    paid = _Scripted("anthropic", True, ok)
    out = await ChainProvider([busy, paid]).generate_json(system="s", user="u", schema=SCHEMA)
    assert out.provider == "anthropic" and paid.called == 1

    refused = _Scripted("nvidia", False, ProviderError("refused", "no"))
    paid2 = _Scripted("anthropic", True, ok)
    with pytest.raises(ProviderError):
        await ChainProvider([refused, paid2]).generate_json(system="s", user="u", schema=SCHEMA)
    assert paid2.called == 0


# --- development-only guard -------------------------------------------------------------------------

_PROD = {
    "UNI_ENV": "production",
    "UNI_JWT_SECRET": "x" * 40,
    "UNI_DATABASE_URL": "postgresql+asyncpg://u:p@db/uni",
    "UNI_ENGINE_PROVIDER": "nvidia",
}


def test_hosted_nvidia_refused_in_production(monkeypatch):
    with pytest.raises(ValueError, match="Trial Terms"):
        _settings(monkeypatch, **_PROD)


def test_self_hosted_nim_or_explicit_override_allowed_in_production(monkeypatch):
    assert _settings(monkeypatch, **_PROD, UNI_NVIDIA_BASE_URL="https://nim.internal.example/v1").engine_provider == "nvidia"
    assert _settings(monkeypatch, **_PROD, UNI_NVIDIA_HOSTED_IN_PRODUCTION="true").engine_provider == "nvidia"


# --- credentials never leak -------------------------------------------------------------------------


async def test_key_not_exposed_in_health_or_logs(app, client, monkeypatch, caplog):
    s = _settings(monkeypatch, UNI_ENGINE_PROVIDER="nvidia", NVIDIA_API_KEY=FAKE_KEY)
    app.state.provider = nvidia_provider(s, client=FakeClient([status_error(openai.AuthenticationError, 401)]))
    with caplog.at_level(logging.DEBUG):
        health = await client.get("/health")
        opt = await client.post("/v1/optimize", json={"prompt": PROMPT})
    assert health.json()["engine"]["provider"] == "nvidia"
    assert opt.status_code == 200 and opt.json()["engine_mode"] == "local"
    for text in (health.text, opt.text, caplog.text, repr(s), str(s.model_dump())):
        assert FAKE_KEY not in text


# --- model discovery --------------------------------------------------------------------------------

_CATALOG = {
    "data": [
        {"id": "moonshotai/kimi-k3.1-pro", "supports_structured_output": True, "context_window": 1048576},
        {"id": "nvidia/nemotron-3.5-bolt-e4b"},
        {"id": "nvidia/nemotron-3.5-embed-1b"},
        {"id": "nvidia/llama-3.1-nemoguard-8b-topic-control"},
        {"id": "meta/llama-4-maverick-17b-128e-instruct"},
    ]
}


def test_discovery_classifies_and_validates():
    models = _parse(_CATALOG)
    fams = benchmark_candidates(models)
    assert [m.id for m in fams["kimi"]] == ["moonshotai/kimi-k3.1-pro"]
    assert [m.id for m in fams["nemotron"]] == ["nvidia/nemotron-3.5-bolt-e4b"]  # embed model excluded
    assert [m.id for m in fams["llama"]] == ["meta/llama-4-maverick-17b-128e-instruct"]  # guard excluded
    assert fams["deepseek"] == [] and fams["qwen"] == []
    assert models[1].supports_structured_output is True
    assert validate_model("moonshotai/kimi-k3.1-pro", models) == (True, [])
    found, close = validate_model("moonshotai/kimi-k3-pro", models)
    assert not found and "moonshotai/kimi-k3.1-pro" in close
    assert validate_model("nvidia/nemotron-3.5-embed-1b", models)[0] is False  # not a chat model


async def test_list_models_sends_key_only_when_set(monkeypatch):
    seen: list[str | None] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.headers.get("Authorization"))
        return httpx.Response(200, json=_CATALOG)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        await list_models(_settings(monkeypatch), http=http)
        await list_models(_settings(monkeypatch, NVIDIA_API_KEY=FAKE_KEY), http=http)
    assert seen == [None, f"Bearer {FAKE_KEY}"]


def test_anthropic_is_marked_paid(monkeypatch):
    assert AnthropicProvider(_settings(monkeypatch)).paid is True
