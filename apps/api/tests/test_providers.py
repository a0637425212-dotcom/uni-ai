"""AnthropicProvider maps every SDK-side failure to ProviderError, so the pipeline falls back instead of 500ing."""

from types import SimpleNamespace

import anthropic
import pytest

from app.config import Settings
from app.engine.providers import AnthropicProvider, ProviderError


def _provider_raising(exc: Exception) -> AnthropicProvider:
    async def create(**_: object) -> None:
        raise exc

    provider = AnthropicProvider(Settings())
    provider._client = SimpleNamespace(beta=SimpleNamespace(messages=SimpleNamespace(create=create)))  # type: ignore[assignment]
    return provider


@pytest.mark.parametrize(
    ("exc", "kind"),
    [
        (anthropic.CredentialsError("Credentials file not found"), "auth"),
        (anthropic.AnthropicError("something else"), "unavailable"),
    ],
)
async def test_sdk_errors_become_provider_errors(exc: Exception, kind: str) -> None:
    with pytest.raises(ProviderError) as info:
        await _provider_raising(exc).generate_json(system="s", user="u", schema={"type": "object"})
    assert info.value.kind == kind


def test_api_key_is_read_from_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test-not-a-real-key")
    provider = AnthropicProvider(Settings())
    assert provider.credentials == "api_key"
    assert provider._client is not None and provider._client.api_key == "sk-ant-test-not-a-real-key"


def test_without_a_key_credentials_are_reported_unverified(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("UNI_ANTHROPIC_API_KEY", raising=False)
    assert AnthropicProvider(Settings(_env_file=None)).credentials == "sdk_default_unverified"
