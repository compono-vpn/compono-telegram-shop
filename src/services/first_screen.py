from decimal import Decimal, InvalidOperation
from typing import Optional

from loguru import logger

from src.core.enums import Currency
from src.infrastructure.billing import BillingClient
from src.infrastructure.billing.models import BillingPlan
from src.services.bot_payments import display_currency
from src.services.payment_nudge import format_price_text

MONTH_DAYS = 30


def _month_price(plan: BillingPlan, currency: str) -> Optional[Decimal]:
    if not plan.IsActive or plan.Type == "PROXY" or plan.Availability == "TRIAL":
        return None
    for duration in plan.Durations:
        if duration.Days != MONTH_DAYS:
            continue
        for price in duration.Prices:
            if price.Currency != currency:
                continue
            try:
                return Decimal(price.Price)
            except InvalidOperation:
                return None
    return None


async def cheapest_month_price(billing: BillingClient, telegram_id: int) -> Optional[str]:
    try:
        currency = await display_currency(billing)
        plans = await billing.get_available_plans(telegram_id)
        prices = [p for p in (_month_price(plan, currency) for plan in plans) if p and p > 0]
        return format_price_text(min(prices), Currency(currency).value) if prices else None
    except Exception:
        logger.opt(exception=True).warning("Could not read the cheapest plan price")
        return None
