"""OpenAI-compatible provider (official `openai` SDK), with NVIDIA's API catalog as the first preset.

Any vendor or self-hosted server that speaks the OpenAI Chat Completions API (NVIDIA hosted API,
a self-hosted NIM, vLLM, OpenRouter...) is this class with another base URL, key and model.

Structured output differs between models, so each request walks a ladder and remembers, per model,
the first rung that the server accepted:

  1. response_format json_schema  (+ reasoning_effort)
  2. response_format json_object  (+ reasoning_effort)
  3. instructions only            (+ reasoning_effort)
  4. instructions only            (no optional parameters)

In every mode the system prompt carries the JSON Schema, and the reply is parsed defensively
(reasoning blocks and code fences stripped) and checked for the schema's required keys.
Credentials stay server-side: the key is only handed to the SDK client and never logged.
"""

from __future__ import annotations

import json
import logging
import re
import time
from dataclasses import dataclass
from typing import Any

import openai

from app.config import Settings
from app.engine.providers import Deadline, ProviderError, ProviderResult, RouteHint, within

log = logging.getLogger("uni.engine.openai_compat")

_THINK = re.compile(r"<think>.*?</think>", re.S | re.I)
_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.I)


@dataclass(frozen=True)
class _Rung:
    json_mode: str  # "json_schema" | "json_object" | "prompt"
    optional_params: bool


_LADDER = (
    _Rung("json_schema", True),
    _Rung("json_object", True),
    _Rung("prompt", True),
    _Rung("prompt", False),
)


def extract_json(text: str) -> dict[str, Any]:
    """Parse a JSON object from a model reply that may contain reasoning or code fences."""
    cleaned = _THINK.sub("", text).strip()
    cleaned = _FENCE.sub("", cleaned).strip()
    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError:
        start, end = cleaned.find("{"), cleaned.rfind("}")
        if start == -1 or end <= start:
            raise ProviderError("invalid_output", "The AI returned no JSON object.") from None
        try:
            data = json.loads(cleaned[start : end + 1])
        except json.JSONDecodeError as exc:
            raise ProviderError("invalid_output", "The AI returned malformed JSON.") from exc
    if not isinstance(data, dict):
        raise ProviderError("invalid_output", "The AI returned an unexpected shape.")
    return data


class OpenAICompatibleProvider:
    def __init__(
        self,
        *,
        name: str,
        base_url: str,
        api_key: str | None,
        model: str,
        paid: bool,
        reasoning_effort: str = "",
        max_tokens_cap: int = 8192,
        temperature: float = 0.2,
        timeout_seconds: float = 60.0,
        max_retries: int = 1,
        extra_body: dict[str, Any] | None = None,
        client: Any = None,
    ):
        self.name = name
        self.model = model
        self.paid = paid
        self.base_url = base_url
        self.credentials = "api_key" if (api_key or client is not None) else "none"
        self._reasoning_effort = reasoning_effort
        self._max_tokens_cap = max_tokens_cap
        self._temperature = temperature
        self._extra_body = dict(extra_body or {})
        self._client = client
        if self._client is None and api_key:
            self._client = openai.AsyncOpenAI(
                api_key=api_key, base_url=base_url, timeout=timeout_seconds, max_retries=max_retries
            )
        # model id -> index of the first ladder rung the server accepted
        self._rung_for_model: dict[str, int] = {}

    @property
    def configured(self) -> bool:
        return self._client is not None

    def json_mode_for(self, model: str | None = None) -> str | None:
        idx = self._rung_for_model.get(model or self.model)
        return None if idx is None else _LADDER[idx].json_mode

    def _kwargs(self, rung: _Rung, system: str, user: str, schema: dict[str, Any], max_tokens: int) -> dict[str, Any]:
        system_full = (
            f"{system}\n\nReply with a single JSON object only (no prose, no code fences) that conforms to "
            f"this JSON Schema:\n{json.dumps(schema, ensure_ascii=False)}"
        )
        kwargs: dict[str, Any] = {
            "model": self.model,
            "messages": [{"role": "system", "content": system_full}, {"role": "user", "content": user}],
            "max_tokens": min(max_tokens, self._max_tokens_cap),
            "temperature": self._temperature,
        }
        if rung.json_mode == "json_schema":
            kwargs["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": "uni_output", "schema": schema, "strict": False},
            }
        elif rung.json_mode == "json_object":
            kwargs["response_format"] = {"type": "json_object"}
        if rung.optional_params:
            extra = dict(self._extra_body)
            if self._reasoning_effort:
                extra["reasoning_effort"] = self._reasoning_effort
            if extra:
                kwargs["extra_body"] = extra
        return kwargs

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
            raise ProviderError("auth", f"{self.name} credentials are not configured.")

        start_idx = self._rung_for_model.get(self.model, 0)
        last_rejection: openai.APIStatusError | None = None
        for idx in range(start_idx, len(_LADDER)):
            rung = _LADDER[idx]
            started = time.perf_counter()
            kwargs = self._kwargs(rung, system, user, schema, max_tokens)
            if deadline is not None:
                if deadline.remaining() <= 0.05:
                    raise ProviderError("timeout", f"No time left to call {self.name}.")
                kwargs["timeout"] = deadline.remaining()  # per-request SDK timeout
            try:
                response = await within(deadline, self._client.chat.completions.create(**kwargs))
            except (openai.BadRequestError, openai.UnprocessableEntityError) as exc:
                # Often an unsupported parameter (response_format, reasoning_effort): step down.
                last_rejection = exc
                log.info("%s rejected rung %d for %s (%s); stepping down", self.name, idx, self.model, exc.status_code)
                continue
            except openai.AuthenticationError as exc:
                raise ProviderError("auth", f"{self.name} rejected the API key.") from exc
            except openai.PermissionDeniedError as exc:
                raise ProviderError("auth", f"The {self.name} key can't use model {self.model}.") from exc
            except openai.NotFoundError as exc:
                raise ProviderError(
                    "bad_request", f"Model {self.model} isn't available on {self.name}. List models to pick another."
                ) from exc
            except openai.RateLimitError as exc:
                raise ProviderError("rate_limited", f"{self.name} is rate limiting requests.") from exc
            except openai.APITimeoutError as exc:
                raise ProviderError("timeout", f"{self.name} timed out.") from exc
            except openai.APIConnectionError as exc:
                raise ProviderError("unavailable", f"Couldn't reach {self.name}.") from exc
            except openai.APIStatusError as exc:
                raise ProviderError("unavailable", f"{self.name} returned an error ({exc.status_code}).") from exc
            except openai.OpenAIError as exc:
                log.warning("%s sdk error: %s", self.name, type(exc).__name__)
                raise ProviderError("unavailable", f"{self.name} failed.") from exc

            latency_ms = int((time.perf_counter() - started) * 1000)
            self._rung_for_model[self.model] = idx
            return self._result(response, schema, latency_ms)

        log.warning("%s rejected every request shape for %s", self.name, self.model)
        raise ProviderError("bad_request", f"{self.name} rejected the request.") from last_rejection

    def _result(self, response: Any, schema: dict[str, Any], latency_ms: int) -> ProviderResult:
        choices = getattr(response, "choices", None)
        if not choices:  # e.g. an async "pending" reply instead of a completion
            raise ProviderError("unavailable", f"{self.name} returned no completion.")
        choice = choices[0]
        if choice.finish_reason == "length":
            raise ProviderError("invalid_output", "The AI response was cut off.")
        if choice.finish_reason == "content_filter":
            raise ProviderError("refused", "The AI model declined to process this prompt.")
        content = choice.message.content
        if not content or not content.strip():
            raise ProviderError("invalid_output", "The AI returned no content.")
        data = extract_json(content)
        missing = [k for k in schema.get("required", []) if k not in data]
        if missing:
            raise ProviderError("invalid_output", f"The AI output is missing {', '.join(missing)}.")
        usage = getattr(response, "usage", None)
        return ProviderResult(
            data=data,
            input_tokens=int(getattr(usage, "prompt_tokens", 0) or 0),
            output_tokens=int(getattr(usage, "completion_tokens", 0) or 0),
            model=getattr(response, "model", None) or self.model,
            latency_ms=latency_ms,
            provider=self.name,
        )


def nvidia_provider(
    settings: Settings,
    *,
    model: str | None = None,
    reasoning_effort: str | None = None,
    max_tokens: int | None = None,
    timeout_seconds: float | None = None,
    max_retries: int | None = None,
    extra_body: dict[str, Any] | None = None,
    client: Any = None,
) -> OpenAICompatibleProvider:
    """An NVIDIA-hosted (or self-hosted NIM) model. Overrides come from the model registry."""
    key = settings.nvidia_api_key.get_secret_value() if settings.nvidia_api_key else None
    return OpenAICompatibleProvider(
        name="nvidia",
        base_url=settings.nvidia_base_url,
        api_key=key,
        model=model or settings.nvidia_model,
        paid=False,
        reasoning_effort=settings.nvidia_reasoning_effort if reasoning_effort is None else reasoning_effort,
        max_tokens_cap=max_tokens or settings.nvidia_max_tokens,
        temperature=settings.nvidia_temperature,
        timeout_seconds=timeout_seconds or settings.nvidia_timeout_seconds,
        max_retries=settings.nvidia_max_retries if max_retries is None else max_retries,
        extra_body=extra_body,
        client=client,
    )
