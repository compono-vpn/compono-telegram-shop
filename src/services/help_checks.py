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
UNLIMITED = datetime(2099, 1, 1, tzinfo=timezone.utc)
EXPIRY_TOLERANCE = timedelta(days=1)
ACTIVATION_GRACE = timedelta(minutes=5)
MANUAL_GRANT = "MANUAL_GRANT"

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
    ACTIVATING = auto()
    APPLIED = auto()
    NOT_APPLIED = auto()
    ENDED = auto()
    FAILED = auto()
    REFUNDED = auto()
    UNKNOWN = auto()


class ServersState(StrEnum):
    UP = auto()
    DEGRADED = auto()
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


def _utc(value: Optional[datetime]) -> datetime:
    value = value or datetime.min.replace(tzinfo=timezone.utc)
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def _paid_until(start: datetime, transaction: BillingTransaction) -> datetime:
    duration = transaction.Plan.duration if transaction.Plan else 0
    return UNLIMITED if duration == -1 else start + timedelta(days=max(duration, 0))


def _is_vpn_payment(transaction: BillingTransaction) -> bool:
    return (
        not transaction.IsTest
        and transaction.Plan is not None
        and transaction.Plan.type != PlanType.PROXY
        and transaction.GatewayType != MANUAL_GRANT
    )


def _refunded_days(paid: list[BillingTransaction], since: datetime) -> timedelta:
    return timedelta(
        days=sum(
            max(t.Plan.duration, 0)
            for t in paid
            if t.Status == TransactionStatus.REFUNDED
            and t.Plan is not None
            and _utc(t.UpdatedAt or t.CreatedAt) > since
        )
    )


def _is_applied(
    paid: list[BillingTransaction], subscription: Optional[BaseSubscriptionDto]
) -> bool:
    """paid: completed and refunded payments, oldest first.

    Billing takes a refunded payment's days off the end of the plan at the time of the refund.
    """
    completed = [t for t in paid if t.Status == TransactionStatus.COMPLETED]
    if not completed:
        return True
    last = completed[-1]
    last_at = _utc(last.CreatedAt)
    refunded = _refunded_days(paid, since=last_at)
    if subscription and plan_state(subscription) in (PlanState.ACTIVE, PlanState.LIMITED):
        due = _paid_until(last_at, last) - refunded
        return subscription.is_unlimited or subscription.expire_at >= due - EXPIRY_TOLERANCE
    end = _utc(None)
    for transaction in paid:
        refunded_before_last = (
            transaction.Status == TransactionStatus.REFUNDED
            and _utc(transaction.UpdatedAt or transaction.CreatedAt) <= last_at
        )
        if not refunded_before_last:
            end = _paid_until(max(end, _utc(transaction.CreatedAt)), transaction)
    return end - refunded <= datetime_now()


def payment_state(
    transactions: Iterable[BillingTransaction],
    subscription: Optional[BaseSubscriptionDto],
) -> PaymentState:
    """What the customer may be told about their payments.

    A paid but missing plan wins over everything newer, so nobody who has paid is asked to pay
    again. Billing completes a payment first and creates the plan up to a minute later, hence
    ACTIVATING. Renewals add to the remaining time, so without a plan the payments are stacked.
    """
    relevant = sorted(filter(_is_vpn_payment, transactions), key=lambda t: _utc(t.CreatedAt))
    if not relevant:
        return PaymentState.NONE

    paid = [
        t for t in relevant if t.Status in (TransactionStatus.COMPLETED, TransactionStatus.REFUNDED)
    ]
    if not _is_applied(paid, subscription):
        finished_at = max(
            _utc(t.UpdatedAt or t.CreatedAt)
            for t in paid
            if t.Status == TransactionStatus.COMPLETED
        )
        if datetime_now() - finished_at < ACTIVATION_GRACE:
            return PaymentState.ACTIVATING
        return PaymentState.NOT_APPLIED

    latest = relevant[-1].Status
    if latest == TransactionStatus.PENDING:
        return PaymentState.PENDING
    if latest == TransactionStatus.COMPLETED:
        has_plan = plan_state(subscription) in (PlanState.ACTIVE, PlanState.LIMITED)
        return PaymentState.APPLIED if has_plan else PaymentState.ENDED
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
            remnawave_service.get_nodes_by_country(), CHECK_TIMEOUT_SECONDS
        )
    except Exception:
        logger.opt(exception=True).warning("Help: server check failed")
        return ServersCheck(ServersState.UNKNOWN)
    if not countries:
        return ServersCheck(ServersState.UNKNOWN)
    down = tuple(
        COUNTRY_LABELS.get(code, code)
        for code, nodes in sorted(countries.items())
        if not any(nodes)
    )
    if len(down) == len(countries):
        return ServersCheck(ServersState.ALL_DOWN)
    if down:
        return ServersCheck(ServersState.PARTLY_DOWN, down)
    some_down = any(not up for nodes in countries.values() for up in nodes)
    return ServersCheck(ServersState.DEGRADED if some_down else ServersState.UP)
