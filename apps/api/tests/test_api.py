import re

from app.mailer import outbox
from tests.conftest import bearer, signup


async def test_health(client):
    r = await client.get("/health")
    assert r.status_code == 200
    assert r.json()["engine"]["configured"] is False


async def test_signup_login_refresh_rotation_logout(client):
    tokens = await signup(client)
    assert tokens["user"]["email_verified"] is False

    r = await client.post("/v1/auth/login", json={"email": "ADA@example.com", "password": "correct-horse-9"})
    assert r.status_code == 200
    login = r.json()

    r = await client.post("/v1/auth/refresh", json={"refresh_token": login["refresh_token"]})
    assert r.status_code == 200
    rotated = r.json()
    # Old refresh token is dead after rotation.
    r = await client.post("/v1/auth/refresh", json={"refresh_token": login["refresh_token"]})
    assert r.status_code == 401

    assert (await client.post("/v1/auth/logout", headers=bearer(rotated))).status_code == 204
    assert (await client.get("/v1/auth/me", headers=bearer(rotated))).status_code == 401


async def test_signup_validation(client):
    r = await client.post("/v1/auth/signup", json={"email": "a@example.com", "password": "short"})
    assert r.status_code == 422 and r.json()["error"]["code"] == "invalid_request"
    r = await client.post("/v1/auth/signup", json={"email": "a@example.com", "password": "onlyletterslong"})
    assert r.status_code == 422
    await signup(client, "dup@example.com")
    r = await client.post("/v1/auth/signup", json={"email": "dup@example.com", "password": "correct-horse-9"})
    assert r.status_code == 409


async def test_wrong_password_is_generic(client):
    await signup(client)
    for email in ("ada@example.com", "nobody@example.com"):
        r = await client.post("/v1/auth/login", json={"email": email, "password": "wrong-password-1"})
        assert r.status_code == 401 and r.json()["error"]["code"] == "invalid_credentials"


def _token_from_mail(email: str) -> str:
    msg = outbox.last_to(email)
    assert msg is not None
    return re.search(r"token=([\w-]+)", msg["body"]).group(1)


async def test_email_verification(client):
    tokens = await signup(client)
    token = _token_from_mail("ada@example.com")
    assert (await client.post("/v1/auth/verify-email", json={"token": token})).status_code == 200
    assert (await client.get("/v1/auth/me", headers=bearer(tokens))).json()["email_verified"] is True
    # Single use.
    assert (await client.post("/v1/auth/verify-email", json={"token": token})).status_code == 400


async def test_password_reset_signs_out_everywhere(client):
    tokens = await signup(client)
    r = await client.post("/v1/auth/password/forgot", json={"email": "ada@example.com"})
    assert r.status_code == 200
    # Unknown emails get the same answer (no enumeration).
    r2 = await client.post("/v1/auth/password/forgot", json={"email": "ghost@example.com"})
    assert r2.json() == r.json()
    token = _token_from_mail("ada@example.com")
    r = await client.post("/v1/auth/password/reset", json={"token": token, "password": "new-password-42"})
    assert r.status_code == 200
    assert (await client.get("/v1/auth/me", headers=bearer(tokens))).status_code == 401
    r = await client.post("/v1/auth/login", json={"email": "ada@example.com", "password": "new-password-42"})
    assert r.status_code == 200


async def test_extension_pairing_and_device_revoke(client):
    web = await signup(client)
    code = (await client.post("/v1/devices/pair-code", headers=bearer(web))).json()["code"]
    assert re.fullmatch(r"[A-Z2-9]{4}-[A-Z2-9]{4}", code)
    r = await client.post("/v1/auth/pair", json={"code": code.lower(), "device_name": "Chrome on laptop"})
    assert r.status_code == 200
    ext = r.json()
    assert (await client.post("/v1/auth/pair", json={"code": code})).status_code == 400  # single use

    devices = (await client.get("/v1/devices", headers=bearer(web))).json()
    ext_dev = next(d for d in devices if d["kind"] == "extension")
    assert (await client.delete(f"/v1/devices/{ext_dev['id']}", headers=bearer(web))).status_code == 204
    assert (await client.get("/v1/auth/me", headers=bearer(ext))).status_code == 401


async def test_anonymous_optimize_works_in_local_mode(client):
    r = await client.post("/v1/optimize", json={"prompt": "Create an ad for my perfume brand.", "platform": "chatgpt"})
    assert r.status_code == 200
    body = r.json()
    assert body["engine_mode"] == "local" and body["saved"] is False
    assert body["mode"] == "auto" and body["resolved_mode"] in ("quick", "deep")
    assert body["validation"]["status"] == "skipped"  # validation is for AI-written prompts only


async def test_optimize_accepts_quick_deep_auto_and_older_mode_names(client):
    for mode, resolved in (("quick", "quick"), ("deep", "deep"), ("advanced", "deep")):
        body = (await client.post("/v1/optimize", json={"prompt": "Write a haiku about rain.", "mode": mode})).json()
        assert body["resolved_mode"] == resolved
    assert (await client.post("/v1/optimize", json={"prompt": "hi", "mode": "turbo"})).status_code == 422


async def test_profile_default_mode_uses_the_new_names(client):
    h = bearer(await signup(client))
    assert (await client.get("/v1/me/profile", headers=h)).json()["default_mode"] == "auto"
    r = await client.patch("/v1/me/profile", headers=h, json={"default_mode": "advanced"})  # an older dashboard
    assert r.status_code == 200 and r.json()["default_mode"] == "deep"
    assert (await client.patch("/v1/me/profile", headers=h, json={"default_mode": "quick"})).json()["default_mode"] == "quick"


async def test_optimize_rejects_bad_input(client):
    assert (await client.post("/v1/optimize", json={"prompt": ""})).status_code == 422
    assert (await client.post("/v1/optimize", json={"prompt": "x" * 20_001})).status_code == 422
    assert (await client.post("/v1/optimize", json={"prompt": "hi", "platform": "myspace"})).status_code == 422
    assert (await client.post("/v1/optimize", json={"prompt": "hi", "unknown": 1})).status_code == 422


async def test_anonymous_rate_limit(client):
    for _ in range(5):
        assert (await client.post("/v1/optimize", json={"prompt": "hello"})).status_code == 200
    r = await client.post("/v1/optimize", json={"prompt": "hello"})
    assert r.status_code == 429 and "Retry-After" in r.headers


async def test_history_is_opt_in(client):
    t = await signup(client)
    h = bearer(t)
    r = await client.post("/v1/optimize", headers=h, json={"prompt": "write a slogan for my cafe", "save_to_history": True})
    assert r.json()["saved"] is False
    assert any("history sync is off" in w for w in r.json()["warnings"])
    assert (await client.get("/v1/me/history", headers=h)).json()["total"] == 0

    assert (await client.patch("/v1/me/profile", headers=h, json={"sync_prompt_history": True})).status_code == 200
    r = await client.post("/v1/optimize", headers=h, json={"prompt": "write a slogan for my cafe", "save_to_history": True})
    assert r.json()["saved"] is True
    page = (await client.get("/v1/me/history", headers=h)).json()
    assert page["total"] == 1
    item_id = page["items"][0]["id"]
    assert (await client.patch(f"/v1/me/history/{item_id}", headers=h, json={"favorite": True})).status_code == 204
    assert (await client.get("/v1/me/history?favorites=true", headers=h)).json()["total"] == 1

    # Turning sync off deletes synced history.
    await client.patch("/v1/me/profile", headers=h, json={"sync_prompt_history": False})
    assert (await client.get("/v1/me/history", headers=h)).json()["total"] == 0


async def test_tenant_isolation(client):
    a = bearer(await signup(client, "a@example.com"))
    b = bearer(await signup(client, "b@example.com"))
    await client.patch("/v1/me/profile", headers=a, json={"sync_prompt_history": True})
    await client.post("/v1/optimize", headers=a, json={"prompt": "secret plan for a", "save_to_history": True})
    item = (await client.get("/v1/me/history", headers=a)).json()["items"][0]
    assert (await client.get("/v1/me/history", headers=b)).json()["total"] == 0
    assert (await client.delete(f"/v1/me/history/{item['id']}", headers=b)).status_code == 404
    assert (await client.patch(f"/v1/me/history/{item['id']}", headers=b, json={"favorite": True})).status_code == 404


async def test_usage_summary_counts_observed_only(client):
    h = bearer(await signup(client))
    await client.post("/v1/optimize", headers=h, json={"prompt": "Create an ad for my perfume brand.", "platform": "claude"})
    u = (await client.get("/v1/me/usage", headers=h)).json()
    assert u["optimizations"] == 1 and u["local_optimizations"] == 1
    assert u["by_platform"] == {"claude": 1}
    assert u["source"] == "observed" and "not your total usage" in u["note"]

    await client.patch("/v1/me/profile", headers=h, json={"track_activity": False})
    await client.post("/v1/optimize", headers=h, json={"prompt": "another one"})
    assert (await client.get("/v1/me/usage", headers=h)).json()["optimizations"] == 1


async def test_skill_preferences_apply(client):
    h = bearer(await signup(client))
    await client.put("/v1/me/skill-preferences", headers=h, json={"skill_id": "marketing.copywriting", "state": "disabled"})
    r = await client.post("/v1/optimize", headers=h, json={"prompt": "Create an ad for my perfume brand."})
    assert "marketing.copywriting" not in {s["id"] for s in r.json()["skills"]}


async def test_export_and_delete_account(client):
    t = await signup(client)
    h = bearer(t)
    export = (await client.get("/v1/me/export", headers=h)).json()
    assert export["user"]["email"] == "ada@example.com"
    assert (await client.request("DELETE", "/v1/me", headers=h, json={"password": "wrong-pass-1"})).status_code == 403
    assert (await client.request("DELETE", "/v1/me", headers=h, json={"password": "correct-horse-9"})).status_code == 204
    r = await client.post("/v1/auth/login", json={"email": "ada@example.com", "password": "correct-horse-9"})
    assert r.status_code == 401


async def test_skills_endpoint(client):
    skills = (await client.get("/v1/skills")).json()["skills"]
    assert any(s["id"] == "marketing.copywriting" for s in skills)


async def test_error_envelope_and_headers(client):
    r = await client.get("/v1/me/profile")
    assert r.status_code == 401 and r.json()["error"]["code"] == "unauthorized"
    assert r.headers["x-content-type-options"] == "nosniff"
    r = await client.get("/v1/me/profile", headers={"Authorization": "Bearer not-a-jwt"})
    assert r.status_code == 401 and r.json()["error"]["code"] == "invalid_token"


async def test_reusing_a_rotated_refresh_token_signs_that_device_out(client, monkeypatch):
    from app.routers import auth as auth_router

    tokens = await signup(client)
    old = tokens["refresh_token"]
    new = (await client.post("/v1/auth/refresh", json={"refresh_token": old})).json()

    # A retry within the grace window (two tabs refreshing at once) is refused but doesn't sign anyone out.
    r = await client.post("/v1/auth/refresh", json={"refresh_token": old})
    assert r.status_code == 401 and r.json()["error"]["code"] == "invalid_refresh_token"
    assert (await client.get("/v1/auth/me", headers=bearer(new))).status_code == 200

    # Later, the old token showing up again means it was copied: the device is revoked for everyone.
    monkeypatch.setattr(auth_router, "REUSE_GRACE_SECONDS", -1)
    r = await client.post("/v1/auth/refresh", json={"refresh_token": old})
    assert r.status_code == 401 and r.json()["error"]["code"] == "session_revoked"
    assert (await client.get("/v1/auth/me", headers=bearer(new))).status_code == 401
    assert (await client.post("/v1/auth/refresh", json={"refresh_token": new["refresh_token"]})).status_code == 401

    # Other devices of the same user are untouched.
    other = (await client.post("/v1/auth/login", json={"email": "ada@example.com", "password": "correct-horse-9"})).json()
    assert (await client.get("/v1/auth/me", headers=bearer(other))).status_code == 200


async def test_an_unknown_refresh_token_revokes_nothing(client):
    tokens = await signup(client)
    r = await client.post("/v1/auth/refresh", json={"refresh_token": "x" * 43})
    assert r.status_code == 401 and r.json()["error"]["code"] == "invalid_refresh_token"
    assert (await client.get("/v1/auth/me", headers=bearer(tokens))).status_code == 200
