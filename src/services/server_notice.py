"""Tells a customer three days ahead that their plan opens fewer countries (COM-228).

Billing knows who is concerned: people who paid before February 1, 2027 and whose subscription goes
on after they lose the old servers. One message per person and end date, between 12:00 and 21:00
Moscow time.
"""

import asyncio
from datetime import datetime

from aiogram.exceptions import TelegramAPIError, TelegramNetworkError, TelegramRetryAfter
from loguru import logger
from redis.asyncio import Redis

from src.bot.keyboards import get_server_notice_keyboard
from src.bot.plan_screen import split_name
from src.core.config.base import BaseConfig
from src.core.enums import Locale, SubscriptionStatus
from src.core.storage.keys import ServerNoticeLockKey
from src.core.utils.message_payload import MessagePayload
from src.core.utils.time import MSK
from src.infrastructure.billing import BillingClient
from src.infrastructure.billing.models import BillingServerGraceEnding
from src.models.dto import BaseUserDto
from src.services.notification import NotificationService
from src.services.price_notice import format_date
from src.services.telegram_connect_retry import is_connect_failure

KIND = "SERVER_NOTICE"
DAYS_AHEAD = 3
HOURS = range(12, 21)
LOCK_SECONDS = 10 * 60
SEND_PAUSE_SECONDS = 0.05
COUNTRIES = {"Старт": 3, "Про": 5}


class ServerNoticesConfig(BaseConfig, env_prefix="APP_SERVER_NOTICES_"):
    enabled: bool = False


class ServerNotices:
    def __init__(
        self, redis: Redis, billing: BillingClient, notifications: NotificationService
    ) -> None:
        self.redis = redis
        self.billing = billing
        self.notifications = notifications

    async def tick(self, now: datetime) -> None:
        if now.astimezone(MSK).hour not in HOURS:
            return
        lock = ServerNoticeLockKey().pack()
        if not await self.redis.set(lock, "1", nx=True, ex=LOCK_SECONDS):
            return
        try:
            ending = await self.billing.list_ending_server_grace(DAYS_AHEAD)
            if not ending:
                return
            plans = {p.ID: split_name(p.Name)[1] for p in await self.billing.list_plans()}
            for one in ending:
                if plans.get(one.plan_id) in COUNTRIES:
                    await self.redis.set(lock, "1", ex=LOCK_SECONDS)
                    try:
                        await self._write_to(one, plans[one.plan_id], now)
                    except TelegramRetryAfter as exception:
                        logger.warning(f"Server notices wait for the next run: {exception}")
                        return
                    except Exception as exception:
                        logger.error(f"Server notice for '{one.telegram_id}' failed: {exception}")
        finally:
            await self.redis.delete(lock)

    async def _write_to(self, ending: BillingServerGraceEnding, plan: str, now: datetime) -> None:
        telegram_id = ending.telegram_id
        subscription = await self.billing.get_current_subscription(telegram_id)
        if (
            not subscription
            or not subscription.ExpireAt
            or subscription.Status not in (SubscriptionStatus.ACTIVE, SubscriptionStatus.LIMITED)
        ):
            return
        key = f"{ending.ends_at.astimezone(MSK):%Y-%m-%d}"
        if not await self.billing.claim_user_reminder(telegram_id, KIND, key):
            return
        year = now.astimezone(MSK).year
        payload = MessagePayload(
            i18n_key="ntf-servers-fewer",
            i18n_kwargs={
                "day": format_date(ending.ends_at, year),
                "plan": plan,
                "count": COUNTRIES[plan],
                "until": format_date(subscription.ExpireAt, year),
            },
            reply_markup=get_server_notice_keyboard(),
            auto_delete_after=None,
        )
        user = BaseUserDto(telegram_id=telegram_id, name=str(telegram_id), language=Locale.RU)
        try:
            await self.notifications.notify_user(user=user, payload=payload)
        except TelegramRetryAfter:
            await self.billing.release_user_reminder(telegram_id, KIND, key)
            raise
        except TelegramAPIError as exception:
            logger.warning(f"Server notice did not reach '{telegram_id}': {exception}")
            if isinstance(exception, TelegramNetworkError) and is_connect_failure(exception):
                await self.billing.release_user_reminder(telegram_id, KIND, key)
        await asyncio.sleep(SEND_PAUSE_SECONDS)
