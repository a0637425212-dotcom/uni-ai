import logging
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import AliasChoices, Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[3]

# Secrets a local install keeps in the operating system's credential store (Windows Credential Manager,
# macOS Keychain, Secret Service) instead of in apps/api/.env. Field name -> entry name under KEYRING_SERVICE.
KEYRING_SERVICE = "uni-ai"
KEYRING_FIELDS = {
    "jwt_secret": "UNI_JWT_SECRET",
    "credential_key": "UNI_CREDENTIAL_KEY",
    "nvidia_api_key": "NVIDIA_API_KEY",
    "anthropic_api_key": "ANTHROPIC_API_KEY",
}
DEV_JWT_SECRET = "dev-only-insecure-secret-change-me-0123456789"  # noqa: S105 - the known-insecure default, refused in production


def read_keyring(name: str) -> str | None:
    """One secret from the OS credential store, or None (no entry, no keyring backend, or keyring not installed)."""
    try:
        import keyring

        return keyring.get_password(KEYRING_SERVICE, name) or None
    except Exception:  # noqa: BLE001 - a missing backend must never stop the API
        return None


class Settings(BaseSettings):
    """All configuration comes from environment variables (prefix UNI_) or apps/api/.env."""

    model_config = SettingsConfigDict(env_prefix="UNI_", env_file=".env", extra="ignore")

    # local = the Community Preview on your own machine: loopback only, no email provider, secrets in the
    # OS credential store. It is a development-class mode (never for a server other people can reach).
    env: Literal["development", "local", "test", "production"] = "development"
    database_url: str = "sqlite+aiosqlite:///./uni.db"

    # Auth
    jwt_secret: SecretStr = SecretStr(DEV_JWT_SECRET)
    access_token_minutes: int = 15
    refresh_token_days: int = 30
    email_token_hours: int = 24
    reset_token_minutes: int = 30
    pairing_code_minutes: int = 10

    # Public URLs, used in emails and CORS
    app_url: str = "http://localhost:3001"
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:3000", "http://localhost:3001"])
    # chrome-extension://<id> origins allowed to call the API
    extension_origins: list[str] = Field(default_factory=list)

    # Engine. Default is the local engine: no external call happens until a provider is chosen.
    #   nvidia    → NVIDIA hosted API catalog (free developer access; development and evaluation only)
    #   anthropic → Claude (paid)
    #   local     → rule-based engine, no AI call
    engine_provider: Literal["nvidia", "anthropic", "local"] = "local"
    # Paid providers are never used as a fallback unless this is explicitly set to true.
    engine_paid_fallback: bool = False
    engine_max_refinements: int = 2

    # Anthropic (paid). Read from the process env or apps/api/.env; server-side only.
    anthropic_api_key: SecretStr | None = Field(
        default=None, validation_alias=AliasChoices("UNI_ANTHROPIC_API_KEY", "ANTHROPIC_API_KEY")
    )
    engine_model: str = "claude-opus-5-5"
    engine_effort: Literal["low", "medium", "high"] = "low"
    engine_timeout_seconds: float = 60.0

    # NVIDIA (OpenAI-compatible). Read from the process env or apps/api/.env; server-side only.
    nvidia_api_key: SecretStr | None = Field(default=None, validation_alias=AliasChoices("UNI_NVIDIA_API_KEY", "NVIDIA_API_KEY"))
    nvidia_base_url: str = Field(
        default="https://integrate.api.nvidia.com/v1",
        validation_alias=AliasChoices("UNI_NVIDIA_BASE_URL", "NVIDIA_BASE_URL"),
    )
    # Fixed-mode model (UNI_ENGINE_ROUTING=fixed). Chosen from the 2026-11-25 benchmark.
    nvidia_model: str = Field(
        default="nvidia/nemotron-3.5-bolt-e4b", validation_alias=AliasChoices("UNI_NVIDIA_MODEL", "NVIDIA_MODEL")
    )
    # Sent as `reasoning_effort` where the model accepts it; empty to omit.
    nvidia_reasoning_effort: Literal["", "none", "minimal", "low", "medium", "high", "max"] = "low"
    nvidia_max_tokens: int = 8192
    nvidia_temperature: float = 0.2
    # Per request. The SDK retries timeouts, 429 and 5xx nvidia_max_retries times, so the worst
    # case an interactive user waits is timeout × (retries + 1) before the local fallback.
    nvidia_timeout_seconds: float = 60.0
    nvidia_max_retries: int = 1
    # The hosted trial API is governed by NVIDIA's API Trial Terms of Service. It is refused in
    # production unless you set this after confirming your licence (a self-hosted NIM is not affected).
    nvidia_hosted_in_production: bool = False

    # Real-time budget. The local engine still answers when the deadline passes.
    engine_deadline_ms: int = 10000  # hard limit for all AI calls of one optimization
    engine_target_ms: int = 5000  # a repair call or quality check only starts inside this
    # Deep optimization: the user chose to wait for a stronger model and an independent evaluation.
    engine_deep_deadline_ms: int = 30000
    engine_deep_target_ms: int = 25000
    # Model router (NVIDIA). auto = pick per request from app/engine/models.json; fixed = NVIDIA_MODEL only.
    engine_routing: Literal["auto", "fixed"] = "auto"
    router_models: list[str] = Field(default_factory=list)  # empty = every model in the registry
    router_registry_path: str = ""  # default app/engine/models.json
    router_scores_path: str = ""  # default app/engine/model_scores.json (written by the benchmark)
    router_metrics_path: str = str(REPO_ROOT / "apps" / "api" / ".cache" / "router_metrics.json")
    router_quality_floor: float = 0.80  # measured quality for the prompt's language (composite / 100)
    router_quality_band: float = 0.03  # take the fastest model within this of the best quality
    router_min_language_ok: float = 0.90  # measured share of answers in the user's language
    router_breaker_threshold: int = 2
    router_breaker_cooldown_seconds: float = 60.0
    router_breaker_max_cooldown_seconds: float = 900.0
    # Health probes for open breakers and excluded models (uses free trial quota; 0 = off).
    router_probe_interval_seconds: float = 300.0

    skills_dir: Path = REPO_ROOT / "skills"

    # Encryption key for stored credentials (MCP tokens). A Fernet key: 32 random bytes, url-safe base64.
    # Generate with: python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
    # Without it, servers that need a token can't be added.
    credential_key: SecretStr | None = None

    # MCP Hub. Remote servers only (Streamable HTTP); private, loopback and link-local addresses are refused
    # unless this is on, which is for local development against your own server and refused in production.
    mcp_allow_private_networks: bool = False
    mcp_connect_timeout_seconds: float = 15.0
    mcp_call_timeout_seconds: float = 30.0
    rate_limit_mcp_per_minute: int = 20

    # Names of the secrets that came from the OS credential store (for /health and the CLI; never the values).
    keyring_loaded: list[str] = Field(default_factory=list, exclude=True)

    # Abuse protection (in-process; swap for Redis when running >1 instance)
    rate_limit_optimize_per_minute: int = 20
    rate_limit_optimize_anonymous_per_minute: int = 5
    rate_limit_auth_per_minute: int = 10

    @model_validator(mode="after")
    def _secrets_from_keyring(self) -> "Settings":
        """A local install (UNI_ENV=local): a secret not set in the env or .env is read from the OS credential
        store (written by `python -m app.cli`). The env always wins. Development, tests and production never look
        there, so a developer checkout and a Community Preview install on the same computer don't share secrets."""
        if self.env != "local":
            return self
        for field_name, entry in KEYRING_FIELDS.items():
            current = getattr(self, field_name)
            unset = current is None or (field_name == "jwt_secret" and current.get_secret_value() == DEV_JWT_SECRET)
            if unset and (value := read_keyring(entry)):
                setattr(self, field_name, SecretStr(value))
                self.keyring_loaded.append(entry)
        if self.env == "local" and self.jwt_secret.get_secret_value() == DEV_JWT_SECRET:
            logging.getLogger("uni").warning("UNI_ENV=local without a JWT secret: run setup.bat (or python -m app.cli init)")
        return self

    @model_validator(mode="after")
    def _guard_production(self) -> "Settings":
        if self.env == "production":
            secret = self.jwt_secret.get_secret_value()
            if secret.startswith("dev-only") or len(secret) < 32:
                raise ValueError("UNI_JWT_SECRET must be set to a random value of 32+ chars in production")
            if self.mcp_allow_private_networks:
                raise ValueError("UNI_MCP_ALLOW_PRIVATE_NETWORKS must be off in production (SSRF protection)")
            if self.database_url.startswith("sqlite"):
                raise ValueError("Use PostgreSQL (postgresql+asyncpg://...) in production")
            if self.engine_provider == "nvidia" and self.nvidia_is_hosted_trial and not self.nvidia_hosted_in_production:
                raise ValueError(
                    "The NVIDIA hosted API (integrate.api.nvidia.com) is for development and evaluation under "
                    "NVIDIA's API Trial Terms. Point UNI_NVIDIA_BASE_URL at a licensed/self-hosted NIM, choose "
                    "another provider, or set UNI_NVIDIA_HOSTED_IN_PRODUCTION=true once your licence allows it."
                )
        return self

    @property
    def nvidia_is_hosted_trial(self) -> bool:
        return "integrate.api.nvidia.com" in self.nvidia_base_url

    @property
    def is_dev(self) -> bool:
        return self.env != "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()
