"""Provider abstraction layer (spec §30, §39).

`LLMProvider.generate_json` is the only thing the pipeline needs: send a system
prompt and a user message, get back a dict that matches a JSON schema. Adding
OpenAI, Gemini or OpenRouter means one more class with the same method, using
that vendor's official SDK.
"""

import asyncio
import json
import logging
import time
from dataclasses import dataclass, field
from typing import Any, Protocol

import anthropic

from app.config import Settings

log = logging.getLogger("uni.engine.provider")


@dataclass
class ProviderResult:
    data: dict[str, Any]
    input_tokens: int
    output_tokens: int
    model: str
    latency_ms: int = 0
    provider: str = ""
    served_model: str = ""  # the name the provider reported, when it differs from the id we asked for


class ProviderError(Exception):
    """kind: auth | rate_limited | unavailable | timeout | refused | invalid_output | bad_request"""

    def __init__(self, kind: str, message: str):
        super().__init__(message)
        self.kind = kind
        self.message = message


@dataclass(frozen=True)
class Deadline:
    """An absolute point on the monotonic clock that a request must finish by."""

    at: float

    @classmethod
    def after(cls, seconds: float) -> "Deadline":
        return cls(time.monotonic() + seconds)

    def remaining(self) -> float:
        return max(0.0, self.at - time.monotonic())

    def capped(self, seconds: float) -> "Deadline":
        """The earlier of this deadline and `seconds` from now."""
        return Deadline(min(self.at, time.monotonic() + seconds))


@dataclass(frozen=True)
class RouteHint:
    """What a model router may use to pick a model. Single-model providers ignore it."""

    purpose: str = "compile"  # compile | evaluate | refine
    language: str = "en"
    complexity: str = "medium"  # low | medium | high
    extra: dict[str, Any] = field(default_factory=dict)


async def within(deadline: Deadline | None, coro: Any, *, margin: float = 0.05) -> Any:
    """Await `coro`, but never past the deadline (a hard guarantee on top of SDK timeouts)."""
    if deadline is None:
        return await coro
    left = deadline.remaining() - margin
    if left <= 0:
        coro.close()
        raise ProviderError("timeout", "No time left for the AI call.")
    try:
        return await asyncio.wait_for(coro, timeout=left)
    except TimeoutError as exc:
        raise ProviderError("timeout", "The AI model didn't answer in time.") from exc


class LLMProvider(Protocol):
    name: str
    model: str
    paid: bool
    credentials: str

    @property
    def configured(self) -> bool: ...

    async def generate_json(
        self,
        *,
        system: str,
        user: str,
        schema: dict[str, Any],
        max_tokens: int = 16000,
        deadline: Deadline | None = None,
        hint: RouteHint | None = None,
    ) -> ProviderResult: ...


class AnthropicProvider:
    """Claude via the official Anthropic SDK, with structured JSON outputs.

    Credentials: `ANTHROPIC_API_KEY` from the process env or apps/api/.env (via Settings),
    passed explicitly; without it, the SDK's own resolution (ANTHROPIC_AUTH_TOKEN or an
    `ant auth login` profile), which is only checked when a request is made.
    Never sent to, or readable by, browser clients.
    """

    name = "anthropic"
    paid = True
    _FALLBACK_BETA = "server-side-fallback-2026-07-01"

    def __init__(self, settings: Settings):
        self.model = settings.engine_model
        self._effort = settings.engine_effort
        self._client: anthropic.AsyncAnthropic | None = None
        self._init_error: str | None = None
        key = settings.anthropic_api_key.get_secret_value() if settings.anthropic_api_key else None
        self.credentials = "api_key" if key else "sdk_default_unverified"
        try:
            self._client = anthropic.AsyncAnthropic(api_key=key, timeout=settings.engine_timeout_seconds, max_retries=2)
        except anthropic.AnthropicError as exc:  # e.g. no credentials discoverable
            self._init_error = str(exc)

    @property
    def configured(self) -> bool:
        return self._client is not None

    async def generate_json(
        self,
        *,
        system: str,
        user: str,
        schema: dict[str, Any],
        max_tokens: int = 16000,
        deadline: Deadline | None = None,
        hint: RouteHint | None = None,
    ) -> ProviderResult:
        if self._client is None:
            raise ProviderError("auth", "Anthropic credentials are not configured.")
        started = time.perf_counter()
        client = self._client if deadline is None else self._client.with_options(timeout=max(0.1, deadline.remaining()))
        try:
            response = await within(
                deadline,
                client.beta.messages.create(
                    model=self.model,
                    max_tokens=max_tokens,
                    # Opus 5.5 / Sonnet 5.5 / Fable: on a policy decline, the API re-runs
                    # the request on a suitable fallback model inside the same call.
                    betas=[self._FALLBACK_BETA],
                    fallbacks="default",
                    output_config={
                        "effort": self._effort,
                        "format": {"type": "json_schema", "schema": schema},
                    },
                    system=system,
                    messages=[{"role": "user", "content": user}],
                ),
            )
        except anthropic.AuthenticationError as exc:
            raise ProviderError("auth", "Anthropic rejected the API credentials.") from exc
        except anthropic.PermissionDeniedError as exc:
            raise ProviderError("auth", "The Anthropic credentials lack permission for this model.") from exc
        except anthropic.RateLimitError as exc:
            raise ProviderError("rate_limited", "The AI provider is rate limiting requests.") from exc
        except anthropic.BadRequestError as exc:
            log.warning("anthropic bad request: %s", exc.message)
            raise ProviderError("bad_request", "The AI provider rejected the request.") from exc
        except anthropic.APIStatusError as exc:
            raise ProviderError("unavailable", f"The AI provider returned an error ({exc.status_code}).") from exc
        except anthropic.APIConnectionError as exc:  # includes timeouts
            raise ProviderError("unavailable", "Couldn't reach the AI provider.") from exc
        except anthropic.CredentialsError as exc:  # profile/credentials resolution failed before any request
            log.warning("anthropic credentials error: %s", exc)
            raise ProviderError("auth", "Anthropic credentials are not configured.") from exc
        except anthropic.AnthropicError as exc:  # any other SDK-side failure: fall back, never 500
            log.warning("anthropic sdk error: %s: %s", type(exc).__name__, exc)
            raise ProviderError("unavailable", "The AI provider failed.") from exc

        if response.stop_reason == "refusal":
            raise ProviderError("refused", "The AI model declined to process this prompt.")
        if response.stop_reason == "max_tokens":
            raise ProviderError("invalid_output", "The AI response was cut off.")
        text = next((b.text for b in response.content if b.type == "text"), None)
        if not text:
            raise ProviderError("invalid_output", "The AI returned no content.")
        try:
            data = json.loads(text)
        except json.JSONDecodeError as exc:
            raise ProviderError("invalid_output", "The AI returned malformed output.") from exc
        if not isinstance(data, dict):
            raise ProviderError("invalid_output", "The AI returned an unexpected shape.")
        return ProviderResult(
            data=data,
            input_tokens=response.usage.input_tokens,
            output_tokens=response.usage.output_tokens,
            model=response.model,
            latency_ms=int((time.perf_counter() - started) * 1000),
            provider=self.name,
        )


class NullProvider:
    """Explicitly disabled provider (UNI_ENGINE_PROVIDER=local)."""

    name = "local"
    model = "none"
    configured = False
    paid = False
    credentials = "none"

    async def generate_json(self, **_: Any) -> ProviderResult:
        raise ProviderError("auth", "No AI provider is configured.")


# Kinds worth trying the next provider for. A refusal or a malformed request would fail the same way.
_FAILOVER_KINDS = {"auth", "rate_limited", "unavailable", "timeout", "invalid_output"}


class ChainProvider:
    """Tries providers in order on failover-worthy errors; the pipeline's local fallback comes after."""

    def __init__(self, providers: list[LLMProvider]):
        self.providers = [p for p in providers if p.configured]
        self.primary = providers[0]
        self.name = self.primary.name
        self.paid = any(p.paid for p in self.providers)
        self.credentials = self.primary.credentials

    @property
    def model(self) -> str | None:
        return self.primary.model

    @property
    def configured(self) -> bool:
        return bool(self.providers)

    def report_quality(self, model: str, score: float) -> None:
        for provider in self.providers:
            report = getattr(provider, "report_quality", None)
            if report is not None:
                report(model, score)

    async def generate_json(self, **kwargs: Any) -> ProviderResult:
        last: ProviderError | None = None
        for provider in self.providers:
            try:
                return await provider.generate_json(**kwargs)
            except ProviderError as exc:
                last = exc
                if exc.kind not in _FAILOVER_KINDS:
                    raise
                log.warning("provider %s failed (%s); trying the next one", provider.name, exc.kind)
        raise last or ProviderError("auth", "No AI provider is configured.")


def build_provider(settings: Settings) -> LLMProvider:
    """Primary provider from UNI_ENGINE_PROVIDER. A paid provider is only added as a fallback
    when UNI_ENGINE_PAID_FALLBACK=true. The local engine is always the last resort (in the pipeline)."""
    if settings.engine_provider == "anthropic":
        return AnthropicProvider(settings)
    if settings.engine_provider == "nvidia":
        from app.engine.model_router import build_router
        from app.engine.openai_compat import nvidia_provider

        primary: LLMProvider = build_router(settings) if settings.engine_routing == "auto" else nvidia_provider(settings)
        if settings.engine_paid_fallback:
            return ChainProvider([primary, AnthropicProvider(settings)])
        return primary
    return NullProvider()
