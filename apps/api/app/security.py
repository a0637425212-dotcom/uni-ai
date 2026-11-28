"""Password hashing, access tokens and opaque single-use tokens."""

import hashlib
import hmac
import secrets
import uuid
from datetime import UTC, datetime, timedelta

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

from app.config import get_settings

_hasher = PasswordHasher()  # argon2id with library-recommended parameters
_ALG = "HS256"
_ISSUER = "uni-api"

# A real hash of a random value, used to keep login timing uniform for unknown emails.
_DUMMY_HASH = _hasher.hash(secrets.token_urlsafe(16))


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:
    try:
        return _hasher.verify(password_hash or _DUMMY_HASH, password) and password_hash is not None
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def password_needs_rehash(password_hash: str) -> bool:
    return _hasher.check_needs_rehash(password_hash)


def create_access_token(user_id: uuid.UUID, device_id: uuid.UUID) -> tuple[str, int]:
    settings = get_settings()
    ttl = settings.access_token_minutes * 60
    now = datetime.now(UTC)
    payload = {
        "sub": str(user_id),
        "did": str(device_id),
        "iss": _ISSUER,
        "iat": now,
        "exp": now + timedelta(seconds=ttl),
        "typ": "access",
    }
    token = jwt.encode(payload, settings.jwt_secret.get_secret_value(), algorithm=_ALG)
    return token, ttl


class InvalidToken(Exception):
    pass


def decode_access_token(token: str) -> tuple[uuid.UUID, uuid.UUID]:
    try:
        data = jwt.decode(
            token,
            get_settings().jwt_secret.get_secret_value(),
            algorithms=[_ALG],
            issuer=_ISSUER,
            options={"require": ["exp", "iat", "sub", "did", "typ"]},
        )
        if data.get("typ") != "access":
            raise InvalidToken
        return uuid.UUID(data["sub"]), uuid.UUID(data["did"])
    except (jwt.PyJWTError, ValueError, KeyError) as exc:
        raise InvalidToken from exc


def new_opaque_token() -> str:
    """URL-safe random token (256 bits). Only its hash is ever stored."""
    return secrets.token_urlsafe(32)


def new_pairing_code() -> str:
    """Short human-typeable code for pairing the extension: XXXX-XXXX, unambiguous alphabet."""
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    raw = "".join(secrets.choice(alphabet) for _ in range(8))
    return f"{raw[:4]}-{raw[4:]}"


def hash_token(token: str) -> str:
    """Keyed hash so a leaked DB alone can't be used to forge lookups."""
    key = get_settings().jwt_secret.get_secret_value().encode()
    return hmac.new(
        key, token.strip().upper().encode() if _looks_like_code(token) else token.encode(), hashlib.sha256
    ).hexdigest()


def _looks_like_code(token: str) -> bool:
    t = token.strip()
    return len(t) == 9 and t[4] == "-"
