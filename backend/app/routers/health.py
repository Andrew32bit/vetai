from fastapi import APIRouter, Header, HTTPException

from app.config import verify_admin_key

router = APIRouter()


@router.get("/health")
async def health_check():
    return {"status": "ok", "service": "vetai"}


@router.post("/admin/backup")
async def trigger_backup(admin_key: str = Header(...)):
    if not verify_admin_key(admin_key):
        raise HTTPException(status_code=403, detail="Forbidden")
    from app.services.db_backup import backup_db
    await backup_db()
    return {"ok": True, "message": "Backup completed"}


@router.get("/admin/telegram-status")
def telegram_status(admin_key: str = Header(...)):
    """Check bot configuration without logging the bot URL or returning updates."""
    import urllib.request
    import json
    from app.config import get_settings

    if not verify_admin_key(admin_key):
        raise HTTPException(403, "Forbidden")
    token = get_settings().TELEGRAM_BOT_TOKEN

    def call(method):
        with urllib.request.urlopen(f"https://api.telegram.org/bot{token}/{method}", timeout=8) as response:
            return json.load(response)["result"]

    try:
        bot = call("getMe")
        hook = call("getWebhookInfo")
    except Exception as err:
        raise HTTPException(503, f"Telegram unavailable ({type(err).__name__})") from None
    return {
        "username": bot.get("username"),
        "main_app": bot.get("has_main_web_app", False),
        "webhook": hook.get("url"),
        "pending": hook.get("pending_update_count"),
        "last_error_date": hook.get("last_error_date"),
    }


def _check_relay(key: str):
    """The worker can only lease and acknowledge anonymous signup counts."""
    import hmac
    from app.config import get_settings
    token = get_settings().TELEGRAM_BOT_TOKEN
    expected = hmac.digest(token.encode(), b"vetai/signup-relay/v1", "sha256").hex()
    if not token or not hmac.compare_digest(expected.encode(), key.encode()):
        raise HTTPException(403, "Forbidden")


@router.post("/signup-alerts/claim")
async def claim_signup(relay_key: str = Header("")):
    from app.services.signup_alerts import claim
    _check_relay(relay_key)
    return {"job": await claim(remote=True)}


@router.post("/signup-alerts/ack")
async def ack_signup(relay_key: str = Header(""), lease: str = Header("")):
    from app.services.signup_alerts import finish
    _check_relay(relay_key)
    if not await finish(lease, True):
        raise HTTPException(409, "Expired lease")
    return {"ok": True}


@router.get("/admin/signup-alerts")
async def signup_alert_status(admin_key: str = Header("")):
    if not verify_admin_key(admin_key):
        raise HTTPException(403, "Forbidden")
    from sqlalchemy import func, select
    from app.models.database import SignupAlert, async_session
    async with async_session() as session:
        total, sent, last = (await session.execute(select(
            func.count(SignupAlert.id), func.count(SignupAlert.sent_at), func.max(SignupAlert.sent_at)
        ))).one()
        return dict(pending=total - sent, sent=sent, last_sent_utc=last)
