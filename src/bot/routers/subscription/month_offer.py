from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Optional

from loguru import logger

from src.bot.plan_screen import MONTH_DAYS, price_text, split_name
from src.core.enums import PurchaseType
from src.infrastructure.billing import BillingClient, billing_price_details_to_dto
from src.models.dto import PlanDto, UserDto
from src.services.bot_payments import display_currency
from src.services.channel_incentive import ChannelIncentiveService
from src.services.experiment import ExperimentService
from src.services.trial_activation import first_monthly_plan

from .checkout_experiments import build_checkout_context


@dataclass(frozen=True)
class MonthOffer:
    plan: PlanDto
    price: str
    discount_percent: int = 0
    days: int = MONTH_DAYS

    @property
    def title(self) -> str:
        return split_name(self.plan.name)[1]


async def month_offer(
    billing: BillingClient,
    experiment_service: ExperimentService,
    channel_incentive_service: ChannelIncentiveService,
    user: UserDto,
) -> Optional[MonthOffer]:
    """The first plan for a month, at the price the payment screen will ask."""
    try:
        async with asyncio.timeout(3):
            plan = await first_monthly_plan(billing, user.telegram_id)
            if plan is None or plan.id is None:
                return None
            context = build_checkout_context(
                experiment_service,
                user,
                plan=plan,
                duration_days=MONTH_DAYS,
                purchase_type=PurchaseType.NEW,
            )
            currency = await display_currency(billing)
            details = await billing.calculate_price(
                telegram_id=user.telegram_id,
                plan_id=plan.id,
                duration_days=MONTH_DAYS,
                currency=currency,
                experiment=context.billing_experiment if context else None,
                channel_discount=await channel_incentive_service.discount_context(user),
            )
            pricing = billing_price_details_to_dto(details)
            return MonthOffer(
                plan=plan,
                price=price_text(pricing.final_amount, currency),
                discount_percent=int(pricing.discount_percent or 0),
            )
    except Exception:
        logger.opt(exception=True).warning("Month offer unavailable, the menu shows plans")
        return None
