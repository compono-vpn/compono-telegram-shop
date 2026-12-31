"""What a change of plan does to the paid days, in the customer's words.

Billing decides it (`plan-terms`): a dearer plan starts at once, a cheaper one after the current one
ends. Nothing here is computed from prices, and without an answer nothing is promised.
"""

import asyncio
from datetime import datetime, timedelta
from typing import Optional

from loguru import logger

from src.bot.plan_screen import MSK, format_date, plan_title
from src.core.enums import PurchaseType
from src.core.i18n.texts import t
from src.core.utils.time import datetime_now
from src.infrastructure.billing import BillingClient
from src.infrastructure.billing.models import BillingPlanTerm, BillingPlanTerms
from src.models.dto import UserDto

TERMS_SECONDS = 3
NEXT_YEAR = timedelta(days=330)


async def _terms(
    billing: BillingClient,
    telegram_id: int,
    plan_id: Optional[int] = None,
    days: Optional[int] = None,
) -> Optional[BillingPlanTerms]:
    try:
        async with asyncio.timeout(TERMS_SECONDS):
            return await billing.get_plan_terms(telegram_id, plan_id, days)
    except Exception:
        logger.opt(exception=True).warning(f"No plan terms for user '{telegram_id}'")
        return None


def _name(term: BillingPlanTerm) -> str:
    return t("plan-quoted", plan=plan_title(term.plan_name))


def _day(moment: datetime) -> str:
    day = format_date(moment)
    if moment - datetime_now() < NEXT_YEAR:
        return day
    return t("date-with-year", date=day, year=str(moment.astimezone(MSK).year))


def _later(current: BillingPlanTerm, following: BillingPlanTerm) -> str:
    return t(
        "change-note-later",
        plan=_name(current),
        until=_day(current.ends_at),
        next=_name(following),
        end=_day(following.ends_at),
    )


async def change_note(
    billing: BillingClient, user: UserDto, purchase_type: PurchaseType, plan_id: int, days: int
) -> str:
    current = user.current_subscription
    if purchase_type != PurchaseType.CHANGE:
        return ""
    if current and current.is_unlimited:
        return t("change-note-endless")
    terms = await _terms(billing, user.telegram_id, plan_id, days)
    if not terms:
        return ""
    if not terms.by_price or (current and current.is_trial):
        return t("change-note")
    if not terms.now or not terms.after:
        return ""
    first = terms.after[0]
    if first.plan_id == plan_id:
        if terms.now[0].plan_id == plan_id:
            return ""
        return t(
            "change-note-now",
            plan=_name(first),
            until=_day(first.ends_at),
            old=_name(terms.now[0]),
        )
    bought = next((term for term in terms.after[1:] if term.plan_id == plan_id), None)
    return _later(first, bought) if bought else ""


async def waiting_plan(
    billing: BillingClient, user: UserDto
) -> Optional[tuple[BillingPlanTerm, BillingPlanTerm]]:
    """The current plan and the one that starts after it, if there is one."""
    current = user.current_subscription
    if not current or current.is_trial or current.is_unlimited or not current.is_active:
        return None
    terms = await _terms(billing, user.telegram_id)
    if not terms or not terms.by_price or len(terms.now) < 2:  # noqa: PLR2004
        return None
    return terms.now[0], terms.now[1]


def waiting_note(waiting: Optional[tuple[BillingPlanTerm, BillingPlanTerm]]) -> str:
    return _later(*waiting) if waiting else ""
