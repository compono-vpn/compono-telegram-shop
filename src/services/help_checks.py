"""Read-only checks behind the help menu (COM-230).

The menu reads the customer's own plan, payments and the server state. It never writes to billing
or the panel: no refunds, extensions, blocks or plan changes.
"""

import asyncio
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from enum import StrEnum, auto
from typing import Iterable, Optional
from zoneinfo import ZoneInfo

from loguru import logger

from src.core.enums import PlanType, SubscriptionStatus, TransactionStatus
from src.core.utils.time import datetime_now
from src.infrastructure.billing import BillingClient
from src.infrastructure.billing.models import BillingTransaction
from src.models.dto.subscription import BaseSubscriptionDto
from src.services.remnawave import RemnawaveService

CHECK_TIMEOUT_SECONDS = 5
MOSCOW = ZoneInfo("Europe/Moscow")

COUNTRY_LABELS = {
    "CH": "🇨🇭 Швейцария",
    "DE": "🇩🇪 Германия",
    "FI": "🇫🇮 Финляндия",
    "GB": "🇬🇧 Великобритания",
    "LT": "🇱🇹 Литва",
    "NL": "🇳🇱 Нидерланды",
    "NO": "🇳🇴 Норвегия",
    "SE": "🇸🇪 Швеция",
}


class PlanState(StrEnum):
    NONE = auto()
    TRIAL = auto()
    ACTIVE = auto()
    EXPIRED = auto()
    LIMITED = auto()
    DISABLED = auto()


class PaymentState(StrEnum):
    NONE = auto()
    PENDING = auto()
    APPLIED = auto()
    NOT_APPLIED = auto()
    ENDED = auto()
    FAILED = auto()
    REFUNDED = auto()
    UNKNOWN = auto()


class ServersState(StrEnum):
    UP = auto()
    PARTLY_DOWN = auto()
    ALL_DOWN = auto()
    UNKNOWN = auto()


@dataclass(frozen=True)
class ServersCheck:
    state: ServersState
    down: tuple[str, ...] = ()


def plan_state(subscription: Optional[BaseSubscriptionDto]) -> PlanState:
    if subscription is None:
        return PlanState.NONE
    status = subscription.get_status
    if status == SubscriptionStatus.ACTIVE:
        return PlanState.TRIAL if subscription.is_trial else PlanState.ACTIVE
    if status == SubscriptionStatus.LIMITED:
        return PlanState.LIMITED
    if status == SubscriptionStatus.EXPIRED:
        return PlanState.EXPIRED
    if status == SubscriptionStatus.DELETED:
        return PlanState.NONE
    return PlanState.DISABLED


def plan_until(subscription: Optional[BaseSubscriptionDto]) -> str:
    if subscription is None or subscription.is_unlimited:
        return ""
    return subscription.expire_at.astimezone(MOSCOW).strftime("%d.%m.%Y")


def _created_at(transaction: BillingTransaction) -> datetime:
    created = transaction.CreatedAt or datetime.min.replace(tzinfo=timezone.utc)
    return created if created.tzinfo else created.replace(tzinfo=timezone.utc)


def _still_covers(transaction: BillingTransaction) -> bool:
    duration = transaction.Plan.duration if transaction.Plan else 0
    if duration <= 0:
        return duration == -1
    return _created_at(transaction) + timedelta(days=duration) > datetime_now()


def payment_state(
    transactions: Iterable[BillingTransaction],
    subscription: Optional[BaseSubscriptionDto],
) -> PaymentState:
    trial_plan_id = subscription.plan.id if subscription and subscription.is_trial else None
    relevant = sorted(
        (
            t
            for t in transactions
            if not t.IsTest
            and t.Plan is not None
            and t.Plan.type != PlanType.PROXY
            and t.Plan.id != trial_plan_id
        ),
        key=_created_at,
        reverse=True,
    )
    if not relevant:
        return PaymentState.NONE

    latest = relevant[0].Status
    if latest == TransactionStatus.PENDING:
        return PaymentState.PENDING

    has_paid_plan = plan_state(subscription) in (PlanState.ACTIVE, PlanState.LIMITED)
    settled = next(
        (
            t
            for t in relevant
            if t.Status in (TransactionStatus.COMPLETED, TransactionStatus.REFUNDED)
        ),
        None,
    )
    covering = (
        settled is not None
        and settled.Status == TransactionStatus.COMPLETED
        and _still_covers(settled)
    )
    if covering and not has_paid_plan:
        return PaymentState.NOT_APPLIED
    if latest == TransactionStatus.COMPLETED:
        return PaymentState.APPLIED if has_paid_plan else PaymentState.ENDED
    if latest == TransactionStatus.REFUNDED:
        return PaymentState.REFUNDED
    return PaymentState.FAILED


async def check_payment(
    billing: BillingClient,
    telegram_id: int,
    subscription: Optional[BaseSubscriptionDto],
) -> PaymentState:
    try:
        transactions = await asyncio.wait_for(
            billing.list_transactions(telegram_id), CHECK_TIMEOUT_SECONDS
        )
    except Exception:
        logger.opt(exception=True).warning(f"Help: payment check failed for '{telegram_id}'")
        return PaymentState.UNKNOWN
    return payment_state(transactions, subscription)


async def check_servers(remnawave_service: RemnawaveService) -> ServersCheck:
    try:
        countries = await asyncio.wait_for(
            remnawave_service.get_countries_up(), CHECK_TIMEOUT_SECONDS
        )
    except Exception:
        logger.opt(exception=True).warning("Help: server check failed")
        return ServersCheck(ServersState.UNKNOWN)
    if not countries:
        return ServersCheck(ServersState.UNKNOWN)
    down = tuple(
        COUNTRY_LABELS.get(code, code) for code, is_up in sorted(countries.items()) if not is_up
    )
    if not down:
        return ServersCheck(ServersState.UP)
    if len(down) == len(countries):
        return ServersCheck(ServersState.ALL_DOWN, down)
    return ServersCheck(ServersState.PARTLY_DOWN, down)
