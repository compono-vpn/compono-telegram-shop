"""Compare Telegram's Stars ledger with billing and settle what the payment handler could not."""

import asyncio
from collections import defaultdict
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from html import escape
from typing import Any, Optional
from uuid import UUID

from aiogram import Bot
from aiogram.exceptions import TelegramRetryAfter
from aiogram.types import StarTransaction, StarTransactions, TransactionPartnerUser
from loguru import logger
from redis.asyncio import Redis

from src.bot.keyboards import get_user_keyboard
from src.core.enums import PlanType, PurchaseType, TransactionStatus
from src.core.i18n.texts import speaking, t
from src.core.metrics import STARS_RECONCILE_TOTAL
from src.core.utils.message_payload import MessagePayload
from src.core.utils.time import datetime_now
from src.infrastructure.billing import BillingClient
from src.models.dto import UserDto
from src.services.bot_payments import is_stars_gateway, new_purchase_superseded
from src.services.notification import NotificationService
from src.services.stars_charges import already_refunded, claim_charge, first_charge
from src.services.user import UserService

PAGE_SIZE = 100
MAX_PAGES = 200
MAX_WAITS = 2
MAX_WAIT_SECONDS = 60
MIN_AGE = timedelta(minutes=5)
WINDOW = timedelta(days=6)
ALERT_TTL_SECONDS = 24 * 3600
GRANT_WINDOW = timedelta(hours=1)
BUSY_LIMIT = timedelta(hours=6)
CHECKED_KEY = "stars_reconcile_checked"
SINCE_KEY = "stars_reconcile_since"
UNREAD_ALERT_KEY = "stars_reconcile_alert:unread"
ALERT_KEY = "stars_reconcile_alert:{charge_id}"


class StarsLedgerUnreadError(Exception):
    pass


@dataclass
class Charge:
    charge_id: str
    user_id: int
    date: datetime
    refunded_at: Optional[datetime] = None


@dataclass
class StarsReconciler:
    bot: Bot
    billing: BillingClient
    user_service: UserService
    notification_service: NotificationService
    redis_client: Redis
    now: datetime = field(default_factory=datetime_now)
    sleep: Callable[[float], Awaitable[Any]] = asyncio.sleep
    waits_left: int = MAX_WAITS

    async def run(self) -> None:
        since = max(await self._started_at(), self.now - WINDOW)
        try:
            ledger = await self._ledger()
        except TelegramRetryAfter as exception:
            logger.warning(f"Telegram stays busy, the next run reads the ledger: {exception}")
            await self._report_unread(exception)
            return
        await self.redis_client.set(CHECKED_KEY, self.now.isoformat())
        await self.redis_client.delete(UNREAD_ALERT_KEY)
        failed: list[tuple[UUID, Charge]] = []
        for payment_id, charges in ledger.items():
            newest = max(charge.refunded_at or charge.date for charge in charges)
            if newest < since or self.now - newest < MIN_AGE:
                continue
            try:
                await self._settle(payment_id, charges)
            except Exception:
                logger.opt(exception=True).error(f"Could not reconcile '{payment_id}'")
                failed.append((payment_id, charges[0]))
        if failed:
            problem = f"сверка не удалась, всего таких платежей {len(failed)}"
            await self._alert("error", *failed[0], problem)

    async def _started_at(self) -> datetime:
        """Charges older than the first run were settled by hand, so they are never touched."""
        return await self._remembered(SINCE_KEY)

    async def _unchecked_for(self) -> timedelta:
        return self.now - await self._remembered(CHECKED_KEY)

    async def _report_unread(self, exception: TelegramRetryAfter) -> None:
        """One message for a long wait, not one for every run."""
        unread = await self._unchecked_for()
        if unread < BUSY_LIMIT or not await self.redis_client.set(
            UNREAD_ALERT_KEY, "1", nx=True, ex=ALERT_TTL_SECONDS
        ):
            return
        hours = int(unread.total_seconds() // 3600)
        raise StarsLedgerUnreadError(
            f"Telegram уже {hours} ч не показывает список платежей звёздами. "
            "Сверка идёт дальше сама, раз в 10 минут. "
            f"Платежи старше {WINDOW.days} дней она не проверит."
        ) from exception

    async def _remembered(self, key: str) -> datetime:
        await self.redis_client.set(key, self.now.isoformat(), nx=True)
        value = await self.redis_client.get(key)
        return datetime.fromisoformat(value.decode() if isinstance(value, bytes) else value)

    async def _page(self, page: int) -> StarTransactions:
        while True:
            try:
                return await self.bot.get_star_transactions(
                    offset=page * PAGE_SIZE, limit=PAGE_SIZE
                )
            except TelegramRetryAfter as exception:
                if not self.waits_left or exception.retry_after > MAX_WAIT_SECONDS:
                    raise
                self.waits_left -= 1
                logger.warning(f"Telegram is busy, the Stars ledger waits: {exception}")
                await self.sleep(exception.retry_after)

    async def _ledger(self) -> dict[UUID, list[Charge]]:
        incoming: dict[str, tuple[UUID, Charge]] = {}
        refunds: dict[str, datetime] = {}
        for page in range(MAX_PAGES):
            result = await self._page(page)
            for item in result.transactions:
                if item.receiver is not None:
                    refunds[item.id] = item.date
                elif (charge := _invoice_charge(item)) is not None:
                    incoming[item.id] = charge
            if len(result.transactions) < PAGE_SIZE:
                break
        else:
            raise RuntimeError(f"The Stars ledger is longer than {MAX_PAGES * PAGE_SIZE} rows")

        ledger: dict[UUID, list[Charge]] = defaultdict(list)
        for payment_id, charge in incoming.values():
            charge.refunded_at = refunds.get(charge.charge_id)
            ledger[payment_id].append(charge)
        for charges in ledger.values():
            charges.sort(key=lambda charge: charge.date)
        return ledger

    async def _settle(self, payment_id: UUID, charges: list[Charge]) -> None:
        kept = [charge for charge in charges if charge.refunded_at is None]
        transaction = await self.billing.get_transaction(payment_id)
        status = transaction.Status if transaction else None

        if transaction is None or not is_stars_gateway(transaction.GatewayType):
            if kept:
                await self._alert(
                    "unknown", payment_id, kept[0], "звёзды списаны, платежа в биллинге нет"
                )
            return

        user = await self.user_service.get(charges[0].user_id)
        if user is not None and user.is_dev:
            return

        if not kept:
            if status == TransactionStatus.COMPLETED.value:
                await self._report_refund(payment_id, charges[0], transaction)
            return

        if status == TransactionStatus.CANCELED.value:
            for charge in kept:
                await self._refund(payment_id, charge, user, "stars-refunded")
        elif status in (TransactionStatus.PENDING.value, TransactionStatus.COMPLETED.value):
            await self._keep_one(payment_id, kept, transaction, user)
        else:
            await self._alert(
                "unexpected", payment_id, kept[0], f"звёзды не возвращены, в биллинге {status}"
            )

    async def _keep_one(
        self, payment_id: UUID, kept: list[Charge], transaction: Any, user: Optional[UserDto]
    ) -> None:
        paid_by = await first_charge(self.redis_client, payment_id)
        paying = next((charge for charge in kept if charge.charge_id == paid_by), kept[0])
        await claim_charge(self.redis_client, payment_id, paying.charge_id)
        for charge in kept:
            if charge is not paying:
                await self._refund(payment_id, charge, user, "stars-paid-twice")

        if transaction.Status != TransactionStatus.PENDING.value:
            return
        if await new_purchase_superseded(self.billing, transaction):
            logger.warning(
                f"Stars payment '{payment_id}' would buy nothing, waiting for its cancel"
            )
            return
        await self.billing.handle_free_payment(payment_id)
        self._count("completed", payment_id)

    async def _report_refund(self, payment_id: UUID, charge: Charge, transaction: Any) -> None:
        """Billing takes the days off the current subscription, whichever payment created it."""
        if not await self._owns_current_subscription(transaction):
            await self._alert(
                "refund_unclear",
                payment_id,
                charge,
                "звёзды вернули, но текущая подписка от другого платежа, доступ не тронут",
            )
            return
        await self.billing.refund_payment(payment_id, reason="stars refunded in Telegram")
        self._count("refund_reported", payment_id)

    async def _owns_current_subscription(self, transaction: Any) -> bool:
        if transaction.PurchaseType != PurchaseType.NEW.value:
            return True
        if getattr(transaction.Plan, "type", None) == PlanType.PROXY.value:
            return True
        current = await self.billing.get_current_subscription(transaction.UserTelegramID)
        if not current or not current.CreatedAt or not transaction.UpdatedAt:
            return False
        return timedelta(0) <= current.CreatedAt - transaction.UpdatedAt <= GRANT_WINDOW

    async def _refund(
        self, payment_id: UUID, charge: Charge, user: Optional[UserDto], text_key: str
    ) -> None:
        try:
            await self.bot.refund_star_payment(
                user_id=charge.user_id, telegram_payment_charge_id=charge.charge_id
            )
        except Exception as exception:
            if already_refunded(exception):
                return
            await self._alert(
                "refund_failed", payment_id, charge, f"Telegram не вернул звёзды: {exception}"
            )
            return
        self._count("refunded", payment_id)
        try:
            with speaking(user.language if user else None):
                text = t(text_key)
            await self.bot.send_message(charge.user_id, text)
        except Exception:
            logger.opt(exception=True).warning(f"Could not tell {charge.user_id} about the refund")
        await self._alert("refunded", payment_id, charge, "звёзды вернули автоматически", user)

    async def _alert(
        self,
        outcome: str,
        payment_id: UUID,
        charge: Charge,
        problem: str,
        user: Optional[UserDto] = None,
    ) -> None:
        self._count(outcome, payment_id)
        key = ALERT_KEY.format(charge_id=f"{charge.charge_id}:{outcome}")
        if await self.redis_client.get(key):
            return
        text = f"Платёж {payment_id}, списание {charge.charge_id}: {problem}"
        await self.notification_service.error_notify(
            error_id=charge.user_id,
            traceback_str=text,
            payload=MessagePayload.not_deleted(
                i18n_key="ntf-event-error",
                i18n_kwargs={
                    "user": True,
                    "user_id": str(charge.user_id),
                    "user_name": user.name if user else "-",
                    "username": (user.username if user else None) or False,
                    "error": f"Сверка звёзд. {escape(text[:480])}",
                },
                reply_markup=get_user_keyboard(charge.user_id),
            ),
        )
        await self.redis_client.set(key, "1", ex=ALERT_TTL_SECONDS)

    @staticmethod
    def _count(outcome: str, payment_id: UUID) -> None:
        STARS_RECONCILE_TOTAL.labels(outcome=outcome).inc()
        logger.info(f"Stars reconcile of '{payment_id}': {outcome}")


def _invoice_charge(item: StarTransaction) -> Optional[tuple[UUID, Charge]]:
    source: Any = item.source
    if not isinstance(source, TransactionPartnerUser) or not source.invoice_payload:
        return None
    try:
        payment_id = UUID(source.invoice_payload)
    except ValueError:
        return None
    return payment_id, Charge(charge_id=item.id, user_id=source.user.id, date=item.date)
