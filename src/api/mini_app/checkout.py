from __future__ import annotations

import json
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, Optional, cast
from uuid import UUID

from aiogram import Bot
from aiogram_dialog import DialogManager
from redis.asyncio import Redis

from src.bot.routers.subscription import handlers
from src.bot.routers.subscription.checkout_experiments import CHECKOUT_EVENT_CACHE_KEY
from src.core.constants import USER_KEY
from src.core.enums import PaymentGatewayType, PurchaseType, SubscriptionStatus
from src.core.utils.adapter import DialogDataAdapter
from src.infrastructure.billing import BillingClient, billing_price_details_to_dto
from src.models.dto import PlanDto, UserDto
from src.services.bot_payments import (
    is_crypto_gateway,
    new_purchase_superseded,
    offered_crypto_assets,
)
from src.services.channel_incentive import ChannelIncentiveService
from src.services.experiment import ExperimentService
from src.services.notification import NotificationService

SESSION_TTL = 3600
KEPT_KEYS = (handlers.PAYMENT_CACHE_KEY, CHECKOUT_EVENT_CACHE_KEY)


def purchase_type_for(user: UserDto, plan_id: Optional[int]) -> PurchaseType:
    subscription = user.current_subscription
    if subscription is None or subscription.is_trial:
        return PurchaseType.NEW
    if subscription.plan.id == plan_id:
        return PurchaseType.RENEW
    return PurchaseType.CHANGE


def can_buy(user: UserDto) -> bool:
    subscription = user.current_subscription
    if subscription is None:
        return True
    if subscription.get_status == SubscriptionStatus.DISABLED:
        return False
    return subscription.is_trial or not subscription.is_unlimited


@dataclass
class CheckoutSession:
    """What the bot's checkout reads from a dialog, for a customer who has no dialog open.

    The app creates payments with the bot's own code, so prices, experiments, reminders and the
    rule "one pending payment per choice" stay in one place.
    """

    redis: Redis
    user: UserDto
    bot: Bot
    dialog_data: dict[str, Any] = field(default_factory=dict)

    @property
    def middleware_data(self) -> dict[str, Any]:
        return {USER_KEY: self.user, "bot": self.bot}

    @property
    def _key(self) -> str:
        return f"mini_app_checkout:{self.user.telegram_id}"

    async def load(self) -> None:
        raw = await self.redis.get(self._key)
        if raw:
            self.dialog_data.update(json.loads(raw))

    async def save(self) -> None:
        kept = {key: self.dialog_data[key] for key in KEPT_KEYS if key in self.dialog_data}
        await self.redis.set(self._key, json.dumps(kept), ex=SESSION_TTL)


async def _drop_stale_payment(
    session: CheckoutSession, billing: BillingClient, cache_key: str, price: Decimal
) -> None:
    """Forget a pending payment that would buy nothing or charge another price than shown.

    A dialog loses its payments when the customer moves on; the app's outlive that in Redis.
    """
    cache = handlers._load_payment_data(cast(DialogManager, session))
    if cache_key not in cache:
        return
    transaction = await billing.get_transaction(UUID(cache[cache_key]["payment_id"]))
    if (
        transaction is None
        or transaction.Pricing is None
        or Decimal(str(billing_price_details_to_dto(transaction.Pricing).final_amount)) != price
        or await new_purchase_superseded(billing, transaction)
    ):
        cache.pop(cache_key)


async def create_payment(
    session: CheckoutSession,
    plan: PlanDto,
    days: int,
    gateway_type: PaymentGatewayType,
    price: Decimal,
    *,
    billing: BillingClient,
    notification_service: NotificationService,
    experiment_service: ExperimentService,
    channel_incentive_service: ChannelIncentiveService,
) -> Optional[handlers.CachedPaymentData]:
    dialog = cast(DialogManager, session)
    await session.load()
    session.dialog_data["purchase_type"] = purchase_type_for(session.user, plan.id)
    DialogDataAdapter(dialog).save(plan)

    metadata = None
    cache_key = handlers._get_cache_key(dialog, days, gateway_type)
    if is_crypto_gateway(gateway_type):
        asset = offered_crypto_assets()[0]
        metadata = {"chain": asset.chain, "token": asset.token}
        cache_key = f"{cache_key}:{asset.id}"

    await _drop_stale_payment(session, billing, cache_key, price)
    payment = await handlers._reusable_payment(dialog, billing, cache_key)
    if payment is None:
        payment = await handlers._create_payment_and_get_data(
            dialog_manager=dialog,
            plan=plan,
            duration_days=days,
            gateway_type=gateway_type,
            billing=billing,
            notification_service=notification_service,
            redis_client=session.redis,
            experiment_service=experiment_service,
            channel_incentive_service=channel_incentive_service,
            gateway_metadata=metadata,
        )
        if payment:
            handlers._load_payment_data(dialog)[cache_key] = payment
    await session.save()
    return payment
