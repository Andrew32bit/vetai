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
