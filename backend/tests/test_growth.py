"""
Regression tests for the growth features (analytics, referral loop, streak).

Runs with pytest OR standalone:  python tests/test_growth.py
Uses an isolated temp SQLite DB so it never touches the production vetai.db.
"""

import os
import asyncio
import tempfile
import hmac
import json
import time
from urllib.parse import urlencode
from unittest.mock import patch

# Must set env BEFORE importing app modules (config caches settings on first use).
_tmp = tempfile.TemporaryDirectory()
_TMP_DB = os.path.join(_tmp.name, "growth.db")
os.environ["TELEGRAM_BOT_TOKEN"] = "test-token"
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{_TMP_DB}"
os.environ["ADMIN_KEY"] = "test-key"
os.environ.setdefault("DEBUG", "false")

import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.models.database import init_db
from app.routers import analytics, user, webhook, diagnosis, chat, health
from app.telegram_auth import webhook_secret
from app.services.hf_service import AllProvidersDownError
from app.services.growth import parse_referrer


def _make_client():
    app = FastAPI()
    app.include_router(user.router, prefix="/api/v1/users")
    app.include_router(analytics.router, prefix="/api/v1/analytics")
    app.include_router(health.router)
    app.include_router(webhook.router)
    app.include_router(chat.router, prefix="/chat")
    app.include_router(diagnosis.router, prefix="/diagnosis")
    asyncio.run(init_db())
    return TestClient(app)


def test_parse_referrer():
    assert parse_referrer(12345, None) == 12345
    assert parse_referrer(None, "ref_777") == 777
    assert parse_referrer(None, "ref888") == 888
    assert parse_referrer(None, "garbage") is None
    assert parse_referrer(None, None) is None


def signed(uid, start=None, age=0):
    fields = {"user": json.dumps({"id": uid, "first_name": "Тест"}), "auth_date": str(int(time.time()) - age)}
    if start:
        fields["start_param"] = start
    check = "\n".join(f"{k}={v}" for k, v in sorted(fields.items()))
    key = hmac.digest(b"WebAppData", b"test-token", "sha256")
    fields["hash"] = hmac.digest(key, check.encode(), "sha256").hex()
    return urlencode(fields)


@patch("app.routers.user.send_welcome_message", new=lambda *args: None)
def test_referral_and_analytics_flow():
    c = _make_client()

    h = "x-telegram-init-data"
    assert c.get("/api/v1/users/me", headers={"x-telegram-id": "100"}).status_code == 401
    for bad in [signed(100) + "0", signed(100, age=90000), signed(100) + "&user=100"]:
        assert c.get("/diagnosis/history", headers={h: bad}).status_code == 401
    assert c.get("/chat/debug").status_code == 403
    assert c.post("/webhook", json={}).status_code == 403
    assert c.post("/api/v1/users/admin/send-message", headers={"admin-key":"test-key"},
                  json={"target":"invalid", "text":"test"}).status_code == 422
    c.headers[h] = signed(100)
    assert c.post("/api/v1/users/auth", json={"telegram_id": 200, "first_name": "X"}).status_code == 403
    assert c.get("/api/v1/users/me", headers={"x-telegram-id": "200"}).status_code == 403
    # Referrer signs up
    r = c.post("/api/v1/users/auth", json={"telegram_id": 100, "first_name": "Ref"})
    assert r.status_code == 200 and r.json()["is_new"] is True

    c.headers[h] = signed(200, "ref_100")
    # Invitee arrives via referral deep-link
    r = c.post("/api/v1/users/auth",
               json={"telegram_id": 200, "first_name": "Inv", "start_param": "ref_100"})
    assert r.json()["referred"] is True

    # Duplicate signup must NOT double-credit
    r = c.post("/api/v1/users/auth",
               json={"telegram_id": 200, "first_name": "Inv", "start_param": "ref_100"})
    assert r.json()["is_new"] is False

    c.headers[h] = signed(100)
    # Referrer got the reward: +5 daily requests, count = 1
    info = c.get("/api/v1/users/referral-info", headers={"x-telegram-id": "100"}).json()
    assert info["referral_count"] == 1
    assert info["daily_limit"] == 15  # 10 base + 5 bonus

    c.headers[h] = signed(200)
    # Analytics ingest + allowlist
    for ev in ["app_open", "onboarding_complete", "ai_start", "ai_success"]:
        assert c.post("/api/v1/analytics/events",
                      json={"event": ev, "telegram_id": 200, "session_id": "s1"}).json()["ok"]
    assert c.post("/api/v1/analytics/events", json={"event": "__bogus__"}).json()["stored"] is False

    # Public trust stats (no auth, no PII)
    ps = c.get("/api/v1/analytics/public-stats").json()
    assert ps["users"] >= 2 and "checks" in ps

    # Admin funnel is auth-gated and returns data
    assert c.get("/api/v1/analytics/funnel").status_code == 422           # header required
    assert c.get("/api/v1/analytics/funnel",
                 headers={"admin-key": "wrong"}).status_code == 403       # bad key
    f = c.get("/api/v1/analytics/funnel", headers={"admin-key": "test-key"}).json()
    assert f["users_total"] >= 2
    assert f["referrals"]["total"] == 1
    assert f["events"].get("app_open", 0) >= 1

    update = {"message": {"chat": {"type": "private", "id": 300}, "from": {"id": 300}, "text": "/start ref_100"}}
    with patch.object(webhook, "_store_pending_source") as store_source:
        assert c.post("/webhook", json=update).status_code == 403
        assert c.post("/webhook", json=update, headers={"X-Telegram-Bot-Api-Secret-Token":"wrong"}).status_code == 403
        store_source.assert_not_called()
    reply = c.post("/webhook", json=update, headers={"X-Telegram-Bot-Api-Secret-Token": webhook_secret()}).json()
    assert reply["method"] == "sendMessage" and reply["chat_id"] == 300
    assert reply["reply_markup"]["inline_keyboard"][0][0]["web_app"]["url"].startswith("https://andrew32bit.github.io/vetai/")
    c.headers[h] = signed(300)
    body = {"telegram_id": 300, "first_name": "Inv", "ref": 200}
    assert c.post("/api/v1/users/auth", json=body).json()["referred"]
    pet = {"telegram_id": 300, "pet": {"species": "cat"}}
    for _ in range(2):
        assert c.post("/api/v1/users/register", json=pet).is_success
    assert len(c.post("/api/v1/users/auth", json=body).json()["user"]["pets"]) == 1
    assert c.get("/api/v1/users/referral-info", headers={h:signed(100)}).json()["referral_count"] == 2

    with patch.object(chat, "get_chat_response", side_effect=AllProvidersDownError):
        assert c.post("/chat/message", json={"message": "test"}).status_code == 503
    with patch.object(diagnosis, "hf_analyze_photo", side_effect=AllProvidersDownError):
        assert c.post("/diagnosis/photo", files={"photo":("x.jpg", b"test")}).status_code == 503
    with patch.object(diagnosis, "interpret_lab_results_image", side_effect=AllProvidersDownError):
        assert c.post("/diagnosis/lab-results", files={"file":("x.jpg", b"test")}).status_code == 503
        assert c.post("/diagnosis/lab-results", files={"file":("x.pdf", b"bad")}).status_code == 422
    with patch.object(diagnosis, "interpret_lab_results_image", return_value={"unreadable": True}):
        assert c.post("/diagnosis/lab-results", files={"file":("wrong.jpg", b"test")}).status_code == 422
    assert c.get("/api/v1/users/me").json()["usage_today"] == 0

    from app.services.usage_limiter import increment
    asyncio.run(increment(300, "chat", provider="groq"))
    admin = {"admin-key": "test-key"}
    rows = c.get("/api/v1/users/admin/users", headers=admin).json()["users"]
    users = {u["telegram_id"]: u for u in rows}
    assert users[300]["usage_today"] == 1 and users[300]["pets_count"] == 1
    assert users[300]["source"] == "referral"
    assert users[100]["usage_today"] == 0 and users[100]["pets_count"] == 0
    c.headers[h] = signed(12345)
    assert c.post("/api/v1/users/auth", json={"telegram_id": 12345, "first_name": "demo"}).is_success
    totals = c.get("/api/v1/users/admin/stats", headers=admin).json()["users"]
    assert totals["total"] == 4 and totals["excluding_demo"] == 3
    from datetime import datetime, timedelta, timezone
    msk = timezone(timedelta(hours=3))
    midnight = datetime.now(msk).replace(hour=0, minute=0, second=0, microsecond=0)
    change = {"update_id": 771, "my_chat_member": {
        "chat": {"type": "private"}, "date": int(midnight.timestamp()) - 1,
        "old_chat_member": {"status": "member"}, "new_chat_member": {"status": "kicked"},
    }}
    assert c.post("/webhook", json=change).status_code == 403
    secret = {"X-Telegram-Bot-Api-Secret-Token": webhook_secret()}
    for _ in range(2):
        assert c.post("/webhook", json=change, headers=secret).is_success
    change["update_id"] += 1
    change["my_chat_member"].update(date=int(midnight.timestamp()),
                                    old_chat_member={"status":"kicked"}, new_chat_member={"status":"member"})
    assert c.post("/webhook", json=change, headers=secret).is_success
    # The public counter accepts only aggregate signals, never signup or AI-success events.
    public = TestClient(c.app)
    origin = {"Origin": "https://andrew32bit.github.io"}
    path = "/api/v1/analytics/entry/"
    assert public.post(path+"site_view").status_code == 403
    assert public.post(path+"ai_success", headers=origin).status_code == 403
    for event in ["site_view", "site_view", "bot_click", "launch", "login_error"]:
        assert public.post(path+event, headers=origin).status_code == 204
    for index,uid in enumerate([300,400,400,12345,418149698]):
        start = {"update_id": 900+index, "message":{"chat":{"type":"private","id":uid},
                 "from":{"id":uid},"text":"/start","date":int(time.time())}}
        for _ in range(2):
            assert public.post("/webhook", json=start,headers=secret).is_success
    assert c.get("/api/v1/analytics/daily").status_code == 403
    report = c.get("/api/v1/analytics/daily", headers=admin).json()
    entry = report["today_so_far"]["entry"]
    assert entry["site_view"] == 2 and entry["bot_click"] == entry["launch"] == entry["login_error"] == 1
    assert entry["external_openers"] == entry["openers_without_pet_now"] == 1
    assert entry["bot_starters"] == 2 and entry["starters_without_account_now"] == 1
    assert entry["pet_profiles_started"] == 1
    assert report["accounts"] == 3
    assert report["yesterday"]["blocks"] == report["last_7_complete_days"]["blocks"] == 1
    assert report["yesterday"]["unblocks"] == 0
    assert report["today_so_far"]["unblocks"] == 1
    assert report["today_so_far"]["registrations"] == 3
    assert report["today_so_far"]["active"] == 1
    assert report["today_so_far"]["unique_openers"] == 1
    assert not c.post("/api/v1/users/auth", json={"telegram_id": 12345, "first_name": "demo"}).json()["is_new"]
    assert c.post("/signup-alerts/claim", headers={"relay-key":"test-key"}).status_code == 403
    key = hmac.digest(b"test-token", b"vetai/signup-relay/v1", "sha256").hex()
    assert c.get("/admin/signup-alerts", headers=admin).json()["pending"] == 3
    asyncio.run(check_queue())
    assert c.post("/signup-alerts/claim", headers={"relay-key": key}).json() == {"job":None}
    assert c.get("/admin/signup-alerts", headers=admin).json()["sent"] == 3


async def check_queue():
    from app.services.signup_alerts import claim, finish
    jobs = await asyncio.gather(*(claim() for _ in range(4)))
    jobs = sorted([x for x in jobs if x], key=lambda x: x["total"])
    assert [x["total"] for x in jobs] == [1, 2, 3]
    assert set(jobs[0]) == {"total", "created", "lease"}
    for job in jobs:
        assert await finish(job["lease"], job["total"] != 1)
    assert await claim() is None
    retry = await claim(remote=True)
    assert retry["total"] == 1 and retry["lease"] != jobs[0]["lease"]
    assert not await finish(jobs[0]["lease"], True)
    assert await finish(retry["lease"], True)
    assert not await claim(remote=True)



if __name__ == "__main__":
    test_parse_referrer()
    print("test_parse_referrer: OK")
    test_referral_and_analytics_flow()
    print("test_referral_and_analytics_flow: OK")
    print("ALL GROWTH TESTS PASSED")
