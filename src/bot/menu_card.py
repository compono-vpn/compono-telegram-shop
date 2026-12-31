from __future__ import annotations

from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Optional

from src.bot.banner_card import Card, banner
from src.bot.plan_screen import (
    format_date,
    format_devices,
    format_limits,
    format_period,
    format_traffic,
    plan_title,
)
from src.core.enums import SubscriptionStatus
from src.core.i18n.texts import t
from src.core.utils.time import datetime_now
from src.infrastructure.billing.models import BillingPlan
from src.models.dto.subscription import BaseSubscriptionDto

if TYPE_CHECKING:
    from src.bot.routers.subscription.month_offer import MonthOffer

ENDING = timedelta(days=3)
TRIAL_OVER = {
    SubscriptionStatus.EXPIRED: "trial-over",
    SubscriptionStatus.LIMITED: "trial-traffic-over",
}


def time_left(expire_at: datetime) -> str:
    seconds = max(0, int((expire_at - datetime_now()).total_seconds()))
    days, rest = divmod(seconds, 86400)
    return t("count-days", n=days) if days else t("count-hours", n=max(1, rest // 3600))


def is_ending(subscription: BaseSubscriptionDto) -> bool:
    """Paid, still working and close to its end: renewing comes first."""
    left = subscription.expire_at - datetime_now()
    return subscription.is_active and not subscription.is_trial and left <= ENDING


def trial_card(plan: BillingPlan) -> Card:
    limits = f"{format_traffic(plan.TrafficLimit)}, {format_devices(plan.DeviceLimit)}"
    days = min((d.Days for d in plan.Durations if d.Days > 0), default=0)
    if not days:
        return banner("trial-offer-free", limits=limits)
    return banner("trial-offer", time=format_period(days), limits=limits)


def offer_card(offer: Optional[MonthOffer], over: str = "") -> Card:
    if offer is None:
        return banner(f"{over}-no-offer" if over else "no-offer")
    plan = offer.plan
    limits = f"{format_traffic(plan.traffic_limit)}, {format_devices(plan.device_limit)}"
    if over:
        return banner(over, price=offer.price, limits=limits)
    if offer.discount_percent:
        return banner(
            "month-offer-discount",
            percent=offer.discount_percent,
            price=offer.price,
            limits=limits,
        )
    return banner("month-offer", price=offer.price, limits=limits)


def subscription_card(
    subscription: BaseSubscriptionDto,
    offer: Optional[MonthOffer],
    connected: bool = True,
    until: Optional[datetime] = None,
) -> Card:
    """`until` is the end of the current plan when another paid plan starts after it."""
    status = subscription.get_status
    if status == SubscriptionStatus.DISABLED:
        return banner("disabled")
    if subscription.is_trial:
        if status in TRIAL_OVER:
            return offer_card(offer, TRIAL_OVER[status])
        time = time_left(subscription.expire_at)
        if not connected:
            return banner("trial-unused", time=time)
        if offer:
            return banner("trial-used", time=time, price=offer.price)
        return banner("trial-used-no-offer", time=time, limits=format_limits(subscription))

    plan = plan_title(subscription.plan.name)
    limits = format_limits(subscription)
    if status == SubscriptionStatus.EXPIRED:
        return banner("paid-over", plan=plan)
    if status == SubscriptionStatus.LIMITED:
        return banner("paid-traffic-over", traffic=limits.split(", ")[0])
    if subscription.is_unlimited:
        return banner("paid-endless", plan=plan, limits=limits)
    if is_ending(subscription):
        return banner("paid-ending", time=time_left(subscription.expire_at))
    until = until or subscription.expire_at
    return banner(
        "paid" if connected else "paid-unused",
        plan=plan,
        date=format_date(until),
        time=time_left(until),
        limits=limits,
    )
