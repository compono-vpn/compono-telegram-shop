"""Banner rows and button labels of the plan list and the duration list.

Prices and traffic go to the texts as strings: fluent groups the digits of numbers ("1 024").
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Any, Optional

from remnapy.enums.users import TrafficLimitStrategy

from src.bot.banner_card import Card, TableCard, banner
from src.core.enums import Locale
from src.core.i18n.texts import current_language, t
from src.core.utils.time import MSK
from src.services.dedicated_ip import is_ultra_tag
from src.services.payment_nudge import format_price_text

MONTH_DAYS = 30
YEAR_DAYS = 365
PLAN_NAMES = {"старт": "plan-start", "про": "plan-pro", "макс": "plan-max", "ультра": "plan-ultra"}


def format_traffic(gb: int) -> str:
    if gb is None or gb <= 0:
        return t("traffic-unlimited")
    if gb >= 1024:
        amount = f"{Decimal(gb) / Decimal(1024):.1f}".rstrip("0").rstrip(".")
        return t("traffic-tb", amount=amount)
    return t("traffic-gb", amount=str(gb))


def format_devices(n: int) -> str:
    if n is None or n < 0:
        return t("devices-unlimited")
    return t("count-devices", n=n)


def format_limits(plan: Any, own_ip: bool = False) -> str:
    """'100 ГБ в месяц, 2 устройства' of a plan or a subscription."""
    traffic = format_traffic(plan.traffic_limit)
    if plan.traffic_limit > 0 and plan.traffic_limit_strategy == TrafficLimitStrategy.MONTH:
        traffic = t("traffic-monthly", traffic=traffic)
    parts = [traffic, format_devices(plan.device_limit)]
    return ", ".join([*parts, t("own-ip-long")] if own_ip else parts)


def format_date(moment: datetime) -> str:
    day = moment.astimezone(MSK)
    return t("date", day=day.day, month=day.month)


def _unit(days: int) -> tuple[str, int]:
    if days % YEAR_DAYS == 0:
        return "years", days // YEAR_DAYS
    if days % MONTH_DAYS == 0:
        return "months", days // MONTH_DAYS
    return "days", days


def format_period(days: int) -> str:
    if days == -1:
        return t("period-forever")
    unit, n = _unit(days)
    return t(f"count-{unit}", n=n)


def split_name(name: str) -> tuple[str, str]:
    """'⚡️ Старт' -> ('⚡', 'Старт'). A name without a leading emoji gives ('', name)."""
    head, _, rest = name.strip().partition(" ")
    if rest and not any(ch.isalnum() for ch in head):
        return head.replace("️", ""), rest.strip()
    return "", name.strip()


def plan_title(name: str) -> str:
    """The plan's name without its emoji, in the customer's language where it has a translation."""
    title = split_name(name)[1]
    key = PLAN_NAMES.get(title.lower())
    return t(key) if key else title


def plan_label(name: str) -> str:
    """The plan's name as billing has it, or its translation where the customer reads another
    language."""
    return name if current_language() == Locale.RU else plan_title(name)


def period_phrase(days: int) -> str:
    if days == -1:
        return t("for-forever")
    if days in (MONTH_DAYS, YEAR_DAYS):
        return t("for-month" if days == MONTH_DAYS else "for-year")
    unit, n = _unit(days)
    return t(f"for-{unit}", n=n)


def plan_for_period(name: str, days: int) -> str:
    return t("title-plan-period", plan=plan_title(name), period=period_phrase(days))


def price_text(amount: Decimal | str, currency: str) -> str:
    text = format_price_text(amount, currency)
    if current_language() != Locale.EN:
        return text.replace(".", ",")
    return f"${text.removesuffix(' $')}" if text.endswith(" $") else text


@dataclass
class PlanRow:
    plan_id: Optional[int]
    name: str
    tag: Optional[str]
    traffic_gb: int
    devices: int
    price: Optional[Decimal]  # final price for `days`, None when it could not be priced
    days: Optional[int]
    currency: str
    discount_percent: int = 0

    @property
    def ultra(self) -> bool:
        return is_ultra_tag(self.tag)

    def price_text(self) -> str:
        if self.price is None:
            return ""
        if self.price <= 0:
            return t("price-free")
        return price_text(self.price, self.currency)

    @property
    def title(self) -> str:
        return plan_title(self.name)

    def cells(self) -> tuple[str, ...]:
        unlimited = self.traffic_gb <= 0
        traffic = t("traffic-unlimited-short") if unlimited else format_traffic(self.traffic_gb)
        devices = t("devices-unlimited-short")
        if self.devices > 0:
            devices = t("count-devices-short", n=self.devices)
        if self.ultra:
            devices = t("own-ip")
        return (self.title, traffic, devices, self.price_for_period())

    def price_for_period(self) -> str:
        price = self.price_text()
        if price and self.days and self.days != MONTH_DAYS:
            return f"{price} {period_phrase(self.days)}"
        return price

    def button(self) -> str:
        price = self.price_for_period()
        return f"{self.title} · {price}" if price else self.title


def discount_note(percents: list[int]) -> str:
    applied = sorted({p for p in percents if p > 0})
    if not applied:
        return t("plans-note")
    if len(applied) == 1:
        return t("plans-note-discount", percent=applied[0])
    return t("plans-note-discounts")


def plans_card(rows: list[PlanRow]) -> TableCard:
    note = discount_note([row.discount_percent for row in rows])
    return TableCard(tuple(row.cells() for row in rows), note if rows else t("plans-note-empty"))


@dataclass
class DurationRow:
    days: int
    price: Decimal
    currency: str
    saving_percent: int = 0

    def button(self) -> str:
        period = format_period(self.days)
        if self.price <= 0:
            return f"{period} · {t('price-free')}"
        text = f"{period} · {price_text(self.price, self.currency)}"
        if self.saving_percent > 0:
            text = f"{text} (−{self.saving_percent}%)"
        return text


def saving_percent(days: int, price: Decimal, month_price: Optional[Decimal]) -> int:
    """How much cheaper per month this period is than paying for 1 month each time."""
    if not month_price or month_price <= 0 or days <= MONTH_DAYS or price <= 0:
        return 0
    months = Decimal(12) if days == YEAR_DAYS else Decimal(days) / Decimal(MONTH_DAYS)
    full = month_price * months
    if full <= 0:
        return 0
    percent = int(((full - price) / full * 100).to_integral_value(rounding="ROUND_HALF_UP"))
    return percent if percent > 0 else 0


def duration_card(plan: Any, discount_percent: int) -> Card:
    values = {
        "plan": plan_title(plan.name),
        "limits": format_limits(plan, own_ip=is_ultra_tag(getattr(plan, "tag", None))),
    }
    if discount_percent:
        return banner("duration-discount", percent=discount_percent, **values)
    return banner("duration", **values)
