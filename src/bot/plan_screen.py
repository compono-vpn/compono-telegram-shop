"""Banner rows and button labels of the plan list and the duration list.

Pure functions, no fluent: fluent formats numbers with thin-space digit groups ("1 024 ГБ"),
so the plan screens build their strings here.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Optional

from src.bot.banner_card import Card, TableCard
from src.core.utils.time import MSK
from src.services.dedicated_ip import is_ultra_tag
from src.services.payment_nudge import format_price_text

MONTH_DAYS = 30
YEAR_DAYS = 365
DEDICATED_IP_CELL = "свой IP"
MONTHS = (
    "января",
    "февраля",
    "марта",
    "апреля",
    "мая",
    "июня",
    "июля",
    "августа",
    "сентября",
    "октября",
    "ноября",
    "декабря",
)


def plural_ru(n: int, one: str, few: str, many: str) -> str:
    n = abs(n)
    if n % 10 == 1 and n % 100 != 11:
        return one
    if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
        return few
    return many


def format_traffic(gb: int) -> str:
    if gb is None or gb < 0 or gb == 0:
        return "безлимитный трафик"
    if gb >= 1024:
        tb = Decimal(gb) / Decimal(1024)
        text = f"{tb:.1f}".rstrip("0").rstrip(".")
        return f"{text} ТБ"
    return f"{gb} ГБ"


def format_devices(n: int) -> str:
    if n is None or n < 0:
        return "без лимита устройств"
    return f"{n} {plural_ru(n, 'устройство', 'устройства', 'устройств')}"


def format_date(moment: datetime) -> str:
    day = moment.astimezone(MSK)
    return f"{day.day} {MONTHS[day.month - 1]}"


def format_period(days: int) -> str:
    if days == -1:
        return "Навсегда"
    if days % YEAR_DAYS == 0:
        years = days // YEAR_DAYS
        return f"{years} {plural_ru(years, 'год', 'года', 'лет')}"
    if days % MONTH_DAYS == 0:
        months = days // MONTH_DAYS
        return f"{months} {plural_ru(months, 'месяц', 'месяца', 'месяцев')}"
    return f"{days} {plural_ru(days, 'день', 'дня', 'дней')}"


def split_name(name: str) -> tuple[str, str]:
    """'⚡️ Старт' -> ('⚡', 'Старт'). A name without a leading emoji gives ('', name)."""
    head, _, rest = name.strip().partition(" ")
    if rest and not any(ch.isalnum() for ch in head):
        return head.replace("️", ""), rest.strip()
    return "", name.strip()


def period_phrase(days: int) -> str:
    if days == -1:
        return "навсегда"
    if days == MONTH_DAYS:
        return "на месяц"
    if days == YEAR_DAYS:
        return "на год"
    return f"на {format_period(days)}"


def price_text(amount: Decimal | str, currency: str) -> str:
    return format_price_text(amount, currency).replace(".", ",")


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
            return "бесплатно"
        return price_text(self.price, self.currency)

    @property
    def title(self) -> str:
        return split_name(self.name)[1]

    def cells(self) -> tuple[str, ...]:
        traffic = format_traffic(self.traffic_gb) if self.traffic_gb > 0 else "безлимит"
        devices = f"{self.devices} устр." if self.devices > 0 else "без лимита"
        if self.ultra:
            devices = DEDICATED_IP_CELL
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
        return ""
    return f"Скидка {applied[0]}% уже учтена" if len(applied) == 1 else "Ваша скидка уже учтена"


def plans_card(rows: list[PlanRow]) -> TableCard:
    note = discount_note([row.discount_percent for row in rows])
    return TableCard(tuple(row.cells() for row in rows), note if rows else "Тарифы")


@dataclass
class DurationRow:
    days: int
    price: Decimal
    currency: str
    saving_percent: int = 0

    def button(self) -> str:
        period = format_period(self.days)
        if self.price <= 0:
            return f"{period} · бесплатно"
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


def duration_card(plan: PlanRow, discount_percent: int) -> Card:
    label = f"Выберите срок, скидка {discount_percent}%" if discount_percent else "Выберите срок"
    limits = f"{format_traffic(plan.traffic_gb)}, {format_devices(plan.devices)}"
    return Card(label, plan.title, f"{limits}, личный IP" if plan.ultra else limits)
