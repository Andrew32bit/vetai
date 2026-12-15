"""Entry counts. Public pages never send a user ID, full URL or form contents."""
import hmac
from datetime import datetime, timedelta

from sqlalchemy.dialects.sqlite import insert

from app.config import get_settings
from app.models.database import BotStart, async_session


def start_key(uid):
    return hmac.digest(get_settings().TELEGRAM_BOT_TOKEN.encode(),
                       f"vetai/entry/v1/{uid}".encode(), "sha256").hex()


async def record_start(update_id, uid, timestamp):
    if uid in (12345, get_settings().ADMIN_TELEGRAM_ID) or not uid or update_id is None:
        return
    when = datetime.utcfromtimestamp(timestamp) if timestamp else datetime.utcnow()
    async with async_session() as session:
        await session.execute(insert(BotStart).values(
            update_id=update_id, visitor=start_key(uid), started_at=when,
        ).on_conflict_do_nothing(index_elements=["update_id"]))
        # The report covers the last 14 full Moscow days and today.
        await session.execute(BotStart.__table__.delete().where(
            BotStart.started_at < datetime.utcnow() - timedelta(days=16)))
        await session.commit()
