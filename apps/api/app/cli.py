"""Local install helper: `uv run python -m app.cli <command>` from apps/api.

  init               Create apps/api/.env for a local install and generate its secrets (safe to run again).
  configure-ai       Choose the engine: the local engine (no key), or your own NVIDIA or Anthropic key.
  status             What is configured: mode, engine, which secrets exist (names only, never values).
  reset-password     Set a new password for an account on this computer (there is no email locally).

Secrets go to the operating system's credential store (Windows Credential Manager) through `keyring`.
If no credential store is available they are written to apps/api/.env instead, and the command says so.
Keys are read with a hidden prompt: never pass them on the command line, where they end up in shell history.
"""

import argparse
import asyncio
import contextlib
import getpass
import secrets
import sys
from pathlib import Path

from app.config import KEYRING_FIELDS, KEYRING_SERVICE, read_keyring

API_DIR = Path(__file__).resolve().parents[1]
ENV_FILE = API_DIR / ".env"

LOCAL_ENV = {
    "UNI_ENV": "local",
    "UNI_DATABASE_URL": "sqlite+aiosqlite:///./uni.db",
    "UNI_APP_URL": "http://localhost:3001",
    "UNI_CORS_ORIGINS": '["http://localhost:3001","http://127.0.0.1:3001"]',
    "UNI_ENGINE_PROVIDER": "local",
    "UNI_ENGINE_PAID_FALLBACK": "false",
}

PROVIDERS = {
    "local": {
        "name": "Local engine",
        "key": None,
        "terms": (
            "Rule-based, runs inside the UNI API on this computer. No key, no account, no network call.\n"
            "Results are labelled 'local engine' and are simpler than an AI model's."
        ),
    },
    "nvidia": {
        "name": "NVIDIA API catalog (your own key, free developer access)",
        "key": "NVIDIA_API_KEY",
        "terms": (
            "Get a key at https://build.nvidia.com (NVIDIA account required).\n"
            "Use is governed by NVIDIA's API Trial Terms of Service: development and evaluation, with request\n"
            "and credit limits that NVIDIA sets and can change. Read them before you use it.\n"
            "Your prompts are sent from this computer to NVIDIA's hosted API when you click Optimize."
        ),
    },
    "anthropic": {
        "name": "Anthropic Claude (your own key, paid)",
        "key": "ANTHROPIC_API_KEY",
        "terms": (
            "Get a key at https://console.anthropic.com. Every optimization is billed to YOUR Anthropic account\n"
            "at Anthropic's API prices, under Anthropic's terms and usage policies. Set a spend limit there.\n"
            "Your prompts are sent from this computer to Anthropic's API when you click Optimize."
        ),
    },
}


# ------------------------------------------------------------------ .env and credential store


def read_env() -> dict[str, str]:
    if not ENV_FILE.exists():
        return {}
    out: dict[str, str] = {}
    for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.lstrip().startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip()
    return out


def write_env(updates: dict[str, str | None]) -> None:
    """Set (or, with None, remove) keys in apps/api/.env, keeping every other line and comment."""
    lines = ENV_FILE.read_text(encoding="utf-8").splitlines() if ENV_FILE.exists() else []
    seen: set[str] = set()
    out: list[str] = []
    for line in lines:
        key = line.split("=", 1)[0].strip() if "=" in line and not line.lstrip().startswith("#") else None
        if key in updates:
            seen.add(key)
            if updates[key] is not None:
                out.append(f"{key}={updates[key]}")
            continue
        out.append(line)
    out += [f"{k}={v}" for k, v in updates.items() if k not in seen and v is not None]
    ENV_FILE.write_text("\n".join(out) + "\n", encoding="utf-8")


def keyring_available() -> bool:
    try:
        import keyring
        from keyring.backends import fail

        return not isinstance(keyring.get_keyring(), fail.Keyring)
    except Exception:  # noqa: BLE001
        return False


def store_secret(name: str, value: str) -> str:
    """Store in the credential store; fall back to .env. Returns where it went."""
    if keyring_available():
        import keyring

        keyring.set_password(KEYRING_SERVICE, name, value)
        write_env({name: None})  # a stale copy in .env would win over the credential store
        return "Windows Credential Manager" if sys.platform == "win32" else "the system credential store"
    write_env({name: value})
    return f"{ENV_FILE} (no credential store available on this system)"


def delete_secret(name: str) -> None:
    if keyring_available():
        import keyring

        with contextlib.suppress(Exception):  # nothing stored under that name
            keyring.delete_password(KEYRING_SERVICE, name)
    write_env({name: None})


def has_secret(name: str) -> str | None:
    if read_env().get(name):
        return ".env"
    if read_keyring(name):
        return "credential store"
    return None


# ------------------------------------------------------------------ commands


def cmd_init(_: argparse.Namespace) -> int:
    created = not ENV_FILE.exists()
    current = read_env()
    write_env({k: v for k, v in LOCAL_ENV.items() if k not in current})
    if current.get("UNI_ENV") not in (None, "local"):
        print(f"Note: {ENV_FILE} already sets UNI_ENV={current['UNI_ENV']}; left as it is.")
    if not has_secret("UNI_JWT_SECRET"):
        where = store_secret("UNI_JWT_SECRET", secrets.token_urlsafe(48))
        print(f"Generated a sign-in secret, stored in {where}.")
    if not has_secret("UNI_CREDENTIAL_KEY"):
        from cryptography.fernet import Fernet

        where = store_secret("UNI_CREDENTIAL_KEY", Fernet.generate_key().decode())
        print(f"Generated an encryption key for saved MCP tokens, stored in {where}.")
    print(("Created " if created else "Checked ") + str(ENV_FILE))
    return 0


def cmd_configure_ai(args: argparse.Namespace) -> int:
    choice = args.provider
    if choice is None:
        print("Which engine should UNI.AI use?\n")
        for i, p in enumerate(PROVIDERS.values(), 1):
            print(f"  {i}. {p['name']}")
        raw = input("\nNumber [1]: ").strip() or "1"
        try:
            choice = list(PROVIDERS)[int(raw) - 1]
        except (ValueError, IndexError):
            print("Not a choice. Nothing changed.")
            return 1
    p = PROVIDERS[choice]
    print(f"\n{p['name']}\n{p['terms']}\n")
    if p["key"]:
        if not args.yes and input("Continue? [y/N]: ").strip().lower() not in ("y", "yes"):
            print("Nothing changed.")
            return 1
        key = getpass.getpass(f"Paste your {p['key']} (hidden; leave empty to keep the saved one): ").strip()
        if key:
            print(f"Saved to {store_secret(p['key'], key)}.")
        elif not has_secret(p["key"]):
            print("No key saved, so the engine stays as it was.")
            return 1
    write_env({"UNI_ENGINE_PROVIDER": choice, "UNI_ENGINE_PAID_FALLBACK": "false"})
    print(f"Engine set to '{choice}'. Paid fallback stays off. Restart UNI.AI (stop.bat, then start.bat).")
    return 0


def cmd_remove_keys(_: argparse.Namespace) -> int:
    for name in ("NVIDIA_API_KEY", "ANTHROPIC_API_KEY"):
        delete_secret(name)
    write_env({"UNI_ENGINE_PROVIDER": "local"})
    print("Removed the saved provider keys. The engine is back to the local engine.")
    return 0


def cmd_status(_: argparse.Namespace) -> int:
    from app.config import get_settings

    s = get_settings()
    print(f"Mode:            {s.env}")
    print(f"Engine:          {s.engine_provider} (paid fallback {'on' if s.engine_paid_fallback else 'off'})")
    print(f"Database:        {s.database_url}")
    print(f"Settings file:   {ENV_FILE} ({'present' if ENV_FILE.exists() else 'missing: run setup.bat'})")
    print(f"Credential store: {'available' if keyring_available() else 'not available (secrets live in .env)'}")
    for name in KEYRING_FIELDS.values():
        print(f"  {name:<20} {has_secret(name) or 'not set'}")
    return 0


async def _reset(email: str, password: str) -> bool:
    from sqlalchemy import select, update

    from app.db import get_db
    from app.models import AuditLog, Device, User, utcnow
    from app.security import hash_password

    async for db in get_db():
        user = (await db.execute(select(User).where(User.email == email.lower()))).scalar_one_or_none()
        if user is None:
            return False
        user.password_hash = hash_password(password)
        await db.execute(update(Device).where(Device.user_id == user.id, Device.revoked_at.is_(None)).values(revoked_at=utcnow()))
        db.add(AuditLog(user_id=user.id, action="auth.password_reset", detail={"via": "local_cli"}))
        await db.commit()
    return True


def cmd_reset_password(args: argparse.Namespace) -> int:
    from app.config import get_settings
    from app.routers.auth import PASSWORD_RULE, password_ok

    if get_settings().env not in ("local", "development"):
        print("Only for a local install. A deployed API resets passwords by email.")
        return 1
    email = args.email or input("Account email: ").strip()
    pw = getpass.getpass("New password (hidden): ")
    if not password_ok(pw):
        print(PASSWORD_RULE)
        return 1
    if getpass.getpass("Repeat it: ") != pw:
        print("The two passwords don't match. Nothing changed.")
        return 1
    if not asyncio.run(_reset(email, pw)):
        print(f"No account with the email {email} on this computer.")
        return 1
    print("Password updated. Every device was signed out: sign in again, and pair the extension again.")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli", description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("init").set_defaults(func=cmd_init)
    c = sub.add_parser("configure-ai")
    c.add_argument("--provider", choices=list(PROVIDERS))
    c.add_argument("--yes", action="store_true", help="skip the terms confirmation")
    c.set_defaults(func=cmd_configure_ai)
    sub.add_parser("remove-keys").set_defaults(func=cmd_remove_keys)
    sub.add_parser("status").set_defaults(func=cmd_status)
    r = sub.add_parser("reset-password")
    r.add_argument("--email")
    r.set_defaults(func=cmd_reset_password)
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
