import asyncio
from enum import StrEnum
from typing import Any

from aiogram_dialog import DialogManager
from dishka import FromDishka
from dishka.integrations.aiogram_dialog import inject
from fluentogram import TranslatorRunner

from src.bot.plan_screen import plan_label
from src.core.config import AppConfig
from src.core.utils.formatters import format_username_to_url
from src.infrastructure.billing import BillingClient
from src.models.dto import UserDto
from src.services.dedicated_ip import is_ultra_user
from src.services.help_checks import (
    PaymentState,
    PlanState,
    ServersState,
    check_payment,
    check_servers,
    plan_state,
    plan_until,
)
from src.services.remnawave import RemnawaveService
from src.services.subscription import SubscriptionService


class HelpTopic(StrEnum):
    CONNECT = "connect"
    PAID = "paid"
    PAY = "pay"
    LINK = "link"
    WEBSITE = "website"
    DEDICATED_IP = "dedicated-ip"


WORKING_PLANS = (PlanState.ACTIVE, PlanState.TRIAL)
PAID_PLANS = (PlanState.ACTIVE, PlanState.LIMITED)
NEEDS_PERSON = (PaymentState.NOT_APPLIED, PaymentState.UNKNOWN)
DO_NOT_PAY_AGAIN = (*NEEDS_PERSON, PaymentState.ACTIVATING, PaymentState.PENDING)


def _person_url(config: AppConfig, text: str) -> str:
    return format_username_to_url(config.bot.support_username.get_secret_value(), text)


def _topic_data(
    config: AppConfig,
    user: UserDto,
    i18n: TranslatorRunner,
    topic: HelpTopic,
    extra: str = "",
) -> dict[str, Any]:
    subscription = user.current_subscription
    state = plan_state(subscription)
    date = plan_until(subscription)
    until = i18n.get("help-until", date=date) if date else i18n.get("help-until-unlimited")
    name = subscription.plan.name if subscription else ""
    text = i18n.get(
        "help-person-topic",
        topic=i18n.get(f"help-topic-{topic}"),
        plan=i18n.get(f"help-plan-{state}", name=name, until=until, date=date),
        extra=extra,
    )
    return {
        "person_url": _person_url(config, text.strip()),
        "plan_state": state.value,
        "plan_name": plan_label(name),
        "plan_date": date,
        "plan_until": until,
        "plan_works": state in WORKING_PLANS,
        "has_paid_plan": int(state in PAID_PLANS),
        "guide_url": SubscriptionService.build_connect_url(subscription.url, config.website_url)
        if subscription and subscription.url
        else "",
        "solvable": True,
        "show_plans": False,
        "show_guide": False,
    }


async def _plan_view(
    user: UserDto, billing: BillingClient, i18n: TranslatorRunner
) -> tuple[str, bool, str]:
    """Which plan text to show, whether buying may be offered, and the line for the person."""
    state = plan_state(user.current_subscription)
    if state in WORKING_PLANS:
        return state.value, False, ""
    payment = await check_payment(billing, user.telegram_id, user.current_subscription)
    extra = i18n.get("help-extra-payment", state=payment.value)
    if payment in DO_NOT_PAY_AGAIN:
        return payment.value, False, extra
    return state.value, state != PlanState.DISABLED, extra


@inject
async def main_getter(
    dialog_manager: DialogManager,
    config: AppConfig,
    i18n: FromDishka[TranslatorRunner],
    **kwargs: Any,
) -> dict[str, Any]:
    return {"person_url": _person_url(config, i18n.get("help-person-general"))}


@inject
async def connect_getter(
    dialog_manager: DialogManager,
    config: AppConfig,
    user: UserDto,
    i18n: FromDishka[TranslatorRunner],
    billing: FromDishka[BillingClient],
    remnawave_service: FromDishka[RemnawaveService],
    **kwargs: Any,
) -> dict[str, Any]:
    (view, may_buy, payment_line), servers = await asyncio.gather(
        _plan_view(user, billing, i18n), check_servers(remnawave_service)
    )
    down = ", ".join(servers.down)
    servers_line = i18n.get("help-extra-servers", state=servers.state.value, down=down)
    extra = "\n".join(filter(None, (payment_line, servers_line)))
    data = _topic_data(config, user, i18n, HelpTopic.CONNECT, extra)
    return {
        **data,
        "plan_view": view,
        "servers_state": servers.state.value,
        "servers_down": down,
        "show_steps": int(data["plan_works"] and servers.state != ServersState.ALL_DOWN),
        "show_plans": may_buy,
        "show_guide": bool(data["plan_works"] and data["guide_url"]),
        "solvable": view not in NEEDS_PERSON,
    }


async def _payment_data(
    config: AppConfig,
    user: UserDto,
    i18n: TranslatorRunner,
    billing: BillingClient,
    topic: HelpTopic,
) -> dict[str, Any]:
    payment = await check_payment(billing, user.telegram_id, user.current_subscription)
    extra = i18n.get("help-extra-payment", state=payment.value)
    data = _topic_data(config, user, i18n, topic, extra)
    plan_note = {PlanState.ACTIVE: "works", PlanState.LIMITED: "limited"}.get(
        data["plan_state"], "no"
    )
    return {
        **data,
        "payment_state": payment.value,
        "plan_note": plan_note if payment not in NEEDS_PERSON else "no",
        "solvable": payment not in NEEDS_PERSON,
        "show_guide": bool(
            topic == HelpTopic.PAID
            and payment not in DO_NOT_PAY_AGAIN
            and data["plan_state"] == PlanState.ACTIVE
            and data["guide_url"]
        ),
        "show_plans": payment not in DO_NOT_PAY_AGAIN
        and (topic == HelpTopic.PAY or payment == PaymentState.ENDED),
    }


@inject
async def paid_getter(
    dialog_manager: DialogManager,
    config: AppConfig,
    user: UserDto,
    i18n: FromDishka[TranslatorRunner],
    billing: FromDishka[BillingClient],
    **kwargs: Any,
) -> dict[str, Any]:
    return await _payment_data(config, user, i18n, billing, HelpTopic.PAID)


@inject
async def pay_getter(
    dialog_manager: DialogManager,
    config: AppConfig,
    user: UserDto,
    i18n: FromDishka[TranslatorRunner],
    billing: FromDishka[BillingClient],
    **kwargs: Any,
) -> dict[str, Any]:
    return await _payment_data(config, user, i18n, billing, HelpTopic.PAY)


@inject
async def link_getter(
    dialog_manager: DialogManager,
    config: AppConfig,
    user: UserDto,
    i18n: FromDishka[TranslatorRunner],
    billing: FromDishka[BillingClient],
    **kwargs: Any,
) -> dict[str, Any]:
    view, may_buy, extra = await _plan_view(user, billing, i18n)
    data = _topic_data(config, user, i18n, HelpTopic.LINK, extra)
    subscription = user.current_subscription
    url = subscription.url if subscription and data["plan_works"] else ""
    if data["plan_works"]:
        view = "link" if url else PaymentState.UNKNOWN.value
    return {
        **data,
        "plan_view": view,
        "url": url or "",
        "show_plans": may_buy,
        "show_guide": bool(url),
        "solvable": view not in NEEDS_PERSON,
    }


@inject
async def website_getter(
    dialog_manager: DialogManager,
    config: AppConfig,
    user: UserDto,
    i18n: FromDishka[TranslatorRunner],
    **kwargs: Any,
) -> dict[str, Any]:
    return _topic_data(config, user, i18n, HelpTopic.WEBSITE)


@inject
async def dedicated_ip_getter(
    dialog_manager: DialogManager,
    config: AppConfig,
    user: UserDto,
    i18n: FromDishka[TranslatorRunner],
    **kwargs: Any,
) -> dict[str, Any]:
    ultra = is_ultra_user(user)
    return {
        **_topic_data(config, user, i18n, HelpTopic.DEDICATED_IP),
        "is_ultra": int(ultra),
    }
