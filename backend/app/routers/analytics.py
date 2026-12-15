"""
Product analytics: event ingestion + admin funnel/retention dashboard.

Events are the foundation for DAU optimization — you cannot improve activation,
retention or virality without measuring the funnel. Frontend posts events to
POST /events; admins read the funnel via GET /funnel (admin-key header).
"""

import json
import logging
from datetime import date, datetime, timedelta

from app.telegram_auth import telegram_id
from fastapi import Depends, APIRouter, Header, HTTPException
from pydantic import BaseModel
from sqlalchemy import select, func

from app.config import verify_admin_key, get_settings
from app.services.entries import start_key
from app.models.database import BotStart, EntryCount, Pet, async_session, AnalyticsEvent, User, UsageLog, Referral

router = APIRouter()
logger = logging.getLogger(__name__)

# Allowed event names — keeps the table clean and prevents unbounded cardinality.
ALLOWED_EVENTS = {
    "app_open",
    "onboarding_start",
    "onboarding_complete",
    "ai_start",
    "ai_success",
    "ai_failure",
    "share_click",
    "share_result_click",
    "invite_click",
    "invite_copy",
    "referral_landed",
    "paywall_view",
    "purchase",
    "notification_open",
    "streak_view",
    "activation_cta_click",
    "onboarding_skip",
}


class EventIn(BaseModel):
    event: str
    telegram_id: int | None = None
    session_id: str | None = None
    props: dict | None = None


@router.post("/events")
async def track_event(ev: EventIn, uid: int = Depends(telegram_id)):
    """Ingest a single product-analytics event. Fire-and-forget from the client."""
    if ev.event not in ALLOWED_EVENTS:
        # Unknown event — accept but do not store, to avoid cardinality blowups.
        return {"ok": True, "stored": False}

    props_str = None
    if ev.props:
        try:
            props_str = json.dumps(ev.props, ensure_ascii=False)[:1000]
        except Exception:
            props_str = None

    try:
        async with async_session() as session:
            session.add(AnalyticsEvent(
                telegram_id=uid,
                event=ev.event,
                props=props_str,
                session_id=(ev.session_id or "")[:40] or None,
            ))
            await session.commit()
    except Exception as e:
        logger.error(f"Failed to store event {ev.event}: {e}")
        return {"ok": False}

    return {"ok": True, "stored": True}


ENTRY_EVENTS = {"site_view", "bot_click", "launch", "login_error"}


@router.post("/entry/{event}", status_code=204)
async def record_entry(event: str, origin: str = Header("")):
    """Anonymous, unverified counters only. Never used for attribution, rewards or accounts."""
    from sqlalchemy.dialects.sqlite import insert
    if origin != "https://andrew32bit.github.io" or event not in ENTRY_EVENTS:
        raise HTTPException(403, "Unknown entry")
    day = (datetime.utcnow() + timedelta(hours=3)).date().isoformat()
    query = insert(EntryCount).values(day=day, event=event, total=1)
    async with async_session() as session:
        await session.execute(query.on_conflict_do_update(
            index_elements=["day", "event"], set_={"total": EntryCount.total + 1}))
        await session.commit()


@router.get("/public-stats")
async def public_stats():
    """Aggregate, non-sensitive counts for social-proof/trust UI (no PII)."""
    async with async_session() as session:
        from app.models.database import Diagnosis
        checks = (await session.execute(select(func.count(Diagnosis.id)))).scalar() or 0
        users = (await session.execute(select(func.count(User.id)))).scalar() or 0
    # Round users down to a friendlier band; expose exact checks (grows engagement).
    return {"checks": checks, "users": users}


@router.get("/funnel")
async def funnel(admin_key: str = Header(...), days: int = 7):
    """Activation funnel, DAU/WAU, retention and referral stats for admins."""
    if not verify_admin_key(admin_key):
        raise HTTPException(status_code=403, detail="Forbidden")

    if not 1 <= days <= 3650:
        raise HTTPException(422, "Неверный период")
    today = date.today()
    today_iso = today.isoformat()
    week_ago = (today - timedelta(days=6)).isoformat()

    async with async_session() as session:
        # --- DAU / WAU (from real usage, the strongest activity signal) ---
        dau = (await session.execute(
            select(func.count(func.distinct(UsageLog.user_id)))
            .where(func.date(UsageLog.used_at) == today_iso)
        )).scalar() or 0
        wau = (await session.execute(
            select(func.count(func.distinct(UsageLog.user_id)))
            .where(func.date(UsageLog.used_at) >= week_ago)
        )).scalar() or 0

        users_total = (await session.execute(select(func.count(User.id)))).scalar() or 0
        new_today = (await session.execute(
            select(func.count(User.id)).where(func.date(User.created_at) == today_iso)
        )).scalar() or 0

        # --- Activation: of users created in the window, how many ever made a request ---
        window_start = (today - timedelta(days=days - 1)).isoformat()
        cohort = (await session.execute(
            select(func.count(User.id)).where(func.date(User.created_at) >= window_start)
        )).scalar() or 0
        activated = (await session.execute(
            select(func.count(func.distinct(User.id)))
            .select_from(User).join(UsageLog, UsageLog.user_id == User.id)
            .where(func.date(User.created_at) >= window_start)
        )).scalar() or 0
        activation_rate = round(activated / cohort, 3) if cohort else 0.0

        # --- Returning users today (active today AND registered before today) ---
        returning = (await session.execute(
            select(func.count(func.distinct(UsageLog.user_id)))
            .select_from(UsageLog).join(User, UsageLog.user_id == User.id)
            .where(
                func.date(UsageLog.used_at) == today_iso,
                func.date(User.created_at) < today_iso,
            )
        )).scalar() or 0

        # --- Event funnel over the window (from analytics_event) ---
        ev_rows = (await session.execute(
            select(AnalyticsEvent.event, func.count(AnalyticsEvent.id))
            .where(func.date(AnalyticsEvent.created_at) >= window_start)
            .group_by(AnalyticsEvent.event)
        )).all()
        events = {name: cnt for name, cnt in ev_rows}

        # --- Referrals ---
        referrals_total = (await session.execute(select(func.count(Referral.id)))).scalar() or 0
        top_ref_rows = (await session.execute(
            select(Referral.referrer_telegram_id, func.count(Referral.id).label("c"))
            .group_by(Referral.referrer_telegram_id)
            .order_by(func.count(Referral.id).desc())
            .limit(5)
        )).all()
        top_referrers = [{"telegram_id": tid, "invites": c} for tid, c in top_ref_rows]

        # Acquisition breakdown of NEW users in the window (organic vs referral vs channel)
        acq_rows = (await session.execute(
            select(User.source, func.count(User.id))
            .where(func.date(User.created_at) >= window_start)
            .group_by(User.source)
        )).all()
        acquisition = {}
        for src, cnt in acq_rows:
            acquisition[src or "organic"] = acquisition.get(src or "organic", 0) + cnt

        # Broadcast delivery breakdown (from notification_sent events)
        delivered = (await session.execute(
            select(func.count(AnalyticsEvent.id)).where(
                AnalyticsEvent.event == "notification_sent",
                AnalyticsEvent.props.like('%"ok": true%'),
            )
        )).scalar() or 0
        notif_failed = (await session.execute(
            select(func.count(AnalyticsEvent.id)).where(
                AnalyticsEvent.event == "notification_sent",
                AnalyticsEvent.props.like('%"ok": false%'),
            )
        )).scalar() or 0

    return {
        "window_days": days,
        "users_total": users_total,
        "new_users_today": new_today,
        "dau": dau,
        "wau": wau,
        "dau_wau_ratio": round(dau / wau, 3) if wau else 0.0,  # stickiness
        "returning_today": returning,
        "activation": {
            "cohort": cohort,
            "activated": activated,
            "rate": activation_rate,
        },
        "events": events,
        "referrals": {
            "total": referrals_total,
            "top_referrers": top_referrers,
        },
        "acquisition": acquisition,
        "broadcast": {
            "delivered": delivered,
            "failed": notif_failed,
        },
    }


@router.get("/daily")
async def daily_report(admin_key: str = Header("")):
    """Full Moscow calendar days, plus the current partial day. Counts only."""
    from collections import Counter
    from app.models.database import BotStatusChange

    if not verify_admin_key(admin_key):
        raise HTTPException(403, "Forbidden")

    offset = timedelta(hours=3)
    now = datetime.utcnow()
    today = (now + offset).date()
    midnight = datetime.combine(today, datetime.min.time()) - offset
    day = timedelta(days=1)
    async with async_session() as session:
        # Compare short-lived /start pseudonyms with current accounts without returning IDs.
        owner = get_settings().ADMIN_TELEGRAM_ID
        registered = {start_key(uid) for uid in await session.scalars(select(User.telegram_id))}
        async def period(start, end):
            def within(column):
                return (column >= start) & (column < end)

            first_day = (start + offset).date().isoformat()
            last_day = (end - timedelta(microseconds=1) + offset).date().isoformat()
            entry = {key: 0 for key in sorted(ENTRY_EVENTS)}
            for event, total in await session.execute(
                select(EntryCount.event, func.sum(EntryCount.total)).where(
                    EntryCount.day.between(first_day, last_day)).group_by(EntryCount.event)
            ):
                entry[event] = total
            starters = set(await session.scalars(select(BotStart.visitor).where(within(BotStart.started_at))))
            entry["bot_starters"] = len(starters)
            entry["starters_without_account_now"] = len(starters - registered)
            external = select(AnalyticsEvent.telegram_id).where(
                AnalyticsEvent.event == "app_open", within(AnalyticsEvent.created_at),
                AnalyticsEvent.telegram_id.not_in([owner, 12345])).distinct().subquery()
            entry["external_openers"] = await session.scalar(select(func.count()).select_from(external))
            entry["openers_without_pet_now"] = await session.scalar(
                select(func.count()).select_from(external).join(User, User.telegram_id == external.c.telegram_id)
                .where(~User.pets.any()))
            entry["pet_profiles_started"] = await session.scalar(
                select(func.count(func.distinct(Pet.user_id))).join(User, User.id == Pet.user_id)
                .where(within(Pet.created_at), User.telegram_id.not_in([owner,12345])))
            sources = Counter()
            for source, count in await session.execute(
                select(User.source, func.count()).where(
                    User.telegram_id != 12345, within(User.created_at)
                ).group_by(User.source)
            ):
                sources[source or "organic"] += count
            active, requests = (await session.execute(
                select(func.count(func.distinct(UsageLog.user_id)), func.count(UsageLog.id))
                .select_from(UsageLog).join(User, UsageLog.user_id == User.id)
                .where(User.telegram_id != 12345, within(UsageLog.used_at))
            )).one()
            opens, visitors, failures = (await session.execute(
                select(
                    func.count().filter(AnalyticsEvent.event == "app_open"),
                    func.count(func.distinct(AnalyticsEvent.telegram_id)).filter(AnalyticsEvent.event == "app_open"),
                    func.count().filter(AnalyticsEvent.event == "ai_failure"),
                ).where(AnalyticsEvent.telegram_id != 12345, within(AnalyticsEvent.created_at))
            )).one()
            blocks, unblocks = (await session.execute(
                select(func.count().filter(BotStatusChange.blocked.is_(True)),
                       func.count().filter(BotStatusChange.blocked.is_(False)))
                .where(within(BotStatusChange.changed_at))
            )).one()
            return dict(start_msk=(start + offset).date(), registrations=sum(sources.values()),
                        entry=entry, sources=sources, opens=opens, unique_openers=visitors, active=active,
                        requests=requests, ai_failures=failures, blocks=blocks, unblocks=unblocks)

        total = await session.scalar(select(func.count(User.id)).where(User.telegram_id != 12345))
        no_pet = await session.scalar(select(func.count(User.id)).where(
            User.telegram_id.not_in([owner, 12345]), ~User.pets.any()))
        last_external = await session.scalar(select(func.max(User.last_login)).where(
            User.telegram_id.not_in([owner, 12345])))
        return {
            "external_accounts_without_pet": no_pet,
            "last_external_login_msk": (last_external + offset).isoformat(timespec="seconds") if last_external else None,
            "as_of_msk": (now + offset).isoformat(timespec="seconds"),
            "accounts": total,
            "today_so_far": await period(midnight, now),
            "yesterday": await period(midnight - day, midnight),
            "day_before": await period(midnight - 2*day, midnight - day),
            "last_7_complete_days": await period(midnight - 7*day, midnight),
            "previous_7_days": await period(midnight - 14*day, midnight - 7*day),
        }
