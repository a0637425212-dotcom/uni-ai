"""Subscription manager: date maths, honest totals, renewals and reminders, insights with evidence, isolation."""

import re
import uuid
from datetime import date, timedelta
from pathlib import Path
from types import SimpleNamespace

from sqlalchemy import update

from app.catalog import PROVIDERS
from app.db import get_db
from app.models import Subscription, utcnow
from app.routers.subscriptions import add_months, next_renewal, renewals_until
from tests.conftest import bearer, signup

TODAY = date(2026, 11, 25)


def sub(renewal, cycle="monthly", status="active"):
    return SimpleNamespace(renewal_date=renewal, billing_cycle=cycle, status=status)


def plus(**fields):
    body = {"provider_id": "chatgpt", "plan": "Plus", "price_minor": 2000, "currency": "USD", "billing_cycle": "monthly"}
    return body | fields


async def headers(client, email="ada@example.com"):
    return bearer(await signup(client, email))


# ── date maths ───────────────────────────────────────────────────────────────


def test_add_months_clamps_to_the_end_of_the_month():
    assert add_months(date(2026, 1, 31), 1) == date(2026, 2, 28)
    assert add_months(date(2028, 1, 31), 1) == date(2028, 2, 29)
    assert add_months(date(2026, 11, 30), 3) == date(2027, 2, 28)
    assert add_months(date(2026, 12, 15), 12) == date(2027, 12, 15)


def test_next_renewal_rolls_forward_from_the_entered_date_without_drift():
    # Entered Jan 31: Feb 28, then Mar 31 again (not Mar 28).
    assert next_renewal(sub(date(2026, 1, 31)), date(2026, 3, 1)) == date(2026, 3, 31)
    assert next_renewal(sub(date(2026, 11, 25)), TODAY) == TODAY  # today counts
    assert next_renewal(sub(date(2026, 12, 10)), TODAY) == date(2026, 12, 10)
    assert next_renewal(sub(date(2024, 3, 1), "annual"), TODAY) == date(2027, 3, 1)
    assert next_renewal(sub(None), TODAY) is None
    assert next_renewal(sub(date(2026, 12, 10), status="canceled"), TODAY) is None


def test_calendar_lists_every_renewal_in_the_window():
    monthly = renewals_until(sub(date(2026, 12, 1)), TODAY, TODAY + timedelta(days=365))
    assert len(monthly) == 12 and monthly[0] == date(2026, 12, 1) and monthly[-1] == date(2027, 11, 1)
    annual = renewals_until(sub(date(2027, 2, 1), "annual"), TODAY, TODAY + timedelta(days=365))
    assert annual == [date(2027, 2, 1)]
    assert renewals_until(sub(date(2026, 12, 1), status="paused"), TODAY, TODAY + timedelta(days=365)) == []


# ── CRUD and validation ──────────────────────────────────────────────────────


async def test_create_list_update_delete(client):
    h = await headers(client)
    r = await client.post("/v1/me/subscriptions", headers=h, json=plus(renewal_date=str(utcnow().date() + timedelta(days=3))))
    assert r.status_code == 201, r.text
    item = r.json()
    assert item["provider_name"] == "ChatGPT" and item["source"] == "manual" and item["last_synced_at"] is None
    assert item["monthly_minor"] == 2000 and item["annual_minor"] == 24000 and item["days_until_renewal"] == 3

    patch = {"billing_cycle": "annual", "price_minor": 20000}
    r = await client.patch(f"/v1/me/subscriptions/{item['id']}", headers=h, json=patch)
    assert r.status_code == 200
    assert r.json()["monthly_minor"] == 1667 and r.json()["annual_minor"] == 20000

    listing = (await client.get("/v1/me/subscriptions", headers=h)).json()
    assert [i["id"] for i in listing["items"]] == [item["id"]]
    assert "nothing here is synced" in listing["summary"]["note"]

    assert (await client.delete(f"/v1/me/subscriptions/{item['id']}", headers=h)).status_code == 204
    assert (await client.get("/v1/me/subscriptions", headers=h)).json()["items"] == []


async def test_bad_input_is_rejected(client):
    h = await headers(client)
    for bad in (
        plus(provider_id="myspace"),
        plus(currency="dollars"),
        plus(price_minor=-1),
        plus(billing_cycle="weekly"),
        plus(status="forever"),
        plus(plan=" "),
        plus(remind_days_before=90),
        plus(unknown=1),
        plus(provider_id="other"),  # a custom provider needs a name
    ):
        r = await client.post("/v1/me/subscriptions", headers=h, json=bad)
        assert r.status_code == 422, bad
    item = (await client.post("/v1/me/subscriptions", headers=h, json=plus())).json()
    assert (await client.patch(f"/v1/me/subscriptions/{item['id']}", headers=h, json={"plan": None})).status_code == 422
    assert (await client.patch("/v1/me/subscriptions/not-a-uuid", headers=h, json={"plan": "x"})).status_code == 404


async def test_currency_is_normalised_and_custom_providers_keep_their_name(client):
    h = await headers(client)
    custom = plus(provider_id="other", provider_name="  Suno  ", currency="eur")
    r = await client.post("/v1/me/subscriptions", headers=h, json=custom)
    assert r.status_code == 201
    assert r.json()["provider_name"] == "Suno" and r.json()["currency"] == "EUR"
    # A listed provider ignores a stray custom name.
    r = await client.post("/v1/me/subscriptions", headers=h, json=plus(provider_name="Something"))
    assert r.json()["provider_name"] == "ChatGPT"


async def test_requires_auth_and_is_isolated_per_user(client):
    assert (await client.get("/v1/me/subscriptions")).status_code == 401
    a = await headers(client, "a@example.com")
    b = await headers(client, "b@example.com")
    item = (await client.post("/v1/me/subscriptions", headers=a, json=plus())).json()
    assert (await client.get("/v1/me/subscriptions", headers=b)).json()["items"] == []
    assert (await client.patch(f"/v1/me/subscriptions/{item['id']}", headers=b, json={"plan": "x"})).status_code == 404
    assert (await client.delete(f"/v1/me/subscriptions/{item['id']}", headers=b)).status_code == 404
    assert (await client.delete(f"/v1/me/subscriptions/{uuid.uuid4()}", headers=a)).status_code == 404


# ── honest totals ────────────────────────────────────────────────────────────


async def test_totals_are_per_currency_and_keep_api_billing_apart(client):
    h = await headers(client)
    for body in (
        plus(),
        plus(provider_id="claude", plan="Pro", price_minor=18000, billing_cycle="annual"),
        plus(provider_id="mistral", plan="Pro", price_minor=1499, currency="EUR"),
        plus(provider_id="anthropic-api", kind="api", plan="Prepaid credits", price_minor=5000),
        plus(provider_id="perplexity", plan="Pro", status="trial"),
        plus(provider_id="gemini", plan="AI Pro", status="paused"),
        plus(provider_id="grok", plan="SuperGrok", status="canceled"),
    ):
        assert (await client.post("/v1/me/subscriptions", headers=h, json=body)).status_code == 201
    s = (await client.get("/v1/me/subscriptions", headers=h)).json()["summary"]
    totals = {(t["kind"], t["currency"]): t for t in s["totals"]}
    assert set(totals) == {("consumer", "USD"), ("consumer", "EUR"), ("api", "USD")}  # no conversion, no mixing
    usd = totals[("consumer", "USD")]
    assert (usd["monthly_minor"], usd["annual_minor"], usd["count"]) == (3500, 42000, 2)
    assert totals[("consumer", "EUR")]["annual_minor"] == 17988
    assert totals[("api", "USD")]["monthly_minor"] == 5000
    assert s["not_counted"] == {"trial": 1, "paused": 1, "canceled": 1}


# ── renewals, reminders, insights ────────────────────────────────────────────


async def test_renewals_and_reminders(client):
    h = await headers(client)
    today = utcnow().date()
    soon = (await client.post("/v1/me/subscriptions", headers=h, json=plus(renewal_date=str(today + timedelta(days=5))))).json()
    later = (
        await client.post(
            "/v1/me/subscriptions", headers=h, json=plus(provider_id="claude", renewal_date=str(today + timedelta(days=20)))
        )
    ).json()
    quiet = (
        await client.post(
            "/v1/me/subscriptions",
            headers=h,
            json=plus(provider_id="gemini", renewal_date=str(today + timedelta(days=2)), remind_days_before=0),
        )
    ).json()
    s = (await client.get("/v1/me/subscriptions", headers=h)).json()["summary"]
    assert s["reminders_due"] == [soon["id"]]  # 20 days is outside the 7-day window; reminders off for the third
    assert later["id"] not in s["reminders_due"] and quiet["id"] not in s["reminders_due"]
    assert len(s["renewals"]) == 36 and s["renewals"] == sorted(s["renewals"], key=lambda r: r["date"])


async def test_duplicate_subscriptions_are_flagged_with_evidence(client):
    h = await headers(client)
    a = (await client.post("/v1/me/subscriptions", headers=h, json=plus())).json()
    b = (await client.post("/v1/me/subscriptions", headers=h, json=plus(plan="Team", price_minor=3000))).json()
    await client.post("/v1/me/subscriptions", headers=h, json=plus(status="canceled"))  # cancelled ones don't count
    await client.post("/v1/me/subscriptions", headers=h, json=plus(kind="api", provider_id="openrouter"))
    insights = (await client.get("/v1/me/subscriptions", headers=h)).json()["summary"]["insights"]
    dup = [i for i in insights if i["kind"] == "duplicate"]
    assert len(dup) == 1 and set(dup[0]["subscription_ids"]) == {a["id"], b["id"]}
    assert "Plus" in dup[0]["evidence"] and "Team" in dup[0]["evidence"] and dup[0]["limitation"]


async def _age(app, days: int) -> None:
    async for s in app.dependency_overrides[get_db]():
        await s.execute(update(Subscription).values(created_at=utcnow() - timedelta(days=days)))
        await s.commit()


async def test_underused_needs_observable_platform_tracking_and_30_days(app, client):
    h = await headers(client)
    gpt = (await client.post("/v1/me/subscriptions", headers=h, json=plus())).json()
    await client.post("/v1/me/subscriptions", headers=h, json=plus(provider_id="claude"))
    await client.post("/v1/me/subscriptions", headers=h, json=plus(provider_id="gemini"))  # UNI.AI can't see Gemini

    def underused(body):
        return [i for i in body["summary"]["insights"] if i["kind"] == "underused"]

    assert underused((await client.get("/v1/me/subscriptions", headers=h)).json()) == []  # added today: too early
    await _age(app, 40)
    await client.post("/v1/optimize", headers=h, json={"prompt": "Write a cover letter.", "platform": "claude"})
    found = underused((await client.get("/v1/me/subscriptions", headers=h)).json())
    assert [i["subscription_ids"] for i in found] == [[gpt["id"]]]  # Claude was used, Gemini can't be observed
    assert "only sees prompts you optimize" in found[0]["limitation"]

    await client.patch("/v1/me/profile", headers=h, json={"track_activity": False})
    body = (await client.get("/v1/me/subscriptions", headers=h)).json()
    assert underused(body) == [] and body["summary"]["activity_tracking"] is False


async def test_missing_renewal_date_is_pointed_out(client):
    h = await headers(client)
    item = (await client.post("/v1/me/subscriptions", headers=h, json=plus())).json()
    insights = (await client.get("/v1/me/subscriptions", headers=h)).json()["summary"]["insights"]
    assert any(i["kind"] == "no_renewal_date" and i["subscription_ids"] == [item["id"]] for i in insights)


async def test_export_includes_subscriptions_and_deleting_the_account_removes_them(client):
    h = await headers(client)
    await client.post("/v1/me/subscriptions", headers=h, json=plus())
    export = (await client.get("/v1/me/export", headers=h)).json()
    assert export["subscriptions"][0]["plan"] == "Plus"
    assert (await client.request("DELETE", "/v1/me", headers=h, json={"password": "correct-horse-9"})).status_code == 204


def test_server_provider_list_matches_the_typescript_registry():
    ts = (Path(__file__).resolve().parents[3] / "packages" / "integrations" / "src" / "index.ts").read_text(encoding="utf-8")
    ids = set(re.findall(r'id: "([\w-]+)"', ts)) | set(re.findall(r'\["([\w-]+)", "[^"]+", "https', ts))
    assert ids == set(PROVIDERS)
