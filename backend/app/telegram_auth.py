"""Verify Telegram Mini App launches and bot updates before accessing user data."""
import hashlib
import hmac
import json
import time
from urllib.parse import parse_qsl

from fastapi import Depends, Header, HTTPException

from app.config import get_settings


def telegram_launch(x_telegram_init_data: str = Header("")) -> dict:
    token = get_settings().TELEGRAM_BOT_TOKEN
    if not token:
        raise HTTPException(503, "Авторизация Telegram не настроена")
    try:
        pairs = parse_qsl(x_telegram_init_data, keep_blank_values=True, strict_parsing=True, max_num_fields=50)
        fields = dict(pairs)
        if len(pairs) != len(fields):
            raise ValueError
        signature = fields.pop("hash")
        check = "\n".join(f"{key}={value}" for key, value in sorted(fields.items()))
        secret = hmac.digest(b"WebAppData", token.encode(), "sha256")
        expected = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected, signature):
            raise ValueError
        if not -60 <= time.time() - int(fields["auth_date"]) <= 86400:
            raise ValueError
        user = json.loads(fields["user"])
        if type(user["id"]) is not int or user["id"] <= 0:
            raise ValueError
    except (ValueError, KeyError, TypeError):
        raise HTTPException(401, "Откройте приложение заново в Telegram") from None
    return {"user": user, "start_param": fields.get("start_param")}


def telegram_id(launch: dict = Depends(telegram_launch), x_telegram_id: int | None = Header(None)) -> int:
    uid = launch["user"]["id"]
    if x_telegram_id is not None and x_telegram_id != uid:
        raise HTTPException(403, "Пользователь Telegram не совпадает")
    return uid


def webhook_secret() -> str:
    token = get_settings().TELEGRAM_BOT_TOKEN
    return hmac.digest(token.encode(), b"vetai/telegram-webhook", "sha256").hex() if token else ""
