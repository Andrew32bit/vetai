"""At-least-once delivery of registration notifications, without profile data."""
import asyncio
from datetime import datetime, timedelta
import json
import logging
import secrets
import urllib.request

from sqlalchemy import select, update, or_

from app.config import get_settings
from app.models.database import SignupAlert, async_session

logger = logging.getLogger(__name__)


async def claim(*, remote=False):
    now = datetime.utcnow()
    available = [
        SignupAlert.sent_at.is_(None),
        or_(SignupAlert.lease_until.is_(None), SignupAlert.lease_until <= now),
    ]
    if not remote:
        available.append(SignupAlert.next_try <= now)
    oldest = select(SignupAlert.id).where(*available).order_by(SignupAlert.id).limit(1)
    async with async_session() as session:
        # Atomic lease prevents the local sender and the backup worker racing.
        result = await session.execute(
            update(SignupAlert).where(SignupAlert.id == oldest.scalar_subquery())
            .values(lease=secrets.token_hex(24), lease_until=now + timedelta(minutes=3),
                    attempts=SignupAlert.attempts + 1)
            .returning(SignupAlert.lease, SignupAlert.total, SignupAlert.created_at)
            .execution_options(synchronize_session=False)
        )
        row = result.first()
        await session.commit()
        if row:
            return dict(lease=row.lease, total=row.total, created=row.created_at.isoformat() + "Z")


async def finish(lease: str, delivered: bool) -> bool:
    if not lease:
        return False
    now = datetime.utcnow()
    async with async_session() as session:
        result = await session.execute(
            update(SignupAlert).where(SignupAlert.lease == lease, SignupAlert.sent_at.is_(None))
            .values(lease=None, lease_until=None, sent_at=now if delivered else None,
                    next_try=now + timedelta(minutes=10))
        )
        await session.commit()
        return result.rowcount == 1


def send(item):
    settings = get_settings()
    created = datetime.fromisoformat(item['created'].replace('Z', '+00:00')) + timedelta(hours=3)
    text = f"🐾 VetAI · Новый пользователь №{item['total']}\n{created:%d.%m.%Y %H:%M} МСК"
    if item['total'] in (10, 25, 50, 100, 200, 500, 1000):
        text += "\n🎉 Достигнут новый рубеж!"
    req = urllib.request.Request(
        f"https://api.telegram.org/bot{settings.TELEGRAM_BOT_TOKEN}/sendMessage",
        data=json.dumps(dict(chat_id=settings.ADMIN_TELEGRAM_ID, text=text)).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=8) as response:
        return json.load(response).get("ok") is True


async def deliver():
    while True:
        try:
            item = await claim()
            if item:
                try:
                    delivered = await asyncio.to_thread(send, item)
                except Exception as exc:
                    logger.warning("Signup notification pending (%s)", type(exc).__name__)
                    delivered = False
                await finish(item['lease'], delivered)
                await asyncio.sleep(1 if delivered else 15)
                continue
        except Exception as exc:
            logger.error("Signup queue unavailable (%s)", type(exc).__name__)
        await asyncio.sleep(5)
