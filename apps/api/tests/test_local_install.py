"""The local Community Preview: loopback-only launcher, secrets from the OS credential store, the setup CLI."""

import pytest
from pydantic import SecretStr
from sqlalchemy import select

import app.config as config
from app import cli
from app.config import DEV_JWT_SECRET, Settings
from app.serve import is_loopback


@pytest.mark.parametrize("host", ["127.0.0.1", "localhost", "::1", "[::1]", "127.0.0.2"])
def test_loopback_addresses_are_allowed(host):
    assert is_loopback(host)


@pytest.mark.parametrize("host", ["0.0.0.0", "::", "192.168.1.20", "10.0.0.5", "example.com", ""])  # noqa: S104
def test_network_addresses_are_not_loopback(host):
    assert not is_loopback(host)


def test_serve_refuses_a_network_address_outside_production(monkeypatch, capsys):
    from app import serve

    monkeypatch.setenv("UNI_HOST", "0.0.0.0")  # noqa: S104
    monkeypatch.setattr(serve, "get_settings", lambda: Settings(env="local"))
    monkeypatch.setattr(serve.uvicorn, "run", lambda *a, **k: pytest.fail("must not start"))
    assert serve.main() == 2
    assert "Refusing to listen on 0.0.0.0" in capsys.readouterr().err


def test_local_mode_reads_missing_secrets_from_the_credential_store(monkeypatch):
    store = {"UNI_JWT_SECRET": "k" * 48, "NVIDIA_API_KEY": "nvapi-test-value"}
    monkeypatch.setattr(config, "read_keyring", lambda name: store.get(name))
    monkeypatch.delenv("NVIDIA_API_KEY", raising=False)
    monkeypatch.delenv("UNI_NVIDIA_API_KEY", raising=False)
    s = Settings(env="local", _env_file=None)
    assert s.jwt_secret.get_secret_value() == "k" * 48
    assert s.nvidia_api_key == SecretStr("nvapi-test-value")
    assert s.anthropic_api_key is None
    assert sorted(s.keyring_loaded) == ["NVIDIA_API_KEY", "UNI_JWT_SECRET"]


def test_the_environment_wins_over_the_credential_store(monkeypatch):
    monkeypatch.setattr(config, "read_keyring", lambda name: "from-store")
    monkeypatch.setenv("NVIDIA_API_KEY", "from-env")
    s = Settings(env="local", _env_file=None)
    assert s.nvidia_api_key.get_secret_value() == "from-env"
    assert "NVIDIA_API_KEY" not in s.keyring_loaded


@pytest.mark.parametrize("env", ["development", "test", "production"])
def test_only_a_local_install_reads_the_credential_store(monkeypatch, env):
    monkeypatch.setattr(config, "read_keyring", lambda name: pytest.fail("credential store read"))
    kwargs = {"jwt_secret": SecretStr("p" * 40), "database_url": "postgresql+asyncpg://u@h/db"} if env == "production" else {}
    s = Settings(env=env, _env_file=None, **kwargs)
    assert s.keyring_loaded == []


@pytest.fixture
def env_file(tmp_path, monkeypatch):
    path = tmp_path / ".env"
    monkeypatch.setattr(cli, "ENV_FILE", path)
    monkeypatch.setattr(cli, "keyring_available", lambda: False)
    monkeypatch.setattr(cli, "read_keyring", lambda name: None)
    return path


def test_init_writes_a_local_env_with_generated_secrets_and_keeps_them(env_file):
    assert cli.main(["init"]) == 0
    env = cli.read_env()
    assert env["UNI_ENV"] == "local"
    assert env["UNI_ENGINE_PROVIDER"] == "local"
    assert env["UNI_ENGINE_PAID_FALLBACK"] == "false"
    assert len(env["UNI_JWT_SECRET"]) >= 32 and env["UNI_JWT_SECRET"] != DEV_JWT_SECRET
    assert env["UNI_CREDENTIAL_KEY"]
    first = env["UNI_JWT_SECRET"]
    assert cli.main(["init"]) == 0  # running setup again changes nothing
    assert cli.read_env()["UNI_JWT_SECRET"] == first


def test_write_env_keeps_comments_and_removes_keys(env_file):
    env_file.write_text("# comment\nA=1\nB=2\n", encoding="utf-8")
    cli.write_env({"A": "3", "B": None, "C": "4"})
    assert env_file.read_text(encoding="utf-8") == "# comment\nA=3\nC=4\n"


def test_configure_ai_switches_to_the_local_engine_without_a_key(env_file):
    cli.write_env({"UNI_ENGINE_PROVIDER": "nvidia"})
    assert cli.main(["configure-ai", "--provider", "local"]) == 0
    assert cli.read_env()["UNI_ENGINE_PROVIDER"] == "local"


def test_configure_ai_stores_the_key_and_never_turns_on_paid_fallback(env_file, monkeypatch):
    monkeypatch.setattr(cli.getpass, "getpass", lambda prompt="": "sk-ant-test-value")
    assert cli.main(["configure-ai", "--provider", "anthropic", "--yes"]) == 0
    env = cli.read_env()
    assert env["UNI_ENGINE_PROVIDER"] == "anthropic"
    assert env["UNI_ENGINE_PAID_FALLBACK"] == "false"
    assert env["ANTHROPIC_API_KEY"] == "sk-ant-test-value"  # no credential store in this test: falls back to .env


def test_configure_ai_without_a_key_changes_nothing(env_file, monkeypatch):
    monkeypatch.setattr(cli.getpass, "getpass", lambda prompt="": "")
    assert cli.main(["configure-ai", "--provider", "nvidia", "--yes"]) == 1
    assert "UNI_ENGINE_PROVIDER" not in cli.read_env()


async def test_local_password_reset_changes_the_hash_and_signs_out_devices(app, client, monkeypatch):
    from app.db import get_db
    from app.models import Device, User
    from app.security import verify_password
    from tests.conftest import signup

    await signup(client, "local@example.com")
    monkeypatch.setattr("app.db.get_db", app.dependency_overrides[get_db])
    assert await cli._reset("LOCAL@example.com", "new-password-42") is True
    assert await cli._reset("nobody@example.com", "new-password-42") is False
    async for db in app.dependency_overrides[get_db]():
        user = (await db.execute(select(User).where(User.email == "local@example.com"))).scalar_one()
        assert verify_password("new-password-42", user.password_hash)
        devices = (await db.execute(select(Device).where(Device.user_id == user.id))).scalars().all()
        assert devices and all(d.revoked_at is not None for d in devices)
