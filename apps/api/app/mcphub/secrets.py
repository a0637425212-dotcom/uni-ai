"""Encryption at rest for credentials users give UNI.AI (MCP bearer tokens).

Fernet (AES-128-CBC + HMAC-SHA256) with a key from `UNI_CREDENTIAL_KEY`. The plaintext is only held in
memory for the request that uses it; it is never logged, never returned by the API and never sent anywhere
but the server it belongs to.
"""

from cryptography.fernet import Fernet, InvalidToken

from app.config import get_settings
from app.errors import ApiError


def _fernet() -> Fernet:
    key = get_settings().credential_key
    if key is None:
        raise ApiError(
            503,
            "credential_storage_unavailable",
            "This server can't store tokens yet: UNI_CREDENTIAL_KEY isn't configured. Servers without a token still work.",
        )
    try:
        return Fernet(key.get_secret_value().encode())
    except ValueError as exc:
        raise ApiError(503, "credential_storage_unavailable", "UNI_CREDENTIAL_KEY is not a valid key.") from exc


def encrypt(plaintext: str) -> bytes:
    return _fernet().encrypt(plaintext.encode())


def decrypt(ciphertext: bytes) -> str:
    try:
        return _fernet().decrypt(ciphertext).decode()
    except InvalidToken as exc:
        raise ApiError(
            409, "credential_unreadable", "The saved token can't be read (the key changed). Enter the token again."
        ) from exc
