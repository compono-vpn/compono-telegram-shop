"""Tells customers about the February 2027 prices (COM-225).

Off unless APP_PRICE_NOTICES_ENABLED is on. The owner approved four rounds, their dates and their
texts: the channel first, the bot two days later, and both again in the last week. A round goes out
at 12:00 Moscow time of its day; after a failure it is continued until 21:00 of the same day.
Nothing is sent when billing's prices differ from the ones in the texts. Billing's reminder claims
keep every message to one per person (and one per channel post), also across restarts.
"""

import asyncio
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any, Literal, Optional

from aiogram import Bot
from aiogram.exceptions import (
    TelegramAPIError,
    TelegramNetworkError,
    TelegramRetryAfter,
    TelegramServerError,
)
from aiogram.types import ChatMemberAdministrator, ChatMemberOwner
from loguru import logger
from redis.asyncio import Redis

from src.bot.keyboards import get_price_notice_keyboard
from src.bot.plan_screen import split_name
from src.core.config.base import BaseConfig
from src.core.enums import Locale, SubscriptionStatus
from src.core.storage.keys import (
    PriceNoticeDoneKey,
    PriceNoticeLockKey,
    PriceNoticeReachedKey,
    PriceNoticeReadyKey,
)
from src.core.utils.message_payload import MessagePayload
from src.core.utils.time import MSK
from src.infrastructure.billing import BillingClient
from src.infrastructure.billing.models import BillingSubscription
from src.models.dto import BaseUserDto
from src.services.notification import NotificationService
from src.services.telegram_connect_retry import is_connect_failure

PRICES_START = datetime(2027, 2, 1, tzinfo=MSK)
LAST_HOUR = 21
KIND = "PRICE_NOTICE"
CAMPAIGN = "2027-02"
SNAPSHOT_KEY = f"{CAMPAIGN}/bot-first-plan"
LOCK_SECONDS = 10 * 60
STATE_TTL_SECONDS = 60 * 24 * 60 * 60
SEND_PAUSE_SECONDS = 0.05
# Shorter growth is a gift for an invited friend, not a paid period.
EXTENDED_DAYS = 28
FOREVER_YEAR = 2099

# Rubles named in the approved texts: (plan, days) -> (today, from February 1).
TEXT_PRICES: dict[tuple[str, int], tuple[int, int]] = {
    ("Старт", 30): (119, 159),
    ("Про", 30): (239, 329),
    ("Макс", 30): (399, 549),
    ("Ультра", 30): (799, 1099),
    ("Старт", 365): (999, 1349),
}
# The plans that lose servers, in the form that follows "на".
FEWER_SERVERS = {"Старт": "Старте", "Про": "Про"}
MONTHS = (
    "января",
    "февраля",
    "марта",
    "апреля",
    "мая",
    "июня",
    "июля",
    "августа",
    "сентября",
    "октября",
    "ноября",
    "декабря",
)


class PriceNoticesConfig(BaseConfig, env_prefix="APP_PRICE_NOTICES_"):
    enabled: bool = False
    channel: str = "@componovpn"


@dataclass(frozen=True)
class Round:
    name: Literal["channel-first", "bot-first", "channel-last", "bot-last"]
    starts_at: datetime

    @property
    def to_channel(self) -> bool:
        return self.name.startswith("channel")

    @property
    def ends_at(self) -> datetime:
        return self.starts_at.replace(hour=LAST_HOUR)


ROUNDS = (
    Round("channel-first", datetime(2027, 1, 11, 12, tzinfo=MSK)),
    Round("bot-first", datetime(2027, 1, 13, 12, tzinfo=MSK)),
    Round("channel-last", datetime(2027, 1, 25, 12, tzinfo=MSK)),
    Round("bot-last", datetime(2027, 1, 27, 12, tzinfo=MSK)),
)


class PriceNotices:
    def __init__(
        self,
        redis: Redis,
        billing: BillingClient,
        notifications: NotificationService,
        bot: Bot,
        channel: str,
        owner_id: int,
    ) -> None:
        self.redis = redis
        self.billing = billing
        self.notifications = notifications
        self.bot = bot
        self.channel = channel
        self.owner_id = owner_id

    async def tick(self, now: datetime) -> None:
        if now >= PRICES_START:
            return
        lock = PriceNoticeLockKey().pack()
        if not await self.redis.set(lock, "1", nx=True, ex=LOCK_SECONDS):
            return
        try:
            await self._tell_about_unfinished(now)
            current = next((r for r in ROUNDS if r.starts_at <= now < r.ends_at), None)
            if current is None:
                await self._check_readiness(now)
            elif not await self._is_marked(current, "done"):
                await self._run(current)
        finally:
            await self.redis.delete(lock)

    async def _run(self, current: Round) -> None:
        plans = await self._plans_with_text_prices()
        if plans is None:
            await self._tell_owner_once(current, "blocked", "ntf-price-blocked", reason="prices")
            return
        if current.to_channel:
            await self._post_to_channel(current)
        else:
            await self._write_to_subscribers(current, plans)

    async def _post_to_channel(self, current: Round) -> None:
        if not await self._can_post():
            await self._tell_owner_once(current, "blocked", "ntf-price-blocked", reason="channel")
            return
        key = f"{CAMPAIGN}/{current.name}"
        if not await self.billing.claim_user_reminder(self.owner_id, KIND, key):
            await self._mark(current, "done")
            await self._tell_owner("ntf-price-unsure")
            return
        translator = self.notifications.translator_hub.get_translator_by_locale(locale=Locale.RU)
        report = "ntf-price-report-channel"
        try:
            await self.bot.send_message(
                chat_id=self.channel,
                text=translator.get(f"ntf-price-{current.name}"),
                disable_web_page_preview=True,
            )
        except (TelegramNetworkError, TelegramServerError) as exception:
            logger.warning(f"Price notice in the channel failed: {exception}")
            if isinstance(exception, TelegramNetworkError) and is_connect_failure(exception):
                await self.billing.release_user_reminder(self.owner_id, KIND, key)
                return
            report = "ntf-price-unsure"
        except TelegramAPIError as exception:
            logger.warning(f"Price notice in the channel was refused: {exception}")
            await self.billing.release_user_reminder(self.owner_id, KIND, key)
            return
        await self._mark(current, "done")
        await self._tell_owner(report)

    async def _write_to_subscribers(self, current: Round, plans: dict[int, str]) -> None:
        reached_key = PriceNoticeReachedKey(round_name=current.name).pack()
        raw = await self.redis.get(reached_key)
        reached = int(raw) if raw else 0
        total = 0
        complete = True
        for telegram_id in await self.billing.active_customer_ids():
            await self.redis.set(PriceNoticeLockKey().pack(), "1", ex=LOCK_SECONDS)
            try:
                delivered = await self._write_to(telegram_id, current, plans)
            except TelegramUnreachableError:
                return
            except Exception as exception:
                logger.warning(f"Price notice for '{telegram_id}' is put off: {exception}")
                complete = False
                continue
            if delivered is not None:
                total += 1
                await asyncio.sleep(SEND_PAUSE_SECONDS)
            if delivered:
                reached += 1
                await self.redis.set(reached_key, str(reached), ex=STATE_TTL_SECONDS)
        if complete:
            await self._mark(current, "done")
            logger.info(f"Price notice '{current.name}' is done: {reached} of {total}")
            await self._tell_owner(
                "ntf-price-report",
                delivered=str(reached),
                total=str(total),
            )

    async def _write_to(
        self, telegram_id: int, current: Round, plans: dict[int, str]
    ) -> Optional[bool]:
        """None when this round is not for this person, False when nobody knows it arrived."""
        subscription = await self.billing.get_current_subscription(telegram_id)
        if not _is_paid_plan(subscription, plans):
            return None
        assert subscription and subscription.Plan and subscription.ExpireAt
        plan_id, until = subscription.Plan.id, subscription.ExpireAt
        if current.name == "bot-last" and await self._has_extended(telegram_id, subscription):
            return None
        if current.name == "bot-first":
            await self._save_plan(telegram_id, plan_id, until)

        key = f"{CAMPAIGN}/{current.name}"
        if not await self.billing.claim_user_reminder(telegram_id, KIND, key):
            return False
        payload = _payload(current, plans[plan_id], until)
        user = BaseUserDto(telegram_id=telegram_id, name=str(telegram_id), language=Locale.RU)
        try:
            return await self._send(user, payload)
        except TelegramUnreachableError:
            await self.billing.release_user_reminder(telegram_id, KIND, key)
            raise

    async def _send(self, user: BaseUserDto, payload: MessagePayload) -> bool:
        for _ in range(3):
            try:
                return bool(await self.notifications.notify_user(user=user, payload=payload))
            except TelegramRetryAfter as exception:
                await self.redis.set(
                    PriceNoticeLockKey().pack(), "1", ex=LOCK_SECONDS + int(exception.retry_after)
                )
                await asyncio.sleep(exception.retry_after)
            except TelegramNetworkError as exception:
                if is_connect_failure(exception):
                    raise TelegramUnreachableError from exception
                logger.warning(f"Price notice to '{user.telegram_id}' has no answer: {exception}")
                return True
            except TelegramAPIError as exception:
                logger.warning(f"Price notice did not reach '{user.telegram_id}': {exception}")
                return False
        raise TelegramUnreachableError

    async def _saved_plan(self, telegram_id: int) -> str:
        reminders = await self.billing.list_user_reminders(telegram_id, KIND)
        return next((r.answer for r in reminders if r.dedup_key == SNAPSHOT_KEY and r.answer), "")

    async def _save_plan(self, telegram_id: int, plan_id: int, until: datetime) -> None:
        """Under its own key: billing never releases a reminder that has an answer."""
        if await self._saved_plan(telegram_id):
            return
        await self.billing.claim_user_reminder(telegram_id, KIND, SNAPSHOT_KEY)
        await self.billing.answer_user_reminder(
            telegram_id, KIND, SNAPSHOT_KEY, f"P{plan_id}_{until:%Y%m%d}"
        )

    async def _has_extended(self, telegram_id: int, subscription: BillingSubscription) -> bool:
        """Compared with what the first round saved: billing lists no website payments."""
        assert subscription.Plan and subscription.ExpireAt
        saved = await self._saved_plan(telegram_id)
        if not saved:
            first = next(r for r in ROUNDS if r.name == "bot-first")
            return bool(subscription.CreatedAt and subscription.CreatedAt >= first.starts_at)
        plan_id, _, until = saved.removeprefix("P").partition("_")
        grown = subscription.ExpireAt.date() - date.fromisoformat(until)
        return int(plan_id) != subscription.Plan.id or grown.days >= EXTENDED_DAYS

    async def _plans_with_text_prices(self) -> Optional[dict[int, str]]:
        """Plan id -> name, or None when billing's prices are not the ones in the texts."""
        billing_plans = await self.billing.list_plans()
        plans = {p.ID: split_name(p.Name)[1] for p in billing_plans}
        today: dict[tuple[str, int], Decimal] = {}
        for plan in billing_plans:
            for duration in plan.Durations:
                for price in duration.Prices:
                    if price.Currency == "RUB":
                        today[plans[plan.ID], duration.Days] = Decimal(price.Price)
        later = {
            (plans[p.plan_id], p.days): p.price
            for p in await self.billing.list_upcoming_prices()
            if p.currency == "RUB" and p.starts_at == PRICES_START and p.plan_id in plans
        }
        wrong = {
            key: (today.get(key), later.get(key))
            for key, prices in TEXT_PRICES.items()
            if today.get(key) != prices[0] or later.get(key) != prices[1]
        }
        if wrong:
            logger.warning(f"Price notices wait, billing has other prices: {wrong}")
            return None
        priced = {name for name, _ in TEXT_PRICES}
        return {plan_id: name for plan_id, name in plans.items() if name in priced}

    async def _can_post(self) -> bool:
        try:
            member = await self.bot.get_chat_member(self.channel, self.bot.id)
        except TelegramAPIError as exception:
            logger.warning(f"Price notices: rights in {self.channel} are unknown: {exception}")
            return False
        if isinstance(member, ChatMemberOwner):
            return True
        return isinstance(member, ChatMemberAdministrator) and bool(member.can_post_messages)

    async def _check_readiness(self, now: datetime) -> None:
        """Once a day in the log, so that a problem shows before the day of a round."""
        key = PriceNoticeReadyKey().pack()
        upcoming = next((r for r in ROUNDS if r.starts_at > now), None)
        if upcoming is None or await self.redis.get(key):
            return
        await self.redis.set(key, "1", ex=int(timedelta(days=1).total_seconds()))
        prices = await self._plans_with_text_prices() is not None
        channel = await self._can_post()
        logger.info(
            f"Price notices: next is '{upcoming.name}' at {upcoming.starts_at:%d.%m %H:%M}, "
            f"prices match: {prices}, may post in {self.channel}: {channel}"
        )

    async def _tell_about_unfinished(self, now: datetime) -> None:
        for past in ROUNDS:
            is_over = past.ends_at <= now < past.ends_at + timedelta(days=1)
            if is_over and not await self._is_marked(past, "done"):
                await self._tell_owner_once(past, "late", "ntf-price-late")

    async def _tell_owner_once(self, current: Round, what: str, text: str, **kwargs: Any) -> None:
        if not await self._is_marked(current, what):
            await self._mark(current, what)
            await self._tell_owner(text, **kwargs)

    async def _tell_owner(self, text: str, **kwargs: Any) -> None:
        payload = MessagePayload.not_deleted(i18n_key=text, i18n_kwargs=kwargs)
        await self.notifications.notify_super_dev(payload)

    async def _is_marked(self, current: Round, what: str) -> bool:
        key = PriceNoticeDoneKey(round_name=current.name, what=what).pack()
        return bool(await self.redis.get(key))

    async def _mark(self, current: Round, what: str) -> None:
        key = PriceNoticeDoneKey(round_name=current.name, what=what).pack()
        await self.redis.set(key, "1", ex=STATE_TTL_SECONDS)


class TelegramUnreachableError(Exception):
    """Telegram cannot be reached, the round goes on at the next tick."""


def _is_paid_plan(subscription: Optional[BillingSubscription], plans: dict[int, str]) -> bool:
    return bool(
        subscription
        and subscription.Plan
        and subscription.Plan.id in plans
        and not subscription.IsTrial
        and subscription.Status == SubscriptionStatus.ACTIVE
        and subscription.ExpireAt
        and subscription.ExpireAt.year < FOREVER_YEAR
    )


def _payload(current: Round, plan: str, until: datetime) -> MessagePayload:
    old, new = TEXT_PRICES[plan, 30]
    key = f"ntf-price-{current.name}"
    if current.name == "bot-first" and plan in FEWER_SERVERS:
        key += "-servers"
    return MessagePayload(
        i18n_key=key,
        i18n_kwargs={
            "plan": plan,
            "on_plan": FEWER_SERVERS.get(plan, plan),
            "old": str(old),
            "new": str(new),
            "until": format_date(until, current.starts_at.year),
        },
        reply_markup=get_price_notice_keyboard(),
        auto_delete_after=None,
    )


def format_date(moment: datetime, this_year: int) -> str:
    day = moment.astimezone(MSK)
    text = f"{day.day} {MONTHS[day.month - 1]}"
    return text if day.year == this_year else f"{text} {day.year} года"
