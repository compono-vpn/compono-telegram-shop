"""The cheapest month price on the first screen of a new user."""

from __future__ import annotations

from unittest.mock import AsyncMock

import pytest

from src.infrastructure.billing.models import BillingPlan, BillingPlanDuration, BillingPlanPrice
from src.services.first_screen import cheapest_month_price


def _paid(plan_id, price, *, kind="BOTH", availability="ALL", days=30, currency="XTR"):
    return BillingPlan(
        ID=plan_id,
        Name=f"p{plan_id}",
        Type=kind,
        Availability=availability,
        IsActive=True,
        Durations=[
            BillingPlanDuration(
                ID=plan_id * 10,
                Days=days,
                Prices=[
                    BillingPlanPrice(Currency=currency, Price=price),
                    BillingPlanPrice(Currency="USD", Price="1.49"),
                ],
            )
        ],
    )


def _billing(plans):
    billing = AsyncMock()
    billing.get_available_plans.return_value = plans
    billing.get_default_currency.return_value = "RUB"
    return billing


async def test_the_cheapest_sellable_month_price_wins():
    plans = [
        _paid(1, "239.00"),
        _paid(2, "399.00"),
        _paid(5, "49.00", kind="PROXY"),
        _paid(6, "10.00", availability="TRIAL"),
        _paid(7, "5.00", days=7),
        _paid(8, "149.00", currency="USDT"),
    ]

    assert await cheapest_month_price(_billing(plans), 1) == "239 ★"


async def test_stars_mode_never_shows_a_ruble_price():
    plans = [_paid(1, "99.00", currency="RUB"), _paid(2, "239.00")]

    assert await cheapest_month_price(_billing(plans), 1) == "239 ★"


@pytest.mark.rubles
async def test_ruble_mode_shows_rubles():
    plans = [_paid(1, "119.00", currency="RUB"), _paid(2, "10.00")]

    assert await cheapest_month_price(_billing(plans), 1) == "119 ₽"


async def test_no_price_or_a_billing_failure_never_breaks_the_screen():
    broken = AsyncMock()
    broken.get_available_plans.side_effect = RuntimeError("down")

    assert await cheapest_month_price(_billing([]), 1) is None
    assert await cheapest_month_price(broken, 1) is None
