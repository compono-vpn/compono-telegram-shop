from enum import StrEnum
from typing import Any

from aiogram_dialog import DialogManager
from dishka import FromDishka
from dishka.integrations.aiogram_dialog import inject
from fluentogram import TranslatorRunner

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
NEEDS_PERSON = (PaymentState.NOT_APPLIED, PaymentState.UNKNOWN)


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
        "plan_name": name,
        "plan_date": date,
        "plan_until": until,
        "plan_works": state in WORKING_PLANS,
        "guide_url": SubscriptionService.build_connect_url(subscription.url, config.website_url)
        if subscription and subscription.url
        else "",
        "solvable": True,
    }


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
    remnawave_service: FromDishka[RemnawaveService],
    **kwargs: Any,
) -> dict[str, Any]:
    servers = await check_servers(remnawave_service)
    down = ", ".join(servers.down)
    extra = i18n.get("help-extra-servers", state=servers.state.value, down=down)
    data = _topic_data(config, user, i18n, HelpTopic.CONNECT, extra)
    return {
        **data,
        "servers_state": servers.state.value,
        "servers_down": down,
        "show_steps": int(data["plan_works"] and servers.state != ServersState.ALL_DOWN),
        "show_plans": not data["plan_works"] and data["plan_state"] != PlanState.DISABLED,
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
    return {
        **_topic_data(config, user, i18n, topic, extra),
        "payment_state": payment.value,
        "solvable": payment not in NEEDS_PERSON,
        "show_guide": payment == PaymentState.APPLIED,
        "show_plans": payment == PaymentState.ENDED
        or (topic == HelpTopic.PAY and payment != PaymentState.NOT_APPLIED),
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
    **kwargs: Any,
) -> dict[str, Any]:
    data = _topic_data(config, user, i18n, HelpTopic.LINK)
    subscription = user.current_subscription
    url = subscription.url if subscription and data["plan_works"] else ""
    return {**data, "has_link": int(bool(url)), "url": url or "", "show_plans": not url}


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
