"""Authentication (spec §42): signup, login, refresh rotation, logout, email verification,
password reset, extension pairing, device management."""

import uuid
from datetime import timedelta
from typing import Literal

from fastapi import APIRouter, Request, Response, status
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.deps import Auth, DbDep, parse_uuid
from app.errors import ApiError
from app.mailer import send_email
from app.models import AuditLog, AuthToken, Device, Profile, User, utcnow
from app.ratelimit import client_ip, limiter
from app.security import (
    create_access_token,
    hash_password,
    hash_token,
    new_opaque_token,
    new_pairing_code,
    password_needs_rehash,
    verify_password,
)

router = APIRouter(prefix="/v1/auth", tags=["auth"])
devices_router = APIRouter(prefix="/v1/devices", tags=["devices"])


# ---------------------------------------------------------------- schemas


class Credentials(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    email: EmailStr
    password: str = Field(min_length=1, max_length=256)
    device_name: str = Field(default="Web browser", max_length=120)


PASSWORD_RULE = "Use at least 10 characters, mixing letters with numbers or symbols."  # noqa: S105 - not a secret


def password_ok(v: str) -> bool:
    has_letter = any(c.isalpha() for c in v)
    has_other = any(not c.isalpha() for c in v)
    return len(v) >= 10 and has_letter and has_other


class SignupRequest(Credentials):
    password: str = Field(min_length=10, max_length=256)

    @field_validator("password")
    @classmethod
    def _strength(cls, v: str) -> str:
        if not password_ok(v):
            raise ValueError(PASSWORD_RULE)
        return v


class UserOut(BaseModel):
    id: str
    email: str
    email_verified: bool
    plan: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"  # noqa: S105
    expires_in: int
    refresh_token: str
    device_id: str
    user: UserOut


class RefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=20, max_length=200)


class TokenOnly(BaseModel):
    token: str = Field(min_length=6, max_length=200)


class EmailOnly(BaseModel):
    email: EmailStr


class ResetRequest(BaseModel):
    token: str = Field(min_length=20, max_length=200)
    password: str = Field(min_length=10, max_length=256)


class PairRequest(BaseModel):
    code: str = Field(min_length=8, max_length=12)
    device_name: str = Field(default="Chrome extension", max_length=120)


class PairCodeOut(BaseModel):
    code: str
    expires_in: int


class DeviceOut(BaseModel):
    id: str
    kind: str
    name: str
    created_at: str
    last_seen_at: str
    current: bool


class Message(BaseModel):
    message: str


# ---------------------------------------------------------------- helpers


def _user_out(u: User) -> UserOut:
    return UserOut(id=str(u.id), email=u.email, email_verified=u.email_verified_at is not None, plan=u.plan)


async def _issue(db: AsyncSession, user: User, kind: str, name: str) -> TokenResponse:
    settings = get_settings()
    refresh = new_opaque_token()
    device = Device(
        user_id=user.id,
        kind=kind,
        name=name[:120] or kind,
        refresh_token_hash=hash_token(refresh),
        refresh_expires_at=utcnow() + timedelta(days=settings.refresh_token_days),
    )
    db.add(device)
    await db.flush()
    access, ttl = create_access_token(user.id, device.id)
    await db.commit()
    return TokenResponse(
        access_token=access, expires_in=ttl, refresh_token=refresh, device_id=str(device.id), user=_user_out(user)
    )


async def _new_single_use(db: AsyncSession, user: User, purpose: str, ttl: timedelta, token: str) -> None:
    # Invalidate earlier unused tokens of the same purpose.
    await db.execute(
        update(AuthToken)
        .where(AuthToken.user_id == user.id, AuthToken.purpose == purpose, AuthToken.used_at.is_(None))
        .values(used_at=utcnow())
    )
    db.add(AuthToken(user_id=user.id, purpose=purpose, token_hash=hash_token(token), expires_at=utcnow() + ttl))


async def _consume(db: AsyncSession, purpose: str, token: str) -> AuthToken:
    row = (
        await db.execute(select(AuthToken).where(AuthToken.purpose == purpose, AuthToken.token_hash == hash_token(token)))
    ).scalar_one_or_none()
    if row is None or row.used_at is not None or row.expires_at < utcnow():
        raise ApiError(400, "invalid_or_expired_token", "This link or code is invalid or has expired.")
    row.used_at = utcnow()
    return row


async def _send_verification(db: AsyncSession, user: User) -> None:
    settings = get_settings()
    token = new_opaque_token()
    await _new_single_use(db, user, "verify_email", timedelta(hours=settings.email_token_hours), token)
    await db.commit()
    await send_email(
        user.email,
        "Verify your UNI.AI email",
        f"Confirm your email address:\n{settings.app_url}/verify-email?token={token}\n\n"
        f"This link expires in {settings.email_token_hours} hours.",
    )


def _rate(request: Request, scope: str) -> None:
    limiter.check(f"{scope}:{client_ip(request)}", get_settings().rate_limit_auth_per_minute)


# ---------------------------------------------------------------- routes


@router.post("/signup", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def signup(body: SignupRequest, request: Request, db: DbDep) -> TokenResponse:
    _rate(request, "signup")
    email = body.email.lower()
    if (await db.execute(select(User.id).where(User.email == email))).first():
        raise ApiError(409, "email_taken", "An account with this email already exists. Sign in instead.")
    user = User(email=email, password_hash=hash_password(body.password))
    user.profile = Profile()
    db.add(user)
    await db.flush()
    db.add(AuditLog(user_id=user.id, action="auth.signup"))
    await _send_verification(db, user)
    return await _issue(db, user, "web", body.device_name)


@router.post("/login", response_model=TokenResponse)
async def login(body: Credentials, request: Request, db: DbDep) -> TokenResponse:
    _rate(request, "login")
    limiter.check(f"login-email:{body.email.lower()}", 10, 15 * 60)
    user = (await db.execute(select(User).where(User.email == body.email.lower()))).scalar_one_or_none()
    if not verify_password(body.password, user.password_hash if user else None) or user is None:
        raise ApiError(401, "invalid_credentials", "Email or password is incorrect.")
    if password_needs_rehash(user.password_hash):
        user.password_hash = hash_password(body.password)
    db.add(AuditLog(user_id=user.id, action="auth.login"))
    return await _issue(db, user, "web", body.device_name)


REUSE_GRACE_SECONDS = 10


async def _detect_reuse(db: AsyncSession, token_hash: str) -> None:
    """A refresh token that was already rotated is being presented again. Either the client retried
    (two tabs refreshing at once: allowed for a few seconds, still refused) or someone copied the token.
    Outside the grace window, sign that device out so the copy and the original both stop working."""
    device = (
        await db.execute(select(Device).where(Device.previous_refresh_hash == token_hash, Device.revoked_at.is_(None)))
    ).scalar_one_or_none()
    if device is None or device.rotated_at is None:
        return
    if (utcnow() - device.rotated_at).total_seconds() <= REUSE_GRACE_SECONDS:
        return
    device.revoked_at = utcnow()
    db.add(AuditLog(user_id=device.user_id, action="auth.refresh_reuse", detail={"device_id": str(device.id)}))
    await db.commit()
    raise ApiError(401, "session_revoked", "This session was signed out because its sign-in token was used twice.")


@router.post("/refresh", response_model=TokenResponse)
async def refresh(body: RefreshRequest, request: Request, db: DbDep) -> TokenResponse:
    _rate(request, "refresh")
    token_hash = hash_token(body.refresh_token)
    device = (await db.execute(select(Device).where(Device.refresh_token_hash == token_hash))).scalar_one_or_none()
    if device is None:
        await _detect_reuse(db, token_hash)
        raise ApiError(401, "invalid_refresh_token", "Your session has expired. Sign in again.")
    if device.revoked_at is not None or device.refresh_expires_at < utcnow():
        raise ApiError(401, "invalid_refresh_token", "Your session has expired. Sign in again.")
    user = await db.get(User, device.user_id)
    assert user is not None
    # Rotate: the old refresh token stops working immediately.
    new_refresh = new_opaque_token()
    device.previous_refresh_hash = token_hash
    device.rotated_at = utcnow()
    device.refresh_token_hash = hash_token(new_refresh)
    device.refresh_expires_at = utcnow() + timedelta(days=get_settings().refresh_token_days)
    device.last_seen_at = utcnow()
    access, ttl = create_access_token(user.id, device.id)
    await db.commit()
    return TokenResponse(
        access_token=access, expires_in=ttl, refresh_token=new_refresh, device_id=str(device.id), user=_user_out(user)
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(auth: Auth, db: DbDep) -> Response:
    auth.device.revoked_at = utcnow()
    await db.commit()
    return Response(status_code=204)


@router.get("/me", response_model=UserOut)
async def me(auth: Auth) -> UserOut:
    return _user_out(auth.user)


@router.post("/verify-email", response_model=Message)
async def verify_email(body: TokenOnly, request: Request, db: DbDep) -> Message:
    _rate(request, "verify")
    row = await _consume(db, "verify_email", body.token)
    user = await db.get(User, row.user_id)
    assert user is not None
    user.email_verified_at = user.email_verified_at or utcnow()
    db.add(AuditLog(user_id=user.id, action="auth.email_verified"))
    await db.commit()
    return Message(message="Email verified.")


@router.post("/resend-verification", response_model=Message)
async def resend_verification(auth: Auth, request: Request, db: DbDep) -> Message:
    limiter.check(f"resend:{auth.user.id}", 3, 15 * 60)
    if auth.user.email_verified_at is None:
        await _send_verification(db, auth.user)
    return Message(message="If your email isn't verified yet, we've sent a new link.")


@router.post("/password/forgot", response_model=Message)
async def forgot_password(body: EmailOnly, request: Request, db: DbDep) -> Message:
    _rate(request, "forgot")
    settings = get_settings()
    user = (await db.execute(select(User).where(User.email == body.email.lower()))).scalar_one_or_none()
    if user is not None:
        token = new_opaque_token()
        await _new_single_use(db, user, "reset_password", timedelta(minutes=settings.reset_token_minutes), token)
        await db.commit()
        await send_email(
            user.email,
            "Reset your UNI.AI password",
            f"Reset your password:\n{settings.app_url}/reset-password?token={token}\n\n"
            f"This link expires in {settings.reset_token_minutes} minutes. If you didn't ask for this, ignore this email.",
        )
    # Same answer either way: no account enumeration.
    return Message(message="If an account exists for that email, we've sent a reset link.")


@router.post("/password/reset", response_model=Message)
async def reset_password(body: ResetRequest, request: Request, db: DbDep) -> Message:
    _rate(request, "reset")
    if not password_ok(body.password):
        raise ApiError(422, "weak_password", PASSWORD_RULE)
    row = await _consume(db, "reset_password", body.token)
    user = await db.get(User, row.user_id)
    assert user is not None
    user.password_hash = hash_password(body.password)
    # Sign out everywhere after a reset.
    await db.execute(update(Device).where(Device.user_id == user.id, Device.revoked_at.is_(None)).values(revoked_at=utcnow()))
    db.add(AuditLog(user_id=user.id, action="auth.password_reset"))
    await db.commit()
    return Message(message="Password updated. Sign in with your new password.")


@router.post("/pair", response_model=TokenResponse)
async def pair_extension(body: PairRequest, request: Request, db: DbDep) -> TokenResponse:
    """Exchange a short-lived code (shown in the dashboard) for an extension session.
    The extension never sees the user's password."""
    _rate(request, "pair")
    row = await _consume(db, "pair_device", body.code.strip().upper())
    user = await db.get(User, row.user_id)
    assert user is not None
    db.add(AuditLog(user_id=user.id, action="device.paired", detail={"kind": "extension"}))
    return await _issue(db, user, "extension", body.device_name)


# ---------------------------------------------------------------- devices


@devices_router.post("/pair-code", response_model=PairCodeOut)
async def create_pair_code(auth: Auth, db: DbDep) -> PairCodeOut:
    limiter.check(f"paircode:{auth.user.id}", 5, 60)
    minutes = get_settings().pairing_code_minutes
    code = new_pairing_code()
    await _new_single_use(db, auth.user, "pair_device", timedelta(minutes=minutes), code)
    await db.commit()
    return PairCodeOut(code=code, expires_in=minutes * 60)


@devices_router.get("", response_model=list[DeviceOut])
async def list_devices(auth: Auth, db: DbDep) -> list[DeviceOut]:
    rows = (
        await db.execute(
            select(Device).where(Device.user_id == auth.user.id, Device.revoked_at.is_(None)).order_by(Device.last_seen_at.desc())
        )
    ).scalars()
    return [
        DeviceOut(
            id=str(d.id),
            kind=d.kind,
            name=d.name,
            created_at=d.created_at.isoformat(),
            last_seen_at=d.last_seen_at.isoformat(),
            current=d.id == auth.device.id,
        )
        for d in rows
    ]


@devices_router.delete("/{device_id}", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_device(device_id: str, auth: Auth, db: DbDep) -> Response:
    did: uuid.UUID = parse_uuid(device_id, "device")
    device = (await db.execute(select(Device).where(Device.id == did, Device.user_id == auth.user.id))).scalar_one_or_none()
    if device is None:
        raise ApiError(404, "not_found", "No such device.")
    device.revoked_at = utcnow()
    db.add(AuditLog(user_id=auth.user.id, action="device.revoked", detail={"kind": device.kind}))
    await db.commit()
    return Response(status_code=204)
