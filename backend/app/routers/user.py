"""
User management: auth via Telegram initData, registration, pet profiles, subscriptions.
"""

from datetime import datetime, date
from app.telegram_auth import telegram_id, telegram_launch
from fastapi import BackgroundTasks, Depends, APIRouter, Header, HTTPException
from pydantic import BaseModel
from typing import Optional
from sqlalchemy import select, func, text
from sqlalchemy.orm import selectinload

from app.config import verify_admin_key
from app.models.database import async_session, User, Pet, UsageLog, Diagnosis, ChatSession, ErrorLog, ChatFeedback, AnalyticsEvent
from app.services.usage_limiter import get_usage_info
from app.services.alerting import send_new_user_alert, send_welcome_message, send_user_message

router = APIRouter()


# --- Schemas ---

class PetData(BaseModel):
    name: Optional[str] = None  # optional — onboarding can skip details
    species: str  # "cat" | "dog"
    breed: Optional[str] = None


class AuthRequest(BaseModel):
    telegram_id: int
    first_name: str
    last_name: Optional[str] = None
    username: Optional[str] = None
    language_code: Optional[str] = "ru"
    is_premium: Optional[bool] = False
    platform: Optional[str] = None
    ref: Optional[int] = None            # referrer telegram_id (from invite deep-link)
    start_param: Optional[str] = None    # raw Telegram start_param, e.g. "ref_12345"


class RegisterRequest(BaseModel):
    telegram_id: int
    pet: PetData
    city: Optional[str] = None


# --- Endpoints ---

@router.post("/auth", response_model=dict)
async def auth_user(data: AuthRequest, tasks: BackgroundTasks, launch: dict = Depends(telegram_launch)):
    """
    Authenticate user from Telegram Mini App.
    Creates new user or updates existing one.
    """
    signed = launch["user"]
    if data.telegram_id != signed["id"]:
        raise HTTPException(403, "Пользователь Telegram не совпадает")
    data = AuthRequest(
        **{key: signed.get(key) for key in ("first_name", "last_name", "username", "language_code", "is_premium")},
        telegram_id=signed["id"], platform=data.platform, start_param=launch["start_param"],
    )
    async with async_session() as session:
        result = await session.execute(
            select(User)
            .options(selectinload(User.pets))
            .where(User.telegram_id == data.telegram_id)
        )
        user = result.scalar_one_or_none()

        if user is not None:
            # Existing user — update fields
            user.last_login = datetime.utcnow()
            user.login_count = (user.login_count or 0) + 1
            if data.username is not None:
                user.username = data.username
            if data.platform is not None:
                user.platform = data.platform
            if data.language_code:
                user.language_code = data.language_code
            await session.commit()
            await session.refresh(user)

            usage = await get_usage_info(data.telegram_id)

            pets_list = [
                {"id": p.id, "name": p.name, "species": p.species, "breed": p.breed}
                for p in user.pets
            ]

            return {
                "is_new": False,
                "user": {
                    "id": user.id,
                    "telegram_id": user.telegram_id,
                    "first_name": user.first_name,
                    "subscription_tier": user.subscription_tier,
                    "city": user.city,
                    "pets": pets_list,
                },
                "usage_today": usage["usage_today"],
                "usage_limit": usage["usage_limit"],
            }
        else:
            # New user — derive acquisition source from the launch deep-link.
            #   ref_<id>  → "referral"   (viral invite)
            #   src_<tag> → that channel (e.g. src_pikabu, src_tgchat) — use tagged links
            #   (nothing) → "organic"
            _sp = (data.start_param or "").strip().lower()
            if data.ref or _sp.startswith("ref"):
                source = "referral"
            elif _sp.startswith("src_"):
                source = _sp[:40]
            elif _sp:
                source = ("src_" + _sp)[:40]
            else:
                # No app-level tag — fall back to a source captured via bot /start
                source = "organic"
                try:
                    from app.models.database import PendingAttribution
                    pend = (await session.execute(
                        select(PendingAttribution).where(PendingAttribution.telegram_id == data.telegram_id)
                    )).scalar_one_or_none()
                    if pend and pend.source:
                        data.start_param = pend.source
                        source = "referral" if pend.source.startswith("ref") else pend.source
                except Exception:
                    pass

            new_user = User(
                telegram_id=data.telegram_id,
                first_name=data.first_name,
                last_name=data.last_name,
                username=data.username,
                language_code=data.language_code or "ru",
                is_premium=data.is_premium or False,
                platform=data.platform,
                login_count=1,
                last_login=datetime.utcnow(),
                subscription_tier="beta",
                source=source,
            )
            session.add(new_user)
            await session.commit()
            await session.refresh(new_user)

            # Count total users for alert
            total = (await session.execute(select(func.count(User.id)))).scalar() or 0

            # Slow Telegram calls must not hold up the signup response.
            tasks.add_task(
                send_new_user_alert,
                first_name=data.first_name or "—",
                username=data.username,
                city=None,
                language=data.language_code,
                total_users=total,
            )

            # Referral: credit the inviter (viral loop). Best-effort, never blocks signup.
            referred = False
            try:
                from app.services.growth import parse_referrer, apply_referral
                referrer_tid = parse_referrer(data.ref, data.start_param)
                if referrer_tid:
                    referred = await apply_referral(data.telegram_id, referrer_tid)
            except Exception:
                pass

            return {
                "is_new": True,
                "user_id": new_user.id,
                "referred": referred,
            }


@router.post("/register", response_model=dict)
async def register_user(data: RegisterRequest, tasks: BackgroundTasks, uid: int = Depends(telegram_id)):
    """
    Complete onboarding: add pet + city for existing user.
    Called after /auth returns is_new=true.
    """
    if uid != data.telegram_id:
        raise HTTPException(403, "Пользователь Telegram не совпадает")
    async with async_session() as session:
        result = await session.execute(
            select(User).where(User.telegram_id == data.telegram_id)
        )
        user = result.scalar_one_or_none()

        if user is None:
            raise HTTPException(status_code=404, detail="User not found. Call /auth first.")

        # A retry after a lost response must not add another pet.
        existing = await session.scalar(select(Pet.id).where(Pet.user_id == user.id).limit(1))
        if existing is not None:
            return {"ok": True, "user_id": user.id}

        # Update city
        if data.city:
            user.city = data.city

        # Create pet
        pet = Pet(
            user_id=user.id,
            name=data.pet.name,
            species=data.pet.species,
            breed=data.pet.breed,
        )
        session.add(pet)
        await session.commit()

        lang = user.language_code or "ru"
        message = "Welcome to VetAI!" if not lang.startswith("ru") else "Добро пожаловать в VetAI!"

        tasks.add_task(send_welcome_message, data.telegram_id, lang)

        return {
            "ok": True,
            "user_id": user.id,
            "message": message,
        }


@router.get("/me", response_model=dict)
async def get_current_user(x_telegram_id: int = Depends(telegram_id)):
    """Get current user profile with pets and usage info."""
    async with async_session() as session:
        result = await session.execute(
            select(User)
            .options(selectinload(User.pets))
            .where(User.telegram_id == x_telegram_id)
        )
        user = result.scalar_one_or_none()

        if user is None:
            raise HTTPException(status_code=404, detail="User not found")

        usage = await get_usage_info(x_telegram_id)

        pets_list = [
            {"id": p.id, "name": p.name, "species": p.species, "breed": p.breed}
            for p in user.pets
        ]

        return {
            "id": user.id,
            "telegram_id": user.telegram_id,
            "first_name": user.first_name,
            "subscription_tier": user.subscription_tier,
            "city": user.city,
            "pets": pets_list,
            "usage_today": usage["usage_today"],
            "usage_limit": usage["usage_limit"],
            "streak": user.streak_count or 0,
            "referral_count": user.referral_count or 0,
        }


@router.get("/referral-info", response_model=dict)
async def referral_info(x_telegram_id: int = Depends(telegram_id)):
    """Invite stats for the referral UI: count of invites and current daily limit."""
    from app.services.growth import get_referral_stats
    stats = await get_referral_stats(x_telegram_id)
    return {
        "telegram_id": x_telegram_id,
        **stats,
    }


@router.post("/subscribe")
async def subscribe(tier: str, x_telegram_id: int = Depends(telegram_id)):
    """
    Upgrade subscription.
    tier: "monthly" (99 RUB) | "annual" (1000 RUB)
    Payment via Telegram Stars or YooKassa.
    """
    # TODO: integrate Telegram Payments / YooKassa
    raise HTTPException(501, "Подписки пока недоступны")


# --- Admin Endpoints ---

@router.post("/admin/set-limit")
async def set_user_limit(telegram_id: int, daily_limit: int, admin_key: str = Header(...)):
    """Set a custom daily limit override for a user."""
    if not verify_admin_key(admin_key):
        raise HTTPException(status_code=403, detail="Forbidden")

    async with async_session() as session:
        result = await session.execute(
            select(User).where(User.telegram_id == telegram_id)
        )
        user = result.scalar_one_or_none()
        if user is None:
            raise HTTPException(status_code=404, detail="User not found")

        user.daily_limit_override = daily_limit
        await session.commit()

    return {"ok": True, "telegram_id": telegram_id, "daily_limit": daily_limit}


@router.get("/admin/users")
async def list_users(admin_key: str = Header(...)):
    """List all users with stats (admin only)."""
    if not verify_admin_key(admin_key):
        raise HTTPException(status_code=403, detail="Forbidden")

    today = date.today().isoformat()

    async with async_session() as session:
        # Aggregate separately so a user with several pets does not multiply usage.
        pets = (
            select(Pet.user_id, func.count(Pet.id).label("total"))
            .group_by(Pet.user_id).subquery()
        )
        usage = (
            select(UsageLog.user_id, func.count(UsageLog.id).label("total"))
            .where(func.date(UsageLog.used_at) == today)
            .group_by(UsageLog.user_id).subquery()
        )
        rows = await session.execute(
            select(User, pets.c.total, usage.c.total)
            .outerjoin(pets, pets.c.user_id == User.id)
            .outerjoin(usage, usage.c.user_id == User.id)
            .order_by(User.id)
        )

        users_list = []
        for u, pet_count, usage_today in rows:
            users_list.append({
                "id": u.id,
                "telegram_id": u.telegram_id,
                "first_name": u.first_name,
                "username": u.username,
                "city": u.city,
                "language_code": u.language_code,
                "login_count": u.login_count,
                "last_login": u.last_login.isoformat() if u.last_login else None,
                "daily_limit_override": u.daily_limit_override,
                "pets_count": pet_count or 0,
                "usage_today": usage_today or 0,
                "source": u.source,
            })

    return {"users": users_list, "total": len(users_list)}


# --- Feedback ---

class FeedbackRequest(BaseModel):
    message: str


@router.post("/feedback")
async def submit_feedback(
    data: FeedbackRequest,
    x_telegram_id: int = Depends(telegram_id),
):
    """Save user feedback."""
    async with async_session() as session:
        result = await session.execute(
            select(User.id).where(User.telegram_id == x_telegram_id)
        )
        user_id = result.scalar_one_or_none()
        if user_id is None:
            raise HTTPException(404, "User not found")

        from app.models.database import Feedback
        fb = Feedback(user_id=user_id, message=data.message)
        session.add(fb)
        await session.commit()

    return {"ok": True}


@router.get("/admin/feedback")
async def list_feedback(admin_key: str = Header(...)):
    """List all feedback."""
    if not verify_admin_key(admin_key):
        raise HTTPException(403, "Forbidden")

    from app.models.database import Feedback
    async with async_session() as session:
        result = await session.execute(
            select(Feedback, User.first_name, User.username)
            .join(User, Feedback.user_id == User.id)
            .order_by(Feedback.created_at.desc())
        )
        rows = result.all()

    return {
        "feedback": [
            {
                "id": fb.id,
                "user": f"{name} (@{uname})" if uname else name,
                "message": fb.message,
                "created_at": fb.created_at.isoformat(),
            }
            for fb, name, uname in rows
        ],
        "total": len(rows),
    }


@router.get("/admin/stats")
async def get_stats(admin_key: str = Header(...)):
    """Сводная аналитика: пользователи, запросы, провайдеры, фичи."""
    if not verify_admin_key(admin_key):
        raise HTTPException(403, "Forbidden")

    today = date.today().isoformat()

    async with async_session() as session:
        # Всего пользователей
        # Keep the original total for dashboards and show the legacy demo separately.
        total_users, non_demo = (await session.execute(
            select(func.count(User.id), func.count(User.id).filter(User.telegram_id != 12345))
        )).one()

        # Новые пользователи сегодня
        new_today = (await session.execute(
            select(func.count(User.id)).where(func.date(User.created_at) == today)
        )).scalar() or 0

        # Активные сегодня (сделали хотя бы 1 запрос)
        active_today = (await session.execute(
            select(func.count(func.distinct(UsageLog.user_id)))
            .where(func.date(UsageLog.used_at) == today)
        )).scalar() or 0

        # Запросы сегодня
        requests_today = (await session.execute(
            select(func.count(UsageLog.id)).where(func.date(UsageLog.used_at) == today)
        )).scalar() or 0

        # Запросы всего
        requests_total = (await session.execute(
            select(func.count(UsageLog.id))
        )).scalar() or 0

        # По фичам сегодня
        features_today_rows = (await session.execute(
            select(UsageLog.feature, func.count(UsageLog.id))
            .where(func.date(UsageLog.used_at) == today)
            .group_by(UsageLog.feature)
        )).all()
        features_today = {f: c for f, c in features_today_rows}

        # По провайдерам сегодня
        providers_today_rows = (await session.execute(
            select(UsageLog.provider, func.count(UsageLog.id))
            .where(func.date(UsageLog.used_at) == today)
            .group_by(UsageLog.provider)
        )).all()
        providers_today = {(p or "unknown"): c for p, c in providers_today_rows}

        # По провайдерам всего
        providers_total_rows = (await session.execute(
            select(UsageLog.provider, func.count(UsageLog.id))
            .group_by(UsageLog.provider)
        )).all()
        providers_total = {(p or "unknown"): c for p, c in providers_total_rows}

        # Запросы за последние 7 дней (по дням)
        from datetime import timedelta
        week_ago = (date.today() - timedelta(days=6)).isoformat()
        daily_rows = (await session.execute(
            select(func.date(UsageLog.used_at), func.count(UsageLog.id))
            .where(func.date(UsageLog.used_at) >= week_ago)
            .group_by(func.date(UsageLog.used_at))
            .order_by(func.date(UsageLog.used_at))
        )).all()
        daily = {str(d): c for d, c in daily_rows}

        # Диагнозы всего
        diagnoses_total = (await session.execute(
            select(func.count(Diagnosis.id))
        )).scalar() or 0

    return {
        "users": {
            "total": total_users,
            "excluding_demo": non_demo,
            "new_today": new_today,
            "active_today": active_today,
        },
        "requests": {
            "today": requests_today,
            "total": requests_total,
            "by_feature_today": features_today,
            "by_provider_today": providers_today,
            "by_provider_total": providers_total,
            "daily_7d": daily,
        },
        "diagnoses_total": diagnoses_total,
    }


@router.get("/admin/chats")
async def get_admin_chats(admin_key: str = Header(...), telegram_id: int = None):
    """Просмотр чат-сессий (опционально по telegram_id)."""
    if not verify_admin_key(admin_key):
        raise HTTPException(403, "Forbidden")

    import json

    async with async_session() as session:
        query = select(ChatSession, User.telegram_id, User.first_name).join(
            User, ChatSession.user_id == User.id
        ).order_by(ChatSession.created_at.desc())

        if telegram_id:
            query = query.where(User.telegram_id == telegram_id)

        rows = (await session.execute(query)).all()

        result = []
        for chat, tg_id, first_name in rows:
            try:
                messages = json.loads(chat.messages_json) if chat.messages_json else []
            except Exception:
                messages = []
            result.append({
                "session_id": chat.id,
                "telegram_id": tg_id,
                "first_name": first_name,
                "urgency": chat.urgency,
                "assessment": chat.preliminary_assessment,
                "created_at": chat.created_at.isoformat() if chat.created_at else None,
                "messages": messages,
            })

    return {"chats": result, "total": len(result)}


@router.get("/admin/errors")
async def get_admin_errors(admin_key: str = Header(...), limit: int = 50):
    """Просмотр последних ошибок из БД."""
    if not verify_admin_key(admin_key):
        raise HTTPException(403, "Forbidden")

    async with async_session() as session:
        rows = (await session.execute(
            select(ErrorLog)
            .order_by(ErrorLog.created_at.desc())
            .limit(limit)
        )).scalars().all()

        return {
            "errors": [
                {
                    "id": e.id,
                    "error_type": e.error_type,
                    "feature": e.feature,
                    "message": e.message,
                    "telegram_id": e.telegram_id,
                    "created_at": e.created_at.isoformat() if e.created_at else None,
                }
                for e in rows
            ],
            "total": len(rows),
        }


@router.delete("/admin/user/{telegram_id}")
async def delete_user(telegram_id: int, admin_key: str = Header(...)):
    """Удалить пользователя и все его данные."""
    if not verify_admin_key(admin_key):
        raise HTTPException(403, "Forbidden")

    async with async_session() as session:
        user = (await session.execute(
            select(User).where(User.telegram_id == telegram_id)
        )).scalar_one_or_none()

        if not user:
            raise HTTPException(404, "User not found")

        # Delete related data
        from sqlalchemy import delete
        await session.execute(delete(Diagnosis).where(Diagnosis.user_id == user.id))
        await session.execute(delete(ChatSession).where(ChatSession.user_id == user.id))
        await session.execute(delete(UsageLog).where(UsageLog.user_id == user.id))
        await session.execute(delete(Pet).where(Pet.user_id == user.id))
        await session.delete(user)
        await session.commit()

    return {"ok": True, "deleted": telegram_id}


@router.get("/admin/chat-feedback")
async def get_admin_feedback(admin_key: str = Header(...), limit: int = 50):
    """Просмотр лайков/дизлайков чата."""
    if not verify_admin_key(admin_key):
        raise HTTPException(403, "Forbidden")

    async with async_session() as session:
        # Debug: check if table exists and has rows
        try:
            count_check = (await session.execute(text("SELECT COUNT(*) FROM chat_feedback"))).scalar()
        except Exception as e:
            return {"error": f"table check failed: {e}", "total": 0}

        rows = (await session.execute(
            text("""
                SELECT cf.id, cf.reaction, cf.message_text, cf.created_at, u.first_name, u.telegram_id
                FROM chat_feedback cf
                JOIN users u ON cf.user_id = u.id
                ORDER BY cf.created_at DESC
                LIMIT :lim
            """),
            {"lim": limit},
        )).all()

        likes = sum(1 for r in rows if r[1] == "like")
        dislikes = sum(1 for r in rows if r[1] == "dislike")

        return {
            "feedback": [
                {
                    "id": r[0],
                    "reaction": r[1],
                    "message_text": (r[2] or "")[:200],
                    "created_at": str(r[3]) if r[3] else None,
                    "first_name": r[4],
                    "telegram_id": r[5],
                }
                for r in rows
            ],
            "total": len(rows),
            "raw_count": count_check,
            "likes": likes,
            "dislikes": dislikes,
        }


class BroadcastRequest(BaseModel):
    text: str
    target: str | int  # "all" | "active" | telegram_id (int)
    campaign: str | None = None       # tag for dedup + analytics (e.g. "update_v14")
    skip_already_sent: bool = False   # skip users already sent this campaign (no duplicates)


async def _run_broadcast(recipients: list, text: str, campaign: str | None):
    """Send a broadcast off the request path (background task).

    Sends are blocking (urllib), so each runs in a thread to avoid stalling the
    single Uvicorn worker. Every attempt is logged as a `notification_sent`
    AnalyticsEvent (with campaign) so re-runs can dedup and funnels can measure.
    """
    import asyncio
    import json as _json
    import time as _time
    import app.services.alerting as alerting_mod

    sent = failed = blocked = 0
    for telegram_id, lang in recipients:
        # Up to 3 attempts with backoff — free-tier outbound can time out and
        # Telegram may flood-limit bursts; retrying rescues most transient fails.
        result = False
        for attempt in range(3):
            try:
                result = await asyncio.to_thread(
                    alerting_mod.send_user_message, telegram_id, text, lang or "ru"
                )
            except Exception:
                result = False
            if result is True or result is None:
                break  # delivered, or user blocked the bot (don't retry)
            await asyncio.sleep(2 * (attempt + 1))  # 2s, 4s backoff

        ok = result is True
        sent += 1 if ok else 0
        blocked += 1 if result is None else 0
        failed += 0 if (ok or result is None) else 1
        try:
            async with async_session() as s:
                s.add(AnalyticsEvent(
                    telegram_id=telegram_id,
                    event="notification_sent",
                    props=_json.dumps(
                        {"campaign": campaign, "ok": ok, "blocked": result is None},
                        ensure_ascii=False,
                    ),
                ))
                await s.commit()
        except Exception:
            pass
        await asyncio.sleep(1.0)  # ~1 msg/s — Telegram-safe pacing

    alerting_mod._last_broadcast = _time.time()
    logging.getLogger(__name__).info(
        "Broadcast '%s' done: sent=%s failed=%s of %s", campaign, sent, failed, len(recipients)
    )


@router.post("/admin/send-message")
async def admin_send_message(req: BroadcastRequest, admin_key: str = Header(...)):
    """Send a message to users via Telegram bot. Target: 'all', 'active', or a telegram_id.

    Mass broadcasts run in the background and return immediately (no gateway
    timeout). Pass campaign + skip_already_sent to avoid duplicate sends.
    """
    if not verify_admin_key(admin_key):
        raise HTTPException(403, "Forbidden")

    import asyncio

    is_single = isinstance(req.target, int) or (isinstance(req.target, str) and req.target.isdigit())

    async with async_session() as session:
        if is_single:
            tid = int(req.target)
            rows = (await session.execute(
                select(User.telegram_id, User.language_code).where(User.telegram_id == tid)
            )).all()
        elif req.target == "active":
            active_ids = (await session.execute(
                select(UsageLog.user_id).distinct()
            )).scalars().all()
            rows = (await session.execute(
                select(User.telegram_id, User.language_code)
                .where(User.id.in_(active_ids))
                .where(User.telegram_id != 12345)
            )).all()
        elif req.target == "all":
            rows = (await session.execute(
                select(User.telegram_id, User.language_code)
                .where(User.telegram_id != 12345)
            )).all()

        else:
            raise HTTPException(422, "Неизвестный получатель")

        # Dedup: drop users already sent this campaign.
        skipped = 0
        if req.skip_already_sent and req.campaign:
            already = set((await session.execute(
                select(AnalyticsEvent.telegram_id).where(
                    AnalyticsEvent.event == "notification_sent",
                    AnalyticsEvent.props.like(f'%"campaign": "{req.campaign}"%'),
                    AnalyticsEvent.props.like('%"ok": true%'),  # only skip DELIVERED
                )
            )).scalars().all())
            before = len(rows)
            rows = [r for r in rows if r[0] not in already]
            skipped = before - len(rows)

    # Single target: send inline for immediate feedback (fast, one message).
    if is_single:
        result = send_user_message(rows[0][0], req.text, rows[0][1] or "ru") if rows else False
        return {"ok": True, "sent": 1 if result is True else 0,
                "failed": 0 if result is True else 1, "total_targeted": len(rows)}

    # Mass: run in background, return immediately.
    asyncio.create_task(_run_broadcast(list(rows), req.text, req.campaign))
    return {
        "ok": True,
        "queued": len(rows),
        "skipped_already_sent": skipped,
        "campaign": req.campaign,
    }
