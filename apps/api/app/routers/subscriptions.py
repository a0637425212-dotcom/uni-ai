"""Subscription manager (spec §34): subscriptions the user enters, spending, renewals, reminders, insights.

Honesty rules this module keeps:
- Every subscription here is entered by the user (`source = "manual"`). No AI provider offers an official API
  for consumer billing, so nothing is synced and nothing is labelled as synced.
- Consumer plans and API billing are separate (`kind`); totals never mix them.
- Totals are per currency. There is no exchange-rate source, so currencies are never converted or summed.
- Trials, paused and cancelled subscriptions are not counted as spending; the summary says how many were left out.
- Insights state their evidence and their limits. "Underused" is only offered where UNI.AI can see activity at
  all (ChatGPT and Claude, through the extension), only with activity tracking on, and it only counts prompts
  optimized with UNI.AI.
- Nothing here buys, changes or cancels a subscription. Links go to the provider's own billing page.
"""

import calendar
from datetime import date, timedelta
from typing import Literal

from fastapi import APIRouter, Response, status
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import func, select

from app.catalog import OTHER, PROVIDERS, provider_name
from app.deps import Auth, DbDep, parse_uuid
from app.errors import ApiError
from app.models import AuditLog, OptimizationEvent, Profile, Subscription, utcnow

router = APIRouter(prefix="/v1/me/subscriptions", tags=["subscriptions"])

Kind = Literal["consumer", "api"]
Cycle = Literal["monthly", "annual"]
Status = Literal["active", "trial", "paused", "canceled"]

MAX_SUBSCRIPTIONS = 100
MAX_PRICE_MINOR = 100_000_000  # 1,000,000.00 in a two-decimal currency
UNDERUSED_WINDOW_DAYS = 30
CALENDAR_DAYS = 365
SYNC_NOTE = (
    "Entered by you. No AI provider offers an official API for consumer subscription billing, "
    "so nothing here is synced from a provider."
)


# ---------------------------------------------------------------- schemas


def _clean(v: str | None) -> str | None:
    if v is None:
        return None
    v = " ".join(v.split())
    return v or None


class _Fields(BaseModel):
    model_config = ConfigDict(extra="forbid")

    @field_validator("provider_id", check_fields=False)
    @classmethod
    def _known_provider(cls, v: str | None) -> str | None:
        if v is not None and v != OTHER and v not in PROVIDERS:
            raise ValueError("unknown provider")
        return v

    @field_validator("currency", check_fields=False)
    @classmethod
    def _iso_currency(cls, v: str | None) -> str | None:
        if v is None:
            return None
        v = v.strip().upper()
        if len(v) != 3 or not v.isascii() or not v.isalpha():
            raise ValueError("use a three-letter ISO 4217 code, e.g. USD")
        return v

    @field_validator("plan", "provider_name", "notes", mode="before", check_fields=False)
    @classmethod
    def _strip(cls, v: str | None) -> str | None:
        return _clean(v)


class SubscriptionIn(_Fields):
    provider_id: str
    provider_name: str | None = Field(default=None, max_length=120)
    kind: Kind = "consumer"
    plan: str = Field(min_length=1, max_length=120)
    price_minor: int = Field(ge=0, le=MAX_PRICE_MINOR)
    currency: str
    billing_cycle: Cycle
    renewal_date: date | None = None
    status: Status = "active"
    remind_days_before: int = Field(default=7, ge=0, le=60)
    notes: str | None = Field(default=None, max_length=1000)


class SubscriptionPatch(_Fields):
    provider_id: str | None = None
    provider_name: str | None = Field(default=None, max_length=120)
    kind: Kind | None = None
    plan: str | None = Field(default=None, min_length=1, max_length=120)
    price_minor: int | None = Field(default=None, ge=0, le=MAX_PRICE_MINOR)
    currency: str | None = None
    billing_cycle: Cycle | None = None
    renewal_date: date | None = None
    status: Status | None = None
    remind_days_before: int | None = Field(default=None, ge=0, le=60)
    notes: str | None = Field(default=None, max_length=1000)


class SubscriptionOut(BaseModel):
    id: str
    provider_id: str
    provider_name: str
    kind: Kind
    plan: str
    price_minor: int
    currency: str
    billing_cycle: Cycle
    renewal_date: date | None
    next_renewal: date | None
    days_until_renewal: int | None
    status: Status
    remind_days_before: int
    notes: str | None
    source: str
    last_synced_at: str | None
    created_at: str
    monthly_minor: int  # what it costs per month (annual ÷ 12, rounded)
    annual_minor: int  # what it costs per year (monthly × 12)


class Total(BaseModel):
    kind: Kind
    currency: str
    monthly_minor: int
    annual_minor: int
    count: int


class Renewal(BaseModel):
    subscription_id: str
    date: date
    price_minor: int
    currency: str


class Insight(BaseModel):
    kind: Literal["duplicate", "underused", "no_renewal_date"]
    title: str
    evidence: str
    limitation: str
    subscription_ids: list[str]


class Summary(BaseModel):
    as_of: date
    note: str
    totals: list[Total]
    not_counted: dict[str, int]
    renewals: list[Renewal]
    reminders_due: list[str]
    insights: list[Insight]
    activity_tracking: bool


class SubscriptionList(BaseModel):
    items: list[SubscriptionOut]
    summary: Summary


# ---------------------------------------------------------------- date maths


def add_months(d: date, months: int) -> date:
    """Same day `months` later, clamped to the month's last day (Jan 31 + 1 month = Feb 28/29)."""
    y, m = divmod(d.month - 1 + months, 12)
    year, month = d.year + y, m + 1
    return date(year, month, min(d.day, calendar.monthrange(year, month)[1]))


def _step(cycle: str) -> int:
    return 12 if cycle == "annual" else 1


def next_renewal(sub: Subscription, today: date) -> date | None:
    """The first renewal on or after today. Computed from the entered date each time, so the day never drifts."""
    if sub.renewal_date is None or sub.status == "canceled":
        return None
    step = _step(sub.billing_cycle)
    if sub.renewal_date >= today:
        return sub.renewal_date
    months = (today.year - sub.renewal_date.year) * 12 + (today.month - sub.renewal_date.month)
    k = max(0, months // step)
    while (d := add_months(sub.renewal_date, k * step)) < today:
        k += 1
    return d


def renewals_until(sub: Subscription, today: date, horizon: date) -> list[date]:
    first = next_renewal(sub, today)
    if first is None or sub.status not in ("active", "trial"):
        return []
    step = _step(sub.billing_cycle)
    out, k = [], 0
    while (d := add_months(first, k * step)) <= horizon:
        out.append(d)
        k += 1
    return out


def monthly_minor(sub: Subscription) -> int:
    return round(sub.price_minor / 12) if sub.billing_cycle == "annual" else sub.price_minor


def annual_minor(sub: Subscription) -> int:
    return sub.price_minor if sub.billing_cycle == "annual" else sub.price_minor * 12


# ---------------------------------------------------------------- summary


def _out(sub: Subscription, today: date) -> SubscriptionOut:
    nxt = next_renewal(sub, today)
    return SubscriptionOut(
        id=str(sub.id),
        provider_id=sub.provider_id,
        provider_name=provider_name(sub.provider_id, sub.provider_name),
        kind=sub.kind,  # type: ignore[arg-type]
        plan=sub.plan,
        price_minor=sub.price_minor,
        currency=sub.currency,
        billing_cycle=sub.billing_cycle,  # type: ignore[arg-type]
        renewal_date=sub.renewal_date,
        next_renewal=nxt,
        days_until_renewal=(nxt - today).days if nxt else None,
        status=sub.status,  # type: ignore[arg-type]
        remind_days_before=sub.remind_days_before,
        notes=sub.notes,
        source=sub.source,
        last_synced_at=sub.last_synced_at.isoformat() if sub.last_synced_at else None,
        created_at=sub.created_at.isoformat(),
        monthly_minor=monthly_minor(sub),
        annual_minor=annual_minor(sub),
    )


def _money(minor: int, currency: str) -> str:
    return f"{minor / 100:,.2f} {currency}"


def _duplicates(subs: list[Subscription]) -> list[Insight]:
    groups: dict[tuple[str, str], list[Subscription]] = {}
    for s in subs:
        if s.status == "canceled":
            continue
        key = (s.kind, (s.provider_name or "").casefold() if s.provider_id == OTHER else s.provider_id)
        groups.setdefault(key, []).append(s)
    out = []
    for group in groups.values():
        if len(group) < 2:
            continue
        name = provider_name(group[0].provider_id, group[0].provider_name)
        plans = ", ".join(f"{s.plan} ({_money(s.price_minor, s.currency)} {s.billing_cycle})" for s in group)
        out.append(
            Insight(
                kind="duplicate",
                title=f"{len(group)} {name} subscriptions",
                evidence=f"You entered {len(group)} {name} subscriptions that are not cancelled: {plans}.",
                limitation="They may be deliberate, for example two accounts or a personal and a team plan.",
                subscription_ids=[str(s.id) for s in group],
            )
        )
    return out


async def _underused(db, user_id, subs: list[Subscription], tracking: bool, now) -> list[Insight]:
    if not tracking:
        return []
    since = now - timedelta(days=UNDERUSED_WINDOW_DAYS)
    candidates = [
        s
        for s in subs
        if s.kind == "consumer"
        and s.status == "active"
        and PROVIDERS.get(s.provider_id, {}).get("observable")
        and s.created_at <= since
    ]
    if not candidates:
        return []
    rows = await db.execute(
        select(OptimizationEvent.platform, func.count())
        .where(OptimizationEvent.user_id == user_id, OptimizationEvent.created_at >= since)
        .group_by(OptimizationEvent.platform)
    )
    seen = dict(rows.all())
    out = []
    for s in candidates:
        if seen.get(s.provider_id, 0):
            continue
        name = provider_name(s.provider_id)
        out.append(
            Insight(
                kind="underused",
                title=f"Possibly underused: {name}",
                evidence=(
                    f"UNI.AI saw no optimized prompt on {name} in the last {UNDERUSED_WINDOW_DAYS} days. "
                    f"The plan costs {_money(monthly_minor(s), s.currency)} a month."
                ),
                limitation=(
                    f"UNI.AI only sees prompts you optimize with it, not your other use of {name}. "
                    "Check your own usage before you change anything."
                ),
                subscription_ids=[str(s.id)],
            )
        )
    return out


async def _summary(db, auth, subs: list[Subscription]) -> Summary:
    now = utcnow()
    today = now.date()
    horizon = today + timedelta(days=CALENDAR_DAYS)
    profile = await db.get(Profile, auth.user.id)
    tracking = bool(profile.track_activity) if profile else True

    totals: dict[tuple[str, str], Total] = {}
    not_counted = {"trial": 0, "paused": 0, "canceled": 0}
    renewals: list[Renewal] = []
    reminders: list[str] = []
    for s in subs:
        if s.status != "active":
            not_counted[s.status] = not_counted.get(s.status, 0) + 1
        else:
            t = totals.setdefault(
                (s.kind, s.currency), Total(kind=s.kind, currency=s.currency, monthly_minor=0, annual_minor=0, count=0)
            )  # type: ignore[arg-type]
            t.monthly_minor += monthly_minor(s)
            t.annual_minor += annual_minor(s)
            t.count += 1
        dates = renewals_until(s, today, horizon)
        renewals += [Renewal(subscription_id=str(s.id), date=d, price_minor=s.price_minor, currency=s.currency) for d in dates]
        if dates and s.remind_days_before and (dates[0] - today).days <= s.remind_days_before:
            reminders.append(str(s.id))

    insights = _duplicates(subs) + await _underused(db, auth.user.id, subs, tracking, now)
    missing = [s for s in subs if s.status in ("active", "trial") and s.renewal_date is None]
    if missing:
        insights.append(
            Insight(
                kind="no_renewal_date",
                title=f"{len(missing)} without a renewal date",
                evidence=(
                    ", ".join(f"{provider_name(s.provider_id, s.provider_name)} {s.plan}" for s in missing)
                    + " has no renewal date, so it is missing from the calendar and reminders."
                    if len(missing) == 1
                    else ", ".join(f"{provider_name(s.provider_id, s.provider_name)} {s.plan}" for s in missing)
                    + " have no renewal date, so they are missing from the calendar and reminders."
                ),
                limitation="Add the date from the provider's billing page.",
                subscription_ids=[str(s.id) for s in missing],
            )
        )

    return Summary(
        as_of=today,
        note=SYNC_NOTE,
        totals=sorted(totals.values(), key=lambda t: (t.kind, t.currency)),
        not_counted=not_counted,
        renewals=sorted(renewals, key=lambda r: r.date),
        reminders_due=reminders,
        insights=insights,
        activity_tracking=tracking,
    )


# ---------------------------------------------------------------- endpoints


async def _all(db, auth) -> list[Subscription]:
    rows = await db.execute(select(Subscription).where(Subscription.user_id == auth.user.id).order_by(Subscription.created_at))
    return list(rows.scalars().all())


async def _own(db, auth, sub_id: str) -> Subscription:
    sub = await db.get(Subscription, parse_uuid(sub_id, "subscription"))
    if sub is None or sub.user_id != auth.user.id:
        raise ApiError(404, "not_found", "No such subscription.")
    return sub


def _check(sub: Subscription) -> None:
    if sub.provider_id == OTHER and not sub.provider_name:
        raise ApiError(422, "invalid_request", "provider_name: name the provider when it isn't in the list.")
    if sub.provider_id != OTHER:
        sub.provider_name = None


@router.get("", response_model=SubscriptionList)
async def list_subscriptions(auth: Auth, db: DbDep) -> SubscriptionList:
    subs = await _all(db, auth)
    today = utcnow().date()
    return SubscriptionList(items=[_out(s, today) for s in subs], summary=await _summary(db, auth, subs))


@router.post("", response_model=SubscriptionOut, status_code=status.HTTP_201_CREATED)
async def create_subscription(body: SubscriptionIn, auth: Auth, db: DbDep) -> SubscriptionOut:
    count = (await db.execute(select(func.count()).where(Subscription.user_id == auth.user.id))).scalar_one()
    if count >= MAX_SUBSCRIPTIONS:
        raise ApiError(409, "limit_reached", f"You can track up to {MAX_SUBSCRIPTIONS} subscriptions.")
    sub = Subscription(user_id=auth.user.id, source="manual", **body.model_dump())
    _check(sub)
    db.add(sub)
    db.add(AuditLog(user_id=auth.user.id, action="subscription.created", detail={"provider_id": sub.provider_id}))
    await db.commit()
    return _out(sub, utcnow().date())


@router.patch("/{sub_id}", response_model=SubscriptionOut)
async def update_subscription(sub_id: str, body: SubscriptionPatch, auth: Auth, db: DbDep) -> SubscriptionOut:
    sub = await _own(db, auth, sub_id)
    changes = body.model_dump(exclude_unset=True)
    for key in ("provider_id", "kind", "plan", "price_minor", "currency", "billing_cycle", "status", "remind_days_before"):
        if key in changes and changes[key] is None:
            raise ApiError(422, "invalid_request", f"{key}: can't be empty.")
    for key, value in changes.items():
        setattr(sub, key, value)
    _check(sub)
    db.add(AuditLog(user_id=auth.user.id, action="subscription.updated", detail={"fields": sorted(changes)}))
    await db.commit()
    return _out(sub, utcnow().date())


@router.delete("/{sub_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_subscription(sub_id: str, auth: Auth, db: DbDep) -> Response:
    sub = await _own(db, auth, sub_id)
    await db.delete(sub)
    db.add(AuditLog(user_id=auth.user.id, action="subscription.deleted", detail={"provider_id": sub.provider_id}))
    await db.commit()
    return Response(status_code=204)
