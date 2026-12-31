from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Optional

from src.bot.banner_card import Card
from src.bot.plan_screen import (
    format_date,
    format_devices,
    format_period,
    format_traffic,
    period_phrase,
    plural_ru,
    split_name,
)
from src.core.enums import SubscriptionStatus
from src.core.utils.time import datetime_now
from src.infrastructure.billing.models import BillingPlan
from src.models.dto.subscription import BaseSubscriptionDto

if TYPE_CHECKING:
    from src.bot.routers.subscription.month_offer import MonthOffer

ENDED = {
    SubscriptionStatus.EXPIRED: ("Закончился", "продлите, чтобы VPN работал"),
    SubscriptionStatus.LIMITED: ("0 ГБ", "трафик израсходован"),
}
TRIAL_ENDED = {
    SubscriptionStatus.EXPIRED: "Пробный период закончился",
    SubscriptionStatus.LIMITED: "Пробный трафик закончился",
}


def time_left(expire_at: datetime) -> str:
    seconds = max(0, int((expire_at - datetime_now()).total_seconds()))
    days, rest = divmod(seconds, 86400)
    if days:
        return f"{days} {plural_ru(days, 'день', 'дня', 'дней')}"
    hours = max(1, rest // 3600)
    return f"{hours} {plural_ru(hours, 'час', 'часа', 'часов')}"


def limits(traffic: int, devices: int) -> str:
    return f"{format_traffic(traffic)}, {format_devices(devices)}"


def trial_card(plan: BillingPlan) -> Card:
    days = min((d.Days for d in plan.Durations if d.Days > 0), default=0)
    big = format_period(days) if days else "Бесплатно"
    return Card("Пробный период", big, f"бесплатно, {limits(plan.TrafficLimit, plan.DeviceLimit)}")


def offer_card(offer: Optional[MonthOffer], ended: str = "") -> Card:
    if offer is None:
        return Card(ended, "Тарифы", "VPN на месяц, 3, 6 или год")
    title = f"{offer.title} {period_phrase(offer.days)}"
    if offer.discount_percent:
        title = f"{title}, скидка {offer.discount_percent}%"
    if ended:
        return Card(ended, offer.price, title)
    return Card(title, offer.price, limits(offer.plan.traffic_limit, offer.plan.device_limit))


def subscription_card(subscription: BaseSubscriptionDto, offer: Optional[MonthOffer]) -> Card:
    status = subscription.get_status
    title = split_name(subscription.plan.name)[1]
    if status == SubscriptionStatus.ACTIVE:
        if subscription.is_trial:
            return Card("Пробный период", time_left(subscription.expire_at), "осталось бесплатно")
        big = "Бессрочный"
        if not subscription.is_unlimited:
            big = time_left(subscription.expire_at)
            title = f"{title} до {format_date(subscription.expire_at)}"
        return Card(title, big, limits(subscription.traffic_limit, subscription.device_limit))
    if subscription.is_trial and status in TRIAL_ENDED:
        return offer_card(offer, TRIAL_ENDED[status])
    big, sub = ENDED.get(status, ("Отключён", "напишите в поддержку"))
    return Card(title, big, sub)
