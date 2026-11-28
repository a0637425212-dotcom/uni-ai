import uuid
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.errors import ApiError
from app.models import Device, User, utcnow
from app.security import InvalidToken, decode_access_token

DbDep = Annotated[AsyncSession, Depends(get_db)]


@dataclass
class AuthContext:
    user: User
    device: Device


def _bearer(request: Request) -> str | None:
    header = request.headers.get("authorization", "")
    scheme, _, token = header.partition(" ")
    return token.strip() if scheme.lower() == "bearer" and token.strip() else None


async def _resolve(db: AsyncSession, token: str) -> AuthContext:
    try:
        user_id, device_id = decode_access_token(token)
    except InvalidToken as exc:
        raise ApiError(401, "invalid_token", "Your session has expired. Sign in again.") from exc
    row = (
        await db.execute(
            select(User, Device).join(Device, Device.user_id == User.id).where(User.id == user_id, Device.id == device_id)
        )
    ).first()
    if row is None:
        raise ApiError(401, "invalid_token", "Your session has expired. Sign in again.")
    user, device = row
    if device.revoked_at is not None:
        raise ApiError(401, "session_revoked", "This session was signed out.")
    # Cheap heartbeat for the device list; at most one write per minute per device.
    now = utcnow()
    if (now - device.last_seen_at).total_seconds() > 60:
        device.last_seen_at = now
        await db.commit()
    return AuthContext(user=user, device=device)


async def require_auth(request: Request, db: DbDep) -> AuthContext:
    token = _bearer(request)
    if token is None:
        raise ApiError(401, "unauthorized", "Sign in to continue.")
    return await _resolve(db, token)


async def optional_auth(request: Request, db: DbDep) -> AuthContext | None:
    token = _bearer(request)
    return await _resolve(db, token) if token else None


Auth = Annotated[AuthContext, Depends(require_auth)]
OptionalAuth = Annotated[AuthContext | None, Depends(optional_auth)]


def parse_uuid(value: str, what: str = "resource") -> uuid.UUID:
    try:
        return uuid.UUID(value)
    except ValueError as exc:
        raise ApiError(404, "not_found", f"No such {what}.") from exc
