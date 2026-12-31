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


def queue_note(queue: Optional[list[BillingPlanTerm]]) -> str:
    """Which plan runs until when, if another one waits."""
    if not queue or len(queue) < 2:  # noqa: PLR2004
        return ""
    current, *waiting = queue
    runs = t("change-note-runs", plan=_name(current), until=_day(current.ends_at))
    then = [t("change-note-then", next=_name(x), end=_day(x.ends_at)) for x in waiting]
    return " ".join([runs, *then])


def current_end(queue: Optional[list[BillingPlanTerm]]) -> Optional[datetime]:
    """The end of the current plan when another one waits; the subscription ends after both."""
    return queue[0].ends_at if queue and len(queue) > 1 else None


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
    bought = [i for i, term in enumerate(terms.after) if term.plan_id == plan_id]
    return queue_note(terms.after[: bought[-1] + 1]) if bought else ""


async def plan_queue(billing: BillingClient, user: UserDto) -> Optional[list[BillingPlanTerm]]:
    """The customer's paid plans in the order they run; None when billing did not say."""
    current = user.current_subscription
    if not current or current.is_trial or current.is_unlimited or not current.is_active:
        return []
    terms = await _terms(billing, user.telegram_id)
    if not terms:
        return None
    return terms.now if terms.by_price else []
